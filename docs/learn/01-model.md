# 01. model.py: the model and its KV cache

**What it is for:** turning tokens into scores for the next token, using weights from Hugging Face.

**You will learn:** the parts of a Llama model, how a KV cache is stored, and how one attention mask
can handle batching, padding and reuse of old memory.

## How it works

1. **`ModelConfig`** reads `config.json`. It refuses anything we did not implement, such as rope
   scaling. Running anyway would give wrong text with no error, which is much harder to notice.
2. **`KVCache`** is two big blocks of numbers, `k` and `v`, with the shape
   `[layers, rows, KV heads, max_len, head_dim]`. One row belongs to one running request.
3. **`RMSNorm`** keeps numbers at a sensible size. It squares them, which can overflow FP16, so it
   works in FP32 and converts back.
4. **`rotate`** is RoPE. It turns each query and key by an angle that depends on its position. That is
   how attention knows word order.
5. **`Attention`** makes queries, keys and values, writes the new keys and values to the cache, and
   compares the queries with everything in the row so far.
6. **`MLP`** processes each token on its own. Most of the weights are here.
7. **`Block`** is attention followed by the MLP. Each adds its result to its input, and that is
   called a residual connection.
8. **`Llama.forward`** ties it together. It serves two cases with the same code: *prefill* (many
   prompt tokens per row) and *decode* (one new token per row).
9. **`load_model`** reads one weight at a time, so RAM never holds a second full copy.
10. **`Int8Weight`** stores weights in 8 bits so the model can fit a 4 GB GPU. Each row of weights
    has one scale: `weight = whole number x scale`. It saves memory but costs some speed and accuracy.

## The line that matters most

```python
mask = torch.arange(length, device=device) <= pos[:, :, None]
```

A token at position 5 may look at positions 0 to 5. That stops it seeing the future. Padding and
leftovers from an earlier request sit further right, so the same rule hides them too.

## Try it

Change `<=` to `<` and run `pytest tests/test_model.py`. See which tests fail, and work out why.

## Interview questions

- **Why does MiniCPM5 have 16 query heads but 2 KV heads?** Sharing makes the cache 8 times smaller,
  for a small loss in quality.
- **Why did the GPU fail when CPU tests passed?** The GPU's attention result has a different memory
  layout, so one `view` call was not allowed. A GPU test now covers it.
- **How big is the cache?** 43,008 bytes per token, or about 44 MB for a 1,024-token row.
