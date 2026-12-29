import pytest
import torch

from tinyserve.model import KVCache, ModelConfig, load_model

PROMPT = [5, 17, 42, 99, 250, 7, 13]


def run(model, cache, rows_tokens, start, first_row=0):
    width = max(map(len, rows_tokens))
    tokens = torch.tensor([r + [0] * (width - len(r)) for r in rows_tokens])
    last = torch.tensor([len(r) - 1 for r in rows_tokens])
    length = max(s + width for s in start)
    return model(tokens, torch.tensor(start), last, cache, first_row, length)


def new_cache(model, rows=4):
    return KVCache(model.cfg, rows, 64, "cpu", torch.float32)


def test_logits_match_hugging_face(checkpoint, model):
    with torch.no_grad():
        want = checkpoint[1](torch.tensor([PROMPT])).logits[0, -1]
    got = run(model, new_cache(model), [PROMPT], [0])[0]
    torch.testing.assert_close(got, want, atol=1e-4, rtol=1e-4)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs a GPU")
def test_gpu_in_fp16_matches_cpu(checkpoint, model):
    # The GPU attention code returns a different memory layout than the CPU one.
    gpu = load_model(checkpoint[0], "cuda", torch.float16)
    cache = KVCache(gpu.cfg, 2, 64, "cuda", torch.float16)
    tokens = torch.tensor([PROMPT, PROMPT[::-1]], device="cuda")
    zeros = torch.zeros(2, dtype=torch.long, device="cuda")
    got = gpu(tokens, zeros, zeros + len(PROMPT) - 1, cache, 0, len(PROMPT)).cpu()
    want = run(model, new_cache(model), [PROMPT, PROMPT[::-1]], [0, 0])
    torch.testing.assert_close(got, want, atol=2e-2, rtol=2e-2)


def test_cached_decoding_matches_full_recompute(model):
    cache = new_cache(model)
    run(model, cache, [PROMPT[:3]], [0])
    for i in range(3, len(PROMPT)):
        got = run(model, cache, [[PROMPT[i]]], [i])
    want = run(model, new_cache(model), [PROMPT], [0])
    torch.testing.assert_close(got, want, atol=1e-4, rtol=1e-4)


def test_padding_and_stale_rows_do_not_leak(model):
    cache = new_cache(model)
    cache.k.fill_(9.0)  # what a finished request would leave behind
    cache.v.fill_(9.0)
    got = run(model, cache, [PROMPT[:2], PROMPT], [0, 0], first_row=1)
    for row, prompt in enumerate([PROMPT[:2], PROMPT]):
        want = run(model, new_cache(model), [prompt], [0])[0]
        torch.testing.assert_close(got[row], want, atol=1e-4, rtol=1e-4)


def test_moved_row_continues_correctly(model):
    cache = new_cache(model)
    run(model, cache, [PROMPT[:-1]], [0], first_row=3)
    cache.move_row(3, 0, len(PROMPT) - 1)
    got = run(model, cache, [PROMPT[-1:]], [len(PROMPT) - 1])
    want = run(model, new_cache(model), [PROMPT], [0])
    torch.testing.assert_close(got, want, atol=1e-4, rtol=1e-4)


def test_unsupported_config_is_refused():
    with pytest.raises(ValueError, match="only llama"):
        ModelConfig.from_dict({"model_type": "mamba"})


def test_int8_weights_stay_close(checkpoint, model):
    small = load_model(checkpoint[0], "cpu", torch.float32, int8=True)
    got, want = (run(m, new_cache(m), [PROMPT], [0]) for m in (small, model))
    assert small.lm_head.weight.dtype == torch.int8
    assert (got - want).norm() < 0.05 * want.norm()
