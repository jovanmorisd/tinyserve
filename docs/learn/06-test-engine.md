# 06. test_engine.py: checking the scheduler

**What it is for:** proving that batching makes things faster without changing any answer.

**You will learn:** how to test a system where many things happen at once.

## How it works

The main test sends 12 random requests to each of the four modes. Some arrive while others are
already running. Every answer must match Hugging Face decoding that request alone, token for token.

The others cover one behaviour each:

- a free row is refilled at once in continuous mode, but not in static mode
- a static batch fills up completely before it starts
- cancelling works for both running and waiting requests
- the end-of-text token stops the answer and is not shown to the user
- limits give a clear error
- a crashed step is reported, and the engine keeps working
- greedy and random requests can share a batch

**Most tests call `engine.step()` by hand** instead of starting the thread. The test then decides the
exact order of events, so it gives the same result every time.

## Try it

In `_remove_done`, delete the `move_row` line and run the tests. The answers go wrong, because a
request is now reading another one's cache.

## Interview questions

- **How do you know batching is correct?** Batched answers are compared with an independent program
  that runs one request at a time.
- **Would this hold on a GPU in FP16?** Not always exactly. Tiny rounding differences can flip a near
  tie between two tokens. `precision_check.py` measures this.
