"""Load-test any OpenAI-compatible server and save the raw result of every request.

Each simulated user sends a request, waits for the full answer, then sends the next one.
The same seed gives the same prompts and output lengths, so every server gets equal work.

    python benchmarks/loadtest.py --name continuous --users 1 4 16
"""

import argparse
import asyncio
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

import httpx

WORDS = """time people water light system paper music river number city plant engine letter
garden window market signal bridge memory season travel record island winter doctor
machine forest planet coffee animal history science story""".split()  # noqa: SIM905


def workload(count: int, seed: int) -> list[dict]:
    """Mixed lengths on purpose: equal lengths would hide what continuous batching is for."""
    rng = random.Random(seed)
    return [
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Write a story using these words: "
                    + " ".join(rng.choices(WORDS, k=rng.randint(16, 400))),
                }
            ],
            "max_tokens": rng.randint(16, 256),
        }
        for _ in range(count)
    ]


def percentile(values: list[float], p: int) -> float:
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * p // 100) - 1)]


async def send(client: httpx.AsyncClient, url: str, model: str, job: dict) -> dict:
    body = job | {
        "model": model,
        "temperature": 0,
        "ignore_eos": True,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    start = time.perf_counter()
    first = usage = None
    try:
        async with client.stream("POST", f"{url}/v1/chat/completions", json=body) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}: {(await r.aread())[:200]!r}"}
            async for line in r.aiter_lines():
                if not line.startswith("data: {"):
                    continue
                chunk = json.loads(line[6:])
                if "error" in chunk:
                    return {"error": str(chunk["error"])}
                usage = chunk.get("usage") or usage
                if first is None and any(c["delta"].get("content") for c in chunk["choices"]):
                    first = time.perf_counter() - start
    except httpx.HTTPError as e:
        return {"error": repr(e)}
    if first is None or usage is None:
        return {"error": "the stream ended early"}
    return {
        "start": start,
        "ttft": first,
        "latency": time.perf_counter() - start,
        "prompt_tokens": usage["prompt_tokens"],
        "output_tokens": usage["completion_tokens"],
        "asked_tokens": job["max_tokens"],
    }


async def run_level(url: str, model: str, users: int, jobs: list[dict], timeout: float) -> dict:
    queue = list(reversed(jobs))
    results: list[dict] = []
    limits = httpx.Limits(max_connections=users)
    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:

        async def user():
            while queue:
                results.append(await send(client, url, model, queue.pop()))

        start = time.perf_counter()
        await asyncio.gather(*(user() for _ in range(users)))
        seconds = time.perf_counter() - start

    good = [r for r in results if "error" not in r]
    level = {"users": users, "seconds": seconds, "requests": len(jobs), "failed": 0}
    level["failed"] = len(results) - len(good)
    if good:
        level |= {
            "requests_per_second": len(good) / seconds,
            "tokens_per_second": sum(r["output_tokens"] for r in good) / seconds,
            "ttft_p50": percentile([r["ttft"] for r in good], 50),
            "ttft_p95": percentile([r["ttft"] for r in good], 95),
            "latency_p50": percentile([r["latency"] for r in good], 50),
            "latency_p95": percentile([r["latency"] for r in good], 95),
        }
    return level | {"raw": results}


def gpu_name() -> str | None:
    query = ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"]
    try:
        return subprocess.run(query, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True, help="label for this server, and the file name")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--users", type=int, nargs="+", default=[1, 4, 16, 32])
    p.add_argument("--requests-per-user", type=int, default=3)
    p.add_argument("--min-requests", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--timeout", type=float, default=1800)
    p.add_argument("--server-command", help="recorded in the result, so it can be rerun")
    p.add_argument("--out", type=Path, default=Path(__file__).parent / "results")
    a = p.parse_args()

    model = httpx.get(f"{a.url}/v1/models").json()["data"][0]["id"]
    asyncio.run(run_level(a.url, model, 2, workload(2, seed=999), a.timeout))  # warm-up
    levels = []
    for users in a.users:
        jobs = workload(max(a.min_requests, users * a.requests_per_user), a.seed)
        level = asyncio.run(run_level(a.url, model, users, jobs, a.timeout))
        levels.append(level)
        shown = {k: round(v, 3) for k, v in level.items() if k != "raw"}
        print(json.dumps({"name": a.name} | shown), flush=True)

    a.out.mkdir(parents=True, exist_ok=True)
    result = {
        "name": a.name,
        "model": model,
        "command": " ".join(sys.argv),
        "server_command": a.server_command,
        "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gpu": gpu_name(),
        "platform": platform.platform(),
        "levels": levels,
    }
    (a.out / f"{a.name}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    if any(level["failed"] for level in levels):
        sys.exit("some requests failed: see the raw results")


if __name__ == "__main__":
    main()
