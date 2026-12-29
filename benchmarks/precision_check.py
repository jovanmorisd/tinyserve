"""Is our FP16 output still right? The weights are BF16, which a T4 cannot run natively.

FP16 has a much smaller range than BF16, so values that were fine can overflow. This compares our
FP16 model with Hugging Face's own code in FP32, reading the same text.

    python benchmarks/precision_check.py --model openbmb/MiniCPM5-2B
"""

import argparse
import json
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from transformers import AutoModelForCausalLM, AutoTokenizer

from tinyserve.engine import Engine, Request
from tinyserve.model import load_model

PROMPTS = [
    "What is the capital of France?",
    "Explain what a hash table is in two sentences.",
    "Write a Python function that reverses a string.",
    "A train travels 60 km in 45 minutes. What is its speed in km/h?",
]
NEW_TOKENS = 64


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True)
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--reference-device", default="cuda:1", help="FP32 needs about 10 GB")
    p.add_argument("--out", type=Path, default=Path(__file__).parent / "results")
    a = p.parse_args()

    path = snapshot_download(a.model)
    tok = AutoTokenizer.from_pretrained(path)
    hf = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32).to(a.reference_device)
    engine = Engine(load_model(path, a.device, torch.float16), max_batch=4, max_len=512)

    def ours(prompts):
        answers = [[] for _ in prompts]
        for ids, answer in zip(prompts, answers, strict=True):
            keep = lambda t, _, answer=answer: t is not None and answer.append(t)
            engine.submit(Request(ids, NEW_TOKENS, keep, ignore_eos=True))
        while engine.waiting or engine.running:
            engine.step()
        return answers

    prompts = []
    for text in PROMPTS:
        chat = tok.apply_chat_template(
            [{"role": "user", "content": text}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        prompts.append(tok(chat, add_special_tokens=False).input_ids)

    batched, rows = ours(prompts), []
    for text, ids, answer in zip(PROMPTS, prompts, batched, strict=True):
        alone = ours([ids])[0]
        # Give the reference our whole answer and ask what it would have picked at each step. That
        # counts real disagreements, where comparing free-running text counts everything after one.
        with torch.inference_mode():
            logits = hf(torch.tensor([ids + answer], device=hf.device)).logits[0]
        logits = logits[len(ids) - 1 : -1]
        picked = logits.gather(1, torch.tensor(answer, device=hf.device)[:, None])[:, 0]
        rows.append(
            {
                "prompt": text,
                "answer": tok.decode(answer),
                "agrees_with_fp32": (logits.argmax(-1).cpu() == torch.tensor(answer)).sum().item(),
                "tokens": len(answer),
                # How far below the best token ours scored. Small means it was a near tie.
                "largest_logit_gap": (logits.max(-1).values - picked).max().item(),
                "same_tokens_before_batched_and_alone_differ": next(
                    (i for i, (x, y) in enumerate(zip(answer, alone, strict=True)) if x != y),
                    len(answer),
                ),
            }
        )

    text = json.dumps(
        {"model": a.model, "gpu": torch.cuda.get_device_name(), "rows": rows}, indent=1
    )
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "precision.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
