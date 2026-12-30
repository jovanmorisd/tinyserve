# 02. engine.py: the scheduler

**What it is for:** deciding which requests run on the GPU at every step. This is the heart of the
project.

**You will learn:** continuous batching, how to share one GPU safely between many users, and how to
handle limits, cancelled requests and errors.

## How it works

- **`Request`** holds the prompt, the limits and the output so far. `on_token` is the function the
  engine calls to hand back each token.
- **`Stats`** keeps totals, plus the last 60 seconds of events for the dashboard.
  `snapshot()` also lists the size of every running row, which the 3D board draws.
- **`Engine.submit`** can be called from any thread. It checks the request and puts it in the waiting
  queue. If the queue is full it raises `QueueFull`.
- **`Engine._loop`** runs on one thread that owns the GPU. It sleeps when there is no work.
- **`Engine.step`** is one turn of the loop:
  1. `_remove_done`: drop finished and cancelled requests
  2. `_admit`: take waiting requests while there are free rows
  3. `_prefill`: read the new prompts, which also gives their first token
  4. `_decode`: give every running request one more token
- **`sample`** picks the token. Temperature 0 always takes the best one. Otherwise it draws at random
  from the most likely tokens that together reach `top_p`.

## An example with 2 rows

| Step | Row 0 | Row 1 | Waiting |
|---|---|---|---|
| 1 | A | B | C |
| 2 | A finishes | B | C |
| 3 | B (moved) | C joins | |

Static batching would keep C waiting until B had finished too.

## Why the rows move

Running requests always fill rows 0 to n-1. When one finishes, the last row is copied into the hole.
The GPU can then work on one solid block, with no gaps and no copying at each step.

## Try it

Run `pytest tests/test_engine.py -k static`, then read that test. It shows the difference between
static and continuous batching in a few lines.

## Interview questions

- **Why one engine thread and no locks around the cache?** Only one thread ever touches it. Others
  just add to a queue or set a flag.
- **What does `prefill_budget` do?** Reading prompts pauses everyone else. The budget limits how much
  is read in one step, though one request always gets in, even if it is over the budget.
- **Tell me about a bug you found.** The first full benchmark showed static batching stuck at 70
  tokens a second however many users there were. The raw timings showed batches of about 5, not 64:
  the prompt budget was closing each batch early. Nobody is running while a static batch forms, so
  the budget has no purpose there. The baseline looked worse than it was, which made our own idea
  look better. We fixed it, added a test and ran the benchmark again.
  Static went from 70 to 435 tokens a second with 64 people.
- **What happens if a step crashes?** Every running client gets an error, the rows are freed and the
  loop goes on with the next requests.
- **What would you improve?** Fixed-size cache pages, as in vLLM. A short request now reserves a full
  row.
