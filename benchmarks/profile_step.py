"""Where does one decode step spend its time? Compares the GPU's busy time with the total.

If the GPU is busy for only part of a step, the rest is Python and PyTorch preparing work for it.

    python benchmarks/profile_step.py --model openbmb/MiniCPM5-2B
"""

import argparse
import json
import time
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from torch.profiler import ProfilerActivity, profile

from tinyserve.engine import Engine, Request
from tinyserve.model import load_model

STEPS = 20


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True)
    p.add_argument("--batch", type=int, nargs="+", default=[1, 8, 32])
    p.add_argument("--int8", action="store_true")
    p.add_argument("--out", type=Path, default=Path(__file__).parent / "results")
    a = p.parse_args()

    path = a.model if Path(a.model).is_dir() else snapshot_download(a.model)
    model = load_model(path, "cuda", torch.float16, a.int8)
    rows = []
    for batch in a.batch:
        engine = Engine(model, max_batch=batch, max_len=512)
        for _ in range(batch):
            engine.submit(Request([5] * 200, 100, lambda *_: None, ignore_eos=True))
        for _ in range(10):  # the prompt step and the warm-up are not measured
            engine.step()
        # Time without the profiler, because the profiler itself slows the CPU side down.
        start = time.perf_counter()
        for _ in range(STEPS):
            engine.step()
        total = (time.perf_counter() - start) / STEPS
        with profile(activities=[ProfilerActivity.CUDA]) as prof:
            for _ in range(STEPS):
                engine.step()
        work = [e for e in prof.key_averages() if e.self_device_time_total > 0]
        rows.append(
            {
                "batch": batch,
                "step_ms": total * 1000,
                "gpu_busy_ms": sum(e.self_device_time_total for e in work) / 1000 / STEPS,
                "gpu_jobs_per_step": sum(e.count for e in work) / STEPS,
            }
        )
        print(json.dumps(rows[-1]), flush=True)
        del engine

    result = {"model": a.model, "gpu": torch.cuda.get_device_name(), "int8": a.int8, "rows": rows}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "profile.json").write_text(json.dumps(result, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
