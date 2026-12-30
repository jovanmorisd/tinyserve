import random

import pytest
import torch

from tinyserve.engine import MODES, Engine, QueueFull, Request, percentile, sample


class Sink:
    """Collects what the engine sends back for one request."""

    def __init__(self):
        self.tokens, self.reason = [], None

    def __call__(self, token, reason):
        assert self.reason is None, "nothing may arrive after the finish reason"
        if reason:
            self.reason = reason
        else:
            self.tokens.append(token)


def make(prompt, max_tokens, **kw):
    sink = Sink()
    return Request(prompt, max_tokens, sink, **{"ignore_eos": True, **kw}), sink


def workload(n=12, seed=1):
    rng = random.Random(seed)
    return [
        ([rng.randrange(2, 300) for _ in range(rng.randint(1, 20))], rng.randint(1, 15))
        for _ in range(n)
    ]


def drain(engine, limit=2000):
    for _ in range(limit):
        if not (engine.waiting or engine.running):
            return
        engine.step()
    raise AssertionError("the engine did not finish")


def reference(hf, prompt, n):
    """Greedy decoding with Hugging Face, recomputing everything: slow, but independent of us."""
    ids = list(prompt)
    with torch.no_grad():
        for _ in range(n):
            ids.append(int(hf(torch.tensor([ids])).logits[0, -1].argmax()))
    return ids[len(prompt) :]


@pytest.mark.parametrize("mode", MODES)
def test_every_mode_matches_one_at_a_time_hugging_face(checkpoint, model, mode):
    engine = Engine(model, mode, max_batch=4, max_len=64, prefill_budget=48)
    jobs = workload()
    sent = [make(p, n) for p, n in jobs]
    for i, (r, _) in enumerate(sent):
        engine.submit(r)
        if i % 3 == 0:
            engine.step()  # so later requests arrive while earlier ones are running
    drain(engine)
    for (prompt, n), (_, sink) in zip(jobs, sent, strict=True):
        assert sink.tokens == reference(checkpoint[1], prompt, n)
        assert sink.reason == "length"


def test_continuous_fills_a_free_row_but_static_waits(model):
    for mode, expected in (("continuous", 2), ("static", 1)):
        engine = Engine(model, mode, max_batch=2, max_len=64)
        for n in (2, 20, 20):
            engine.submit(make([3, 4], n)[0])
        engine.step()
        engine.step()
        assert len(engine.running) == expected, mode
        rows = engine.snapshot()["rows"]
        assert [r[1:] for r in rows] == [[2, len(x.output)] for x in engine.running]
        assert len({r[0] for r in rows}) == expected


def test_static_fills_its_whole_batch_despite_the_prefill_budget(model):
    # Otherwise the fixed-batch baseline is unfairly slow and flatters continuous batching.
    engine = Engine(model, "static", max_batch=4, max_len=64, prefill_budget=8)
    for _ in range(5):
        engine.submit(make([3, 4, 5, 6], 5)[0])
    engine.step()
    assert len(engine.running) == 4 and len(engine.waiting) == 1


def test_cancel_running_and_waiting(checkpoint, model):
    engine = Engine(model, max_batch=2, max_len=64)
    (a, sa), (b, sb), (c, sc) = make([3, 4], 30), make([5, 6, 7], 10), make([8], 5)
    for r in (a, b, c):
        engine.submit(r)
    engine.step()
    engine.cancel(a)
    engine.cancel(c)
    drain(engine)
    assert (sa.reason, sb.reason, sc.reason) == ("cancelled", "length", "cancelled")
    assert len(sa.tokens) < 30 and sc.tokens == []
    assert sb.tokens == reference(checkpoint[1], [5, 6, 7], 10)  # moved rows, same answer
    assert engine.stats.cancelled == 2


def test_eos_stops_the_request_and_is_not_sent(checkpoint, model, monkeypatch):
    tokens = reference(checkpoint[1], [3, 4, 5], 8)
    monkeypatch.setattr(model.cfg, "eos_token_ids", (tokens[3],))
    engine = Engine(model, max_len=64)
    r, sink = make([3, 4, 5], 8, ignore_eos=False)
    engine.submit(r)
    drain(engine)
    assert sink.reason == "stop"
    assert sink.tokens == tokens[: tokens.index(tokens[3])]


def test_limits(model):
    engine = Engine(model, max_len=16, max_queue=1)
    with pytest.raises(ValueError, match="over the limit"):
        engine.submit(make([1] * 10, 7)[0])
    with pytest.raises(ValueError, match="empty"):
        engine.submit(make([], 4)[0])
    engine.submit(make([1] * 10, 6)[0])
    with pytest.raises(QueueFull):
        engine.submit(make([1], 1)[0])
    assert engine.stats.rejected == 1
    drain(engine)


def test_failed_step_reports_to_clients_and_engine_recovers(model, monkeypatch):
    engine = Engine(model, max_len=64)
    real, calls = engine._forward, []

    def flaky(*args):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("out of memory")
        real(*args)

    monkeypatch.setattr(engine, "_forward", flaky)
    bad, bad_sink = make([3], 4)
    engine.submit(bad)
    engine.start()
    while bad_sink.reason is None:
        pass
    good, good_sink = make([3], 4)
    engine.submit(good)
    while good_sink.reason is None:
        pass
    engine.stop()
    assert (bad_sink.reason, good_sink.reason) == ("error", "length")


def test_sampling():
    logits = torch.tensor([[2.0, 1.0, 0.0, -9.0]] * 2)
    assert sample(logits, [0.0, 0.0], [1.0, 1.0]).tolist() == [0, 0]
    torch.manual_seed(0)
    draws = [sample(logits, [0.0, 1.0], [1.0, 0.8]).tolist() for _ in range(200)]
    assert {d[0] for d in draws} == {0}  # greedy rows stay greedy in a mixed batch
    assert {d[1] for d in draws} == {0, 1}  # top_p=0.8 cuts the tail
    assert {sample(logits, [1.0] * 2, [0.0] * 2)[0].item() for _ in range(20)} == {0}


def test_percentile():
    data = [float(i) for i in range(1, 101)]
    assert (percentile(data, 50), percentile(data, 95), percentile([], 50)) == (50, 95, None)
    assert percentile([7.0], 95) == 7.0
