"""Make a short, random-weight copy of a model that fits a 4 GB GPU.

It writes nonsense, but each layer does the same work as the real one, so it is enough to try
the server, the dashboard and the load test without the full download.

    python benchmarks/dummy_model.py --out dummy-model
"""

import argparse
import json
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from safetensors.torch import save_file

from tinyserve.model import Llama, ModelConfig


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="openbmb/MiniCPM5-2B")
    p.add_argument("--layers", type=int, default=8)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()

    # Everything except the weights: the config, tokenizer and chat template.
    snapshot_download(a.model, local_dir=a.out, allow_patterns=["*.json", "*.jinja"])
    (a.out / "model.safetensors.index.json").unlink(missing_ok=True)
    config = json.loads((a.out / "config.json").read_text(encoding="utf-8"))
    config["num_hidden_layers"] = a.layers
    (a.out / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8")

    torch.manual_seed(0)
    with torch.device("meta"):
        shapes = Llama(ModelConfig.from_dict(config)).state_dict()
    weights = {
        name: (torch.ones(t.shape) if "norm" in name else torch.randn(t.shape) * 0.02).half()
        for name, t in shapes.items()
    }
    save_file(weights, a.out / "model.safetensors")


if __name__ == "__main__":
    main()
