# 07. test_server.py: checking the API

**What it is for:** testing what a real client sees.

**You will learn:** how to test streams, errors, and clients that disconnect.

## How it works

- A **tiny tokenizer** uses one token per byte. Random model output then often splits a character
  across tokens, which is just the case that is easy to get wrong.
- **Stream and plain answers agree:** the same question must give the same text both ways.
- **Bad requests** must get HTTP 400 and a message that names the problem.
- **Rate limit:** with a limit of 2, the third request gets 429.
- **Client leaving:** this one starts a real server on a real port, because the normal test client
  cannot hang up halfway. It then checks that the engine counted two cancelled requests.

## Try it

In `server.py`, remove `engine.cancel(job)` from the `finally` block. The last test fails after about a minute, because the
engine keeps working for someone who has left.

## Interview questions

- **Why does a leaving client matter?** Without the cancel, its row stays busy until the answer ends,
  and paying users wait for it.
- **Why bind to port 0?** The system picks a free port, so tests do not clash with other programs.
