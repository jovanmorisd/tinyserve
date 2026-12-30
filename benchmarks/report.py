"""Turn the raw results into one Markdown table: python benchmarks/report.py --price 0.59"""

import argparse
import json
from pathlib import Path

ORDER = ["naive", "serial", "static", "continuous", "vllm"]


def cost_per_1000(price_per_hour: float, requests_per_second: float) -> float:
    return price_per_hour / 3600 / requests_per_second * 1000


def table(results: list[dict], price: float) -> str:
    lines = [
        "| Users | Server | Requests/s | Tokens/s | TTFT p50 | TTFT p95 | Delay p50 "
        + "| Delay p95 | Failed | $ per 1,000 requests |",
        "|--:|---|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    rows = [
        (level["users"], ORDER.index(r["name"]), r, level) for r in results for level in r["levels"]
    ]
    for users, _, r, x in sorted(rows, key=lambda row: row[:2]):
        if "tokens_per_second" not in x:
            lines.append(f"| {users} | {r['name']} | all {x['failed']} requests failed |||||||| ")
            continue
        lines.append(
            f"| {users} | {r['name']} | {x['requests_per_second']:.2f} "
            f"| {x['tokens_per_second']:.0f} | {x['ttft_p50']:.2f} s | {x['ttft_p95']:.2f} s "
            f"| {x['latency_p50']:.1f} s | {x['latency_p95']:.1f} s | {x['failed']} "
            f"| {cost_per_1000(price, x['requests_per_second']):.3f} |"
        )
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--price", type=float, required=True, help="GPU price in dollars per hour")
    p.add_argument("--results", type=Path, default=Path(__file__).parent / "results")
    a = p.parse_args()

    files = [a.results / f"{name}.json" for name in ORDER]
    results = [json.loads(f.read_text(encoding="utf-8")) for f in files if f.exists()]
    if not results:
        raise SystemExit(f"no results in {a.results}")
    setups = {(r["model"], r["gpu"]) for r in results}
    if len(setups) > 1:
        raise SystemExit(f"these runs used different models or GPUs, so do not compare: {setups}")

    model, gpu = setups.pop()
    if gpu:
        gpu = gpu.splitlines()[0]  # Kaggle lists two cards, but every server ran on one
    commands = "\n".join(f"{r['name']}: {r['server_command']}" for r in results)
    text = (
        f"# Benchmark report\n\n- Model: {model}\n- GPU: {gpu}\n"
        f"- Dates: {min(r['date'] for r in results)} to {max(r['date'] for r in results)}\n"
        f"- Cost assumes ${a.price} per GPU hour at full load, with no idle time\n\n"
        f"{table(results, a.price)}\n\n## Server commands\n\n```\n{commands}\n```\n"
    )
    (a.results / "REPORT.md").write_text(text, encoding="utf-8")
    # The website shows these numbers. It leaves out the raw requests, which are large.
    rows = [
        {"name": r["name"]} | {k: v for k, v in level.items() if k != "raw"}
        for r in results
        for level in r["levels"]
    ]
    summary = {"model": model, "gpu": gpu, "price": a.price, "rows": rows}
    (a.results / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
