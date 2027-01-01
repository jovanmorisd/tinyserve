# tinyserve

A small LLM serving engine: it runs one language model for many users at once on one GPU. The
model code, KV cache, scheduler and continuous batching are written from scratch in PyTorch.
[vLLM](https://github.com/vllm-project/vllm) appears only as the benchmark opponent.

**[Try the live demo](https://jovanmorisd.github.io/tinyserve/)**. The page opens at once. The model sleeps when
nobody is using it, so the chat can take about a minute to wake up.

[![Waiting questions jump onto the board and are all answered at once](docs/launch.gif)](https://cdn.jsdelivr.net/gh/jovanmorisd/tinyserve@main/docs/launch.mp4)

*Each row is one person's answer and each tile is one token. [Watch the 24-second video, with sound](https://cdn.jsdelivr.net/gh/jovanmorisd/tinyserve@main/docs/launch.mp4).*

It serves [MiniCPM5-2B](https://huggingface.co/openbmb/MiniCPM5-2B) (Apache 2.0) and should load
other models with the plain `llama` architecture, untied embeddings and no rope scaling.

```
browser / OpenAI client
        |  POST /v1/chat/completions (streamed)
   server.py    checks the request, applies the chat template, turns tokens into text
        |  waiting queue (full = HTTP 429)
   engine.py    one thread: drop finished -> admit new -> one token for everyone -> repeat
        |
   model.py     Llama forward pass, reading and writing one KV cache row per request
```

New to the ideas? Read [the learning guides](docs/learn/README.md).

## Run it

Needs Python 3.10+, and an NVIDIA GPU with about 8 GB free for the real model. On Windows,
install a CUDA build of PyTorch from pytorch.org first.

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
(cd dashboard && npm ci && npm run build)            # optional: website at /
python -m tinyserve --model openbmb/MiniCPM5-2B
```

On a smaller GPU, `python benchmarks/dummy_model.py --out dummy-model` makes a random-weight model
that fits in 4 GB. It writes nonsense but exercises everything: `--model dummy-model --max-batch 8`.

```bash
curl http://127.0.0.1:8000/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hello!"}], "stream": true}'
```

Tests: `pytest`. They use a tiny random model, so they need no GPU or download.

## Benchmarks

`benchmarks/compare.py` runs the same load against five servers. The first four are this engine
with ideas switched on one at a time, so each row shows what one idea is worth.

| Name | What it does |
|---|---|
| naive | one request at a time, recomputing the whole text for every token |
| serial | adds the KV cache |
| static | adds batching, but a batch must finish before the next one starts |
| continuous | requests join and leave between any two steps |
| vllm | vLLM with the same GPU, FP16, batch limit and length limit, prefix caching off |

Measured on one Tesla T4 with MiniCPM5-2B in FP16, on 30 December 2026. No request failed.

| People at once | Server | Tokens/s | Typical wait for the first token | GPU cost of 1,000 answers |
|--:|---|--:|--:|--:|
| 16 | naive | 10 | 200 s | $2.25 |
| 16 | serial | 22 | 89 s | $1.01 |
| 16 | static | 159 | 4.0 s | $0.14 |
| 16 | **continuous** | **226** | **0.18 s** | **$0.10** |
| 16 | vllm | 358 | 0.18 s | $0.06 |
| 64 | static | 435 | 7.5 s | $0.05 |
| 64 | **continuous** | **545** | **0.23 s** | **$0.04** |
| 64 | vllm | 667 | 0.35 s | $0.03 |

- **Against one at a time:** with 16 people, continuous batching gives 10 times the tokens per second
  of the same engine serving one person at a time with a KV cache.
- **Against fixed batches:** 42% more tokens per second with 16 people and 25% more with 64. The bigger
  win is the wait: people get their first token in about 0.2 seconds instead of 4 to 8.
- **Against vLLM:** we reach 63% of its speed with 16 people and 82% with 64. vLLM ran with our limits
  and without prefix caching. With its best settings it could do better.
- **Where the gap comes from:** in [a separate profile](benchmarks/results/profile.json) the GPU was
  busy for 22 of the 45 ms a step takes with one person, and 32 of 60 ms with 32. The rest is PyTorch
  handing over about 2,000 small jobs per step. More people share that fixed cost, which fits the gap
  shrinking as load grows. We have not profiled vLLM itself.
- **FP16 is safe here:** it picked the same token as FP32 all 256 times in
  [the precision check](benchmarks/results/precision.json). For one prompt in four, the batched answer
  differed from the answer alone after 44 tokens.
- **Runs vary.** An earlier run the same day put us at 71% and 85% of vLLM. It is not used here because
  a bug kept its static batches at about 5 people.

Cost assumes a T4 at $0.59 an hour that is busy all the time. Answers averaged about 135 tokens. The
[full table and exact commands](benchmarks/results/REPORT.md) and the raw results are in
`benchmarks/results`.

To rerun on a free Kaggle T4, see the top of [benchmarks/kaggle_run.py](benchmarks/kaggle_run.py).

## Live demo

**https://jovanmorisd.github.io/tinyserve/** is the website on GitHub Pages. It calls MiniCPM5-2B on one T4 at
`https://jovanmorisd--tinyserve.modal.run`, and shows a simulation while that wakes up. The model has a
small monthly budget, so the chat goes offline if that runs out.

[deploy/modal_app.py](deploy/modal_app.py) puts it on Modal, scaling to zero when idle. Set a
workspace budget before deploying. To measure the cold start, leave it idle for five minutes, then:

```bash
curl -s -o /dev/null -w "%{time_total}\n" https://YOUR-APP.modal.run/health
```

## Limits

- Each cache row reserves the full `--max-len`, even for short requests. vLLM uses small pages.
- A long prompt is processed in one go, which pauses running requests for that step.
- No prefix caching, quantization, speculative decoding or multi-GPU support.
- The rate limit is shared by all callers and kept in memory.

## Licence

Apache 2.0
