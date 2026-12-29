"""Start each server in turn, put the same load on it, and write the report.

    python benchmarks/compare.py --model openbmb/MiniCPM5-2B --price 0.59 \
        --vllm /path/to/vllm-env/bin/vllm

vLLM pins its own PyTorch version, so give it its own environment.
"""

import argparse
import shlex
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).parent
ONE_AT_A_TIME = ("naive", "serial")


def wait_until_ready(server: subprocess.Popen, url: str, timeout: float) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"the server exited with code {server.returncode}, see its log")
        try:
            if httpx.get(f"{url}/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise RuntimeError("the server did not become ready in time")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True)
    p.add_argument("--price", type=float, required=True, help="GPU price in dollars per hour")
    p.add_argument("--vllm", help="path to the vllm program; left out if not given")
    p.add_argument("--modes", nargs="*", default=["naive", "serial", "static", "continuous"])
    p.add_argument("--users", type=int, nargs="+", default=[1, 4, 16, 32, 64])
    p.add_argument("--requests-per-user", type=int, default=3)
    p.add_argument("--max-batch", type=int, default=64)
    p.add_argument("--max-len", type=int, default=1024)
    p.add_argument("--port", type=int, default=8100)
    p.add_argument("--out", type=Path, default=HERE / "results")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    port, batch, length = str(a.port), str(a.max_batch), str(a.max_len)

    servers = {
        mode: [sys.executable, "-m", "tinyserve", "--model", a.model, "--mode", mode]
        + ["--max-batch", batch, "--max-len", length, "--port", port]
        for mode in a.modes
    }
    if a.vllm:
        # Same precision, limits and GPU. Prefix caching is off because our engine has none and
        # the runs reuse prompts, which would let vLLM skip work the others must do.
        servers["vllm"] = [a.vllm, "serve", a.model, "--dtype", "float16", "--port", port]
        servers["vllm"] += ["--max-num-seqs", batch, "--max-model-len", length]
        servers["vllm"] += ["--no-enable-prefix-caching"]

    failed = []
    for name, command in servers.items():
        # One request at a time gives the same throughput at 16 users as at 64, only slower.
        users = [u for u in a.users if u <= 16 or name not in ONE_AT_A_TIME]
        print(f"== {name}: {shlex.join(command)}", flush=True)
        with open(a.out / f"{name}.log", "w", encoding="utf-8") as log:
            server = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            try:
                wait_until_ready(server, f"http://127.0.0.1:{port}", timeout=1200)
                load = [sys.executable, str(HERE / "loadtest.py"), "--name", name]
                load += ["--url", f"http://127.0.0.1:{port}", "--out", str(a.out)]
                load += ["--requests-per-user", str(a.requests_per_user)]
                load += ["--server-command", shlex.join(command), "--users", *map(str, users)]
                subprocess.run(load, check=True)
            except (RuntimeError, subprocess.CalledProcessError) as e:
                print(f"!! {name} failed: {e}", flush=True)
                failed.append(name)
            finally:
                server.terminate()
                server.wait(timeout=60)

    report = [sys.executable, str(HERE / "report.py"), "--price", str(a.price)]
    subprocess.run([*report, "--results", str(a.out)], check=True)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
