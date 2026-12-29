# 05. conftest.py and test_model.py: checking the model

**What they are for:** proving that our model gives the same answers as Hugging Face's.

**You will learn:** how to test model code in seconds, with no GPU and no download.

## How it works

**`conftest.py`** builds a tiny Llama with random weights and saves it like a real one. Its output is
nonsense, but that does not matter. If two programs do the same maths, they give the same nonsense.

**`test_model.py`** checks one possible mistake at a time:

| Test | Mistake it would catch |
|---|---|
| logits match Hugging Face | any error in the maths |
| GPU in FP16 matches CPU | code that works on the CPU only |
| cached decoding matches full recompute | a broken KV cache |
| padding and stale rows do not leak | one user's text affecting another's |
| moved row continues correctly | errors when rows are packed |
| unsupported config is refused | silently wrong output |
| int8 weights stay close | broken 8-bit weights |

The cache is filled with 9s before the leak test. Real leftovers would be just as wrong, but zeros
could hide the bug.

## Try it

In `KVCache.move_row`, copy only `k` and not `v`. Run the tests and see what fails.

## Interview questions

- **Why compare with a tolerance?** Floating-point results change slightly with the order of the
  operations, so exact equality is too strict.
- **Why not test on the real model?** It is 5 GB and slow. The benchmark checks the real one.
