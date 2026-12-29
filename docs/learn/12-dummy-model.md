# 12. dummy_model.py: a stand-in model

**What it is for:** making a small fake model that fits a 4 GB GPU, for trying things quickly.

**You will learn:** how to test a system without the real, heavy part.

## How it works

1. It downloads only the small files: config, tokenizer and chat template.
2. It lowers the number of layers from 42 to 8.
3. It fills the weights with random numbers and saves them like a normal model.

The text it writes is nonsense, but each layer does the same work as in the real model. The server,
dashboard and load test cannot tell the difference.

**Do not quote its speed as a result.** It is about a fifth of the real model.

## What it caught

The first run on a laptop GPU failed every request, although all CPU tests passed. That was the
memory-layout bug described in guide 01.

## Interview question

- **Why not use the tiny model from the tests?** It is too small to put real load on a GPU, and it has
  no real tokenizer.
