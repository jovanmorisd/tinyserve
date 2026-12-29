# 08. loadtest.py: measuring the server

**What it is for:** acting like many users at once and recording what each one experienced.

**You will learn:** how to measure a server fairly, and which numbers matter.

## How it works

- **`workload`** makes prompts and answer lengths from a seed. The same seed gives the same work, so
  every server is given equal work.
- **`send`** sends one request, times the first piece of text (TTFT) and the full answer, and records
  any error instead of hiding it.
- **`run_level`** starts N users. Each sends a request, waits for the full answer, then sends the
  next. This is called a *closed loop*.
- **`main`** warms the server up, runs each level, and saves every request with the exact command,
  date and GPU.

## Choices that keep it fair

- `ignore_eos` makes every answer reach its full length. Otherwise a server could look fast just by
  giving shorter answers.
- Lengths are mixed. Equal lengths would hide the main benefit of continuous batching.
- The warm-up is not counted, because the first request is always slower.

## Try it

Start the server with the dummy model and run
`python benchmarks/loadtest.py --name try --users 1 4 8 --out benchmarks/smoke`.

## Interview questions

- **What is the weakness of a closed loop?** Users wait for the server, so a slow server gets less
  load. An open loop, with a fixed arrival rate, shows overload better.
- **Why p95 and not the average?** An average hides the unlucky users.
