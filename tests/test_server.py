import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient
from tokenizers import Tokenizer, decoders, models, pre_tokenizers
from transformers import PreTrainedTokenizerFast

from tinyserve.engine import Engine
from tinyserve.server import create_app

TEMPLATE = "{% for m in messages %}{{ m.content }}{% endfor %}"
HI = [{"role": "user", "content": "hi there"}]


@pytest.fixture(scope="module")
def tokenizer():
    """One token per byte, so random model output often splits a character across tokens."""
    alphabet = sorted(pre_tokenizers.ByteLevel.alphabet())
    vocab = {"<s>": 0, "</s>": 1} | {c: i + 2 for i, c in enumerate(alphabet)}
    vocab |= {f"word{i}": i for i in range(len(vocab), 300)}
    t = Tokenizer(models.BPE(vocab=vocab, merges=[]))
    t.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    t.decoder = decoders.ByteLevel()
    return PreTrainedTokenizerFast(tokenizer_object=t, chat_template=TEMPLATE)


@pytest.fixture
def client(model, tokenizer):
    app = create_app(Engine(model, max_batch=4, max_len=128), tokenizer, "tiny")
    with TestClient(app) as c:
        yield c


def ask(client, **body):
    defaults = {"messages": HI, "max_tokens": 20, "temperature": 0, "ignore_eos": True}
    return client.post("/v1/chat/completions", json=defaults | body)


def test_only_our_website_may_call_from_another_address(model, tokenizer):
    ours, other = "https://ours.example", "https://other.example"
    app = create_app(Engine(model, max_batch=1, max_len=64), tokenizer, "tiny", website=ours)
    with TestClient(app) as c:
        # What a browser sends first, to ask whether it may post JSON.
        ask_first = {
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        }
        url = "/v1/chat/completions"
        assert c.options(url, headers={"Origin": ours} | ask_first).status_code == 200
        assert c.options(url, headers={"Origin": other} | ask_first).status_code == 400
        for origin, allowed in ((ours, ours), (other, None)):
            got = c.get("/metrics", headers={"Origin": origin}).headers
            assert got.get("access-control-allow-origin") == allowed


def test_stream_and_plain_answers_agree(client):
    plain = ask(client).json()
    assert plain["choices"][0]["finish_reason"] == "length"
    assert plain["usage"] == {"prompt_tokens": 8, "completion_tokens": 20, "total_tokens": 28}

    streamed = ask(client, stream=True, stream_options={"include_usage": True})
    assert streamed.headers["content-type"].startswith("text/event-stream")
    lines = [x[6:] for x in streamed.text.split("\n\n") if x]
    assert lines.pop() == "[DONE]"
    chunks = [json.loads(x) for x in lines]
    assert chunks.pop()["usage"] == plain["usage"]
    assert chunks[-1]["choices"][0]["finish_reason"] == "length"
    text = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks)
    # The stream drops a character left unfinished at the very end, and so does the plain answer.
    assert text == plain["choices"][0]["message"]["content"] != ""


@pytest.mark.parametrize(
    "body, message",
    [
        ({"messages": []}, "messages"),
        ({"max_tokens": 0}, "max_tokens"),
        ({"temperature": -1}, "temperature"),
        ({"max_tokens": 1000}, "over the limit"),
        ({"messages": [{"role": "user", "content": "x" * 500}], "max_tokens": None}, "over the"),
    ],
)
def test_bad_requests_get_a_clear_400(client, body, message):
    r = ask(client, **body)
    assert r.status_code == 400
    assert message in r.json()["error"]["message"]


def test_metrics_and_health(client):
    ask(client)
    m = client.get("/metrics").json()
    assert (m["completed"], m["tokens"], m["queue_length"], m["mode"]) == (1, 20, 0, "continuous")
    assert 0 < m["ttft_p50"] <= m["latency_p50"]
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/v1/models").json()["data"][0]["id"] == "tiny"


def test_rate_limit(model, tokenizer):
    app = create_app(Engine(model, max_len=64), tokenizer, "tiny", rate_limit=2)
    with TestClient(app) as c:
        assert [ask(c, max_tokens=1).status_code for _ in range(3)] == [200, 200, 429]


def test_client_leaving_frees_the_row(model, tokenizer):
    # Needs a real socket: the test client cannot hang up halfway through a response.
    engine = Engine(model, max_batch=1, max_len=20_000)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    config = uvicorn.Config(create_app(engine, tokenizer, "tiny"), port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        while not server.started:
            time.sleep(0.01)
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        body = {"messages": HI, "max_tokens": 19_000, "ignore_eos": True}
        with httpx.stream("POST", url, json=body | {"stream": True}) as r:
            next(r.iter_lines())
        with pytest.raises(httpx.ReadTimeout):
            httpx.post(url, json=body, timeout=0.3)
        deadline = time.time() + 5
        while engine.stats.cancelled < 2 and time.time() < deadline:
            time.sleep(0.02)
        assert engine.stats.cancelled == 2
    finally:
        server.should_exit = True
        thread.join()
