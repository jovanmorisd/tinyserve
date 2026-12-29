# 04. \_\_main\_\_.py: starting everything

**What it is for:** the command `python -m tinyserve`. It puts the model, engine and server together.

**You will learn:** how a Python package becomes a command, and why building is kept apart from
running.

## How it works

- **`build`** finds or downloads the model, picks the GPU if there is one, and returns the finished
  web app. Modal calls this same function, so the demo and your laptop run the same code.
- **`main`** reads the command-line options, calls `build`, and starts the web server.

## The options you will use most

| Option | Meaning |
|---|---|
| `--mode` | naive, serial, static or continuous |
| `--max-batch` | how many requests can be on the GPU at once |
| `--max-len` | the most tokens per request, prompt and answer together |
| `--int8` | 8-bit weights, for a small GPU |
| `--rate-limit` | requests a minute, for a public link |

Cache memory is `max-batch x max-len x 43 KB` for MiniCPM5. If it does not fit, the engine refuses to
start and says so, rather than crashing later.

## Try it

Work out the cache size for `--max-batch 32 --max-len 2048`. (About 2.8 GB.)

## Interview questions

- **Why is the default host 127.0.0.1?** Only your own computer can connect, which is a safe default.
- **What does `python -m` do?** It runs the package's `__main__.py`.
