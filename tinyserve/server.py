"""The HTTP side: an OpenAI-compatible chat endpoint in front of the engine."""

import asyncio
import json
import time
import uuid
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from tokenizers.decoders import DecodeStream

from .engine import Engine, QueueFull
from .engine import Request as Job

DEFAULT_MAX_TOKENS = 512


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class StreamOptions(BaseModel):
    include_usage: bool = False


class TemplateOptions(BaseModel):
    enable_thinking: bool | None = None


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    max_tokens: int | None = Field(None, ge=1)
    temperature: float = Field(1.0, ge=0, le=2)
    top_p: float = Field(1.0, gt=0, le=1)
    stream: bool = False
    stream_options: StreamOptions = StreamOptions()
    ignore_eos: bool = False  # vLLM has this too: benchmarks need fixed output lengths
    chat_template_kwargs: TemplateOptions = TemplateOptions()


class RateLimit:
    """At most `limit` requests in any 60 seconds, across all callers.

    shortcut: one shared limit, so one heavy user can use it all up,
    count per API key when the demo gets accounts.
    """

    def __init__(self, limit: int):
        self.limit, self.times = limit, deque()

    def allow(self) -> bool:
        now = time.monotonic()
        while self.times and self.times[0] <= now - 60:
            self.times.popleft()
        if len(self.times) >= self.limit:
            return False
        self.times.append(now)
        return True


def create_app(
    engine: Engine,
    tokenizer,
    model_name: str,
    rate_limit: int | None = None,
    dashboard: Path | None = None,
    website: str | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_):
        engine.start()
        yield
        await asyncio.to_thread(engine.stop)

    app = FastAPI(title="tinyserve", lifespan=lifespan)
    limiter = RateLimit(rate_limit) if rate_limit else None
    if website:  # browsers block a page on another address unless the server allows it
        app.add_middleware(CORSMiddleware, allow_origins=[website], allow_methods=["GET", "POST"])

    # OpenAI clients read the message from {"error": {"message": ...}}.
    @app.exception_handler(HTTPException)
    async def http_error(_, e: HTTPException):
        return JSONResponse({"error": {"message": e.detail, "code": e.status_code}}, e.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, e: RequestValidationError):
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"][1:])
        return JSONResponse({"error": {"message": f"{where}: {first['msg']}", "code": 400}}, 400)

    @app.get("/health")
    async def health():
        if not engine.thread.is_alive():
            raise HTTPException(503, "the engine is not running")
        return {"status": "ok"}

    @app.get("/v1/models")
    async def models():
        return {"object": "list", "data": [{"id": model_name, "object": "model"}]}

    @app.get("/metrics")
    async def metrics():
        return engine.snapshot() | {"model": model_name}

    @app.post("/v1/chat/completions")
    async def chat(body: ChatRequest, http: Request):
        if limiter and not limiter.allow():
            raise HTTPException(429, "too many requests, try again in a minute")

        options = body.chat_template_kwargs.model_dump(exclude_none=True)
        text = tokenizer.apply_chat_template(
            [m.model_dump() for m in body.messages],
            tokenize=False,
            add_generation_prompt=True,
            **options,
        )
        prompt = tokenizer(text, add_special_tokens=False).input_ids
        room = engine.max_len - len(prompt)
        max_tokens = body.max_tokens or max(1, min(DEFAULT_MAX_TOKENS, room))

        # The engine runs on its own thread, so tokens cross over through the event loop.
        loop, inbox = asyncio.get_running_loop(), asyncio.Queue()
        job = Job(
            prompt=prompt,
            max_tokens=max_tokens,
            on_token=lambda *item: loop.call_soon_threadsafe(inbox.put_nowait, item),
            temperature=body.temperature,
            top_p=body.top_p,
            ignore_eos=body.ignore_eos,
        )
        try:
            engine.submit(job)
        except ValueError as e:
            raise HTTPException(400, str(e)) from None
        except QueueFull as e:
            raise HTTPException(429, str(e)) from None

        async def pieces():
            """Yield (text, None) as it is produced, then ("", reason)."""
            # One character can span several tokens. The decoder holds back until it is whole.
            decoder = DecodeStream(skip_special_tokens=True)
            try:
                while True:
                    token, reason = await inbox.get()
                    if reason:
                        yield "", reason
                        return
                    piece = decoder.step(tokenizer.backend_tokenizer, token)
                    if piece:
                        yield piece, None
            finally:
                engine.cancel(job)  # does nothing if finished, frees the row if the client left

        def usage():
            done = len(job.output)
            return {
                "prompt_tokens": len(prompt),
                "completion_tokens": done,
                "total_tokens": len(prompt) + done,
            }

        head = {
            "id": f"chatcmpl-{uuid.uuid4().hex}",
            "created": int(time.time()),
            "model": model_name,
        }

        if body.stream:

            def event(choices, **extra):
                data = head | {"object": "chat.completion.chunk", "choices": choices} | extra
                return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            async def events():
                role = {"role": "assistant", "content": ""}
                yield event([{"index": 0, "delta": role, "finish_reason": None}])
                async for piece, reason in pieces():
                    if reason == "error":
                        yield 'data: {"error": {"message": "generation failed", "code": 500}}\n\n'
                        return
                    delta = {} if reason else {"content": piece}
                    yield event([{"index": 0, "delta": delta, "finish_reason": reason}])
                if body.stream_options.include_usage:
                    yield event([], usage=usage())
                yield "data: [DONE]\n\n"

            return StreamingResponse(events(), media_type="text/event-stream")

        async def collect():
            parts = []
            async for piece, reason in pieces():
                parts.append(piece)
            return "".join(parts), reason

        # A plain response does not notice a client leaving, so watch for it here.
        work = asyncio.create_task(collect())
        while not (await asyncio.wait({work}, timeout=0.5))[0]:
            if await http.is_disconnected():
                engine.cancel(job)
        content, reason = work.result()
        if reason == "error":
            raise HTTPException(500, "generation failed")
        message = {"role": "assistant", "content": content}
        return head | {
            "object": "chat.completion",
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
            "usage": usage(),
        }

    if dashboard and dashboard.is_dir():
        app.mount("/", StaticFiles(directory=dashboard, html=True))
    return app
