# 03. server.py: the API

**What it is for:** letting browsers and OpenAI-style clients talk to the engine over HTTP.

**You will learn:** streaming with server-sent events, input checking, and passing data safely from
a thread to async code.

## How it works

- **`ChatRequest`** describes a valid request. Pydantic checks it, so a negative temperature is
  refused before it gets near the GPU.
- **`create_app`** builds the web app. Its `lifespan` starts the engine with the server and stops it
  at the end.
- **`/health`**, **`/v1/models`** and **`/metrics`** are small read-only pages. The dashboard reads
  `/metrics` every second.
- **`chat`** does the real work:
  1. The chat template turns the messages into the exact text format the model was trained on.
  2. The tokenizer turns that text into tokens.
  3. The request goes to the engine.
  4. `pieces()` turns tokens back into text as they arrive.
  5. The answer is streamed, or collected and sent whole.
- **`RateLimit`** allows a set number of requests a minute, across everybody.

## Two details worth knowing

**Crossing threads.** The engine thread must not touch async objects directly.
`loop.call_soon_threadsafe` asks the web server's own thread to put the token in the queue.

**Half a character.** An emoji can be split over several tokens. `DecodeStream` waits until the
character is complete, so users never see a broken symbol.

## Try it

Start the server and run this. Watch the lines arrive one by one:

```bash
curl -N http://127.0.0.1:8000/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hi"}], "stream": true}'
```

In PowerShell, the chat box on the dashboard is easier.

## Interview questions

- **What happens if a user closes the tab?** The stream's `finally` block cancels the request, and
  its cache row is freed at the next step.
- **Why answer 429 rather than let people wait?** A quick "try later" beats a wait that times out.
- **Why copy OpenAI's format?** Existing clients and tools work without changes.
