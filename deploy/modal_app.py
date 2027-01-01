"""Live demo on Modal. It costs money beyond the free credit, so set a workspace budget first.

    uvx modal token new                        (once)
    cd dashboard && npm ci && npm run build
    uvx modal deploy deploy/modal_app.py
    uvx modal app stop tinyserve               (takes it offline)

What limits the cost: it runs one container at most, shuts down after two idle minutes, and
accepts 30 requests a minute. The workspace budget is the only hard stop.
"""

from pathlib import Path

import modal

MODEL = "openbmb/MiniCPM5-2B"
MAX_BATCH = 32
WEBSITE = "https://jovanmorisd.github.io"  # the page that opens while this wakes up


def download():
    from huggingface_hub import snapshot_download

    snapshot_download(MODEL)


app = modal.App("tinyserve")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch>=2.4", "transformers>=5", "safetensors", "huggingface_hub")
    .pip_install("fastapi", "uvicorn")
    .run_function(download)  # weights live in the image, so a cold start does not fetch 5 GB
    .add_local_python_source("tinyserve")
    .add_local_dir(Path(__file__).parent.parent / "dashboard/dist", "/root/dashboard/dist")
)


@app.function(
    image=image,
    gpu="T4",
    memory=8192,
    timeout=600,
    scaledown_window=120,
    # Autoscaling is Modal's own threshold rule: add a container when each one has more than
    # target_inputs requests. Raise max_containers to use it, and the budget along with it.
    max_containers=1,
)
@modal.concurrent(max_inputs=100, target_inputs=MAX_BATCH)
@modal.asgi_app(label="tinyserve")  # the name in the link
def web():
    from tinyserve.__main__ import build

    limits = {"max_batch": MAX_BATCH, "max_len": 2048, "max_queue": 64, "rate_limit": 30}
    return build(MODEL, website=WEBSITE, **limits)
