"""Run the benchmark on a free Kaggle T4, as a private notebook under your account.

Log in once with `uvx kaggle auth login`, then try a short run before the full one:

    python benchmarks/kaggle_run.py --user <you> --price 0.59 --quick
    uvx kaggle kernels status <you>/tinyserve-benchmark
    uvx kaggle kernels output <you>/tinyserve-benchmark -p benchmarks/results
"""

import argparse
import base64
import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent.parent

# This part runs on Kaggle. The code travels inside the script, so no public repo is needed.
JOB = """
import base64, io, os, subprocess, sys, tarfile

SOURCE = "{source}"
QUICK = {quick}
MODEL, OUT = "openbmb/MiniCPM5-2B", "/kaggle/working"

def run(command, **env):
    print("$", command, flush=True)
    return subprocess.run(command, shell=True, env=os.environ | env).returncode

tarfile.open(fileobj=io.BytesIO(base64.b64decode(SOURCE))).extractall("/tmp/tinyserve")
os.chdir("/tmp/tinyserve")
py = sys.executable
run("nvidia-smi")
assert run(f"{{py}} -m pip install -q -U 'transformers>=5' fastapi uvicorn httpx uv") == 0
assert run(f"{{py}} -m pip install -q --no-deps -e .") == 0
run(f"{{py}} -c 'import torch, transformers; print(torch.__version__, transformers.__version__)'")
bad = run(f"{{py}} benchmarks/precision_check.py --model {{MODEL}} --out {{OUT}}")
bad += run(
    f"{{py}} benchmarks/profile_step.py --model {{MODEL}} --out {{OUT}}", CUDA_VISIBLE_DEVICES="0"
)

# vLLM pins its own PyTorch, so it gets its own environment.
run("uv venv -q /tmp/vllm && uv pip install -q --python /tmp/vllm/bin/python vllm")
run("uv pip list --python /tmp/vllm/bin/python | grep -iE '^(vllm|torch|transformers) '")
load = "--users 1 8 --requests-per-user 1" if QUICK else "--users 1 4 16 32 64"
bad += run(
    f"{{py}} benchmarks/compare.py --model {{MODEL}} --price {price} {{load}} "
    f"--vllm /tmp/vllm/bin/vllm --out {{OUT}}",
    CUDA_VISIBLE_DEVICES="0",  # Kaggle gives two T4s: use one for everybody
)
sys.exit(bad)
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--quick", action="store_true", help="few requests: checks that it all works")
    p.add_argument("--price", type=float, required=True, help="GPU price in dollars per hour")
    p.add_argument("--user", required=True, help="your Kaggle username")
    a = p.parse_args()

    files = subprocess.run(
        ["git", "ls-files", "tinyserve", "benchmarks/*.py", "pyproject.toml", "README.md"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()  # fmt: skip
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as tar:
        for name in files:
            tar.add(ROOT / name, name)
    source = base64.b64encode(packed.getvalue()).decode()

    with tempfile.TemporaryDirectory() as folder:
        job = JOB.format(source=source, quick=a.quick, price=a.price)
        (Path(folder) / "job.py").write_text(job, encoding="utf-8")
        meta = {
            "id": f"{a.user}/tinyserve-benchmark",
            "title": "tinyserve-benchmark",
            "code_file": "job.py",
            "language": "python",
            "kernel_type": "script",
            "is_private": "true",
            "enable_gpu": "true",
            "enable_internet": "true",
            "machine_shape": "NvidiaTeslaT4",
        }
        (Path(folder) / "kernel-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        subprocess.run(["uvx", "kaggle", "kernels", "push", "-p", folder], check=True)


if __name__ == "__main__":
    main()
