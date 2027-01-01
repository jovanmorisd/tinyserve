"""Start the server: python -m tinyserve --model openbmb/MiniCPM5-2B"""

import argparse
import logging
from pathlib import Path

import torch
import uvicorn
from huggingface_hub import snapshot_download
from transformers import AutoTokenizer

from .engine import MODES, Engine
from .model import load_model
from .server import create_app

DASHBOARD = Path(__file__).parent.parent / "dashboard" / "dist"


def build(
    model: str,
    *,
    device=None,
    dtype="float16",
    int8=False,
    rate_limit=None,
    website=None,
    **engine_options,
):
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    path = model if Path(model).is_dir() else snapshot_download(model)
    engine = Engine(load_model(path, device, getattr(torch, dtype), int8), **engine_options)
    tokenizer = AutoTokenizer.from_pretrained(path)
    return create_app(engine, tokenizer, model, rate_limit, DASHBOARD, website)


def main():
    p = argparse.ArgumentParser(prog="tinyserve", description=__doc__)
    p.add_argument("--model", required=True, help="Hugging Face id or local folder")
    p.add_argument("--mode", choices=MODES, default="continuous")
    p.add_argument("--max-batch", type=int, default=32, help="requests on the GPU at once")
    p.add_argument("--max-len", type=int, default=2048, help="prompt + output tokens per request")
    p.add_argument("--max-queue", type=int, default=256, help="waiting requests before a 429")
    p.add_argument("--dtype", choices=("float16", "bfloat16", "float32"), default="float16")
    p.add_argument("--int8", action="store_true", help="8-bit weights, to fit a 4 GB GPU")
    p.add_argument("--device", help="default: cuda if there is one, else cpu")
    p.add_argument("--rate-limit", type=int, help="requests per minute, for a public link")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    args = vars(p.parse_args())
    logging.basicConfig(level=logging.INFO)
    host, port = args.pop("host"), args.pop("port")
    uvicorn.run(build(args.pop("model"), **args), host=host, port=port, access_log=False)


if __name__ == "__main__":
    main()
