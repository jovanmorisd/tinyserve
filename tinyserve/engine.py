"""The scheduler: decides which requests run on the GPU at every step.

One thread owns the model and the cache. Everyone else only adds to the waiting queue or sets a
request's cancelled flag, so the GPU state needs no locks.
"""

import itertools
import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

import torch

from .model import KVCache, Llama

log = logging.getLogger(__name__)

# naive:      one request at a time, whole text recomputed for every token (Phase 1 baseline)
# serial:     one request at a time, with the KV cache
# static:     a batch starts together, and nobody joins until all of it has finished
# continuous: requests join and leave between any two steps
MODES = ("naive", "serial", "static", "continuous")


class QueueFull(Exception):
    pass


@dataclass(eq=False)
class Request:
    prompt: list[int]
    max_tokens: int
    # Called on the engine thread with (token, None) per token, then once with (None, reason).
    on_token: Callable[[int | None, str | None], None]
    temperature: float = 0.0
    top_p: float = 1.0
    ignore_eos: bool = False
    cancelled: bool = False
    output: list[int] = field(default_factory=list)
    created: float = field(default_factory=time.perf_counter)
    first_token: float | None = None
    id: int = field(default_factory=itertools.count(1).__next__)

    @property
    def cached(self) -> int:
        """Tokens in the cache. The newest token is not: it is the next step's input."""
        return len(self.prompt) + len(self.output) - 1


class Stats:
    """Counters since startup, and the last 60 seconds of events for the live numbers."""

    WINDOW = 60.0

    def __init__(self):
        self.lock = threading.Lock()
        self.started = time.perf_counter()
        self.completed = self.cancelled = self.rejected = self.failed = self.tokens = 0
        self.steps: deque[tuple[float, int]] = deque()  # (time, tokens produced)
        self.finished: deque[tuple[float, float, float]] = deque()  # (time, ttft, latency)

    def step(self, tokens: int) -> None:
        with self.lock:
            self.tokens += tokens
            self.steps.append((time.perf_counter(), tokens))
            self._trim()

    def finish(self, r: Request, reason: str) -> None:
        now = time.perf_counter()
        with self.lock:
            if reason == "cancelled":
                self.cancelled += 1
            elif reason == "error":
                self.failed += 1
            else:
                self.completed += 1
                self.finished.append((now, r.first_token - r.created, now - r.created))

    def reject(self) -> None:
        with self.lock:
            self.rejected += 1

    def _trim(self) -> None:
        oldest = time.perf_counter() - self.WINDOW
        for events in (self.steps, self.finished):
            while events and events[0][0] < oldest:
                events.popleft()

    def snapshot(self) -> dict:
        with self.lock:
            self._trim()
            span = max(1e-9, min(self.WINDOW, time.perf_counter() - self.started))
            ttft = sorted(f[1] for f in self.finished)
            latency = sorted(f[2] for f in self.finished)
            return {
                "requests_per_second": len(self.finished) / span,
                "tokens_per_second": sum(n for _, n in self.steps) / span,
                "ttft_p50": percentile(ttft, 50),
                "ttft_p95": percentile(ttft, 95),
                "latency_p50": percentile(latency, 50),
                "latency_p95": percentile(latency, 95),
                "completed": self.completed,
                "cancelled": self.cancelled,
                "rejected": self.rejected,
                "failed": self.failed,
                "tokens": self.tokens,
            }


def percentile(ordered: list[float], p: int) -> float | None:
    """Nearest-rank percentile of an already sorted list: always a value that really happened."""
    if not ordered:
        return None
    return ordered[max(0, -(-len(ordered) * p // 100) - 1)]


class Engine:
    def __init__(
        self,
        model: Llama,
        mode: str = "continuous",
        max_batch: int = 32,
        max_len: int = 2048,
        max_queue: int = 256,
        prefill_budget: int = 2048,
    ):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
        self.model, self.mode = model, mode
        self.max_batch = 1 if mode in ("naive", "serial") else max_batch
        self.max_len, self.max_queue, self.prefill_budget = max_len, max_queue, prefill_budget

        weight = model.model["norm"].weight  # never quantized, so it has the working dtype
        self.device = weight.device
        need = KVCache.bytes_needed(model.cfg, self.max_batch, max_len, weight.dtype)
        if self.device.type == "cuda":
            free = torch.cuda.mem_get_info(self.device)[0]
            if need > 0.9 * free:  # the rest is working space for the forward pass
                raise ValueError(
                    f"KV cache needs {need / 1e9:.1f} GB but only {free / 1e9:.1f} GB is free: "
                    "lower max_batch or max_len"
                )
        self.cache = KVCache(model.cfg, self.max_batch, max_len, self.device, weight.dtype)

        self.waiting: deque[Request] = deque()
        self.running: list[Request] = []  # running[i] owns cache row i, with no gaps
        self.wake = threading.Condition()
        self.stopping = False
        self.stats = Stats()
        self.thread = threading.Thread(target=self._loop, name="engine", daemon=True)

    # Called from any thread

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        with self.wake:
            self.stopping = True
            self.wake.notify()
        if self.thread.ident is not None:
            self.thread.join()

    def submit(self, r: Request) -> None:
        if not r.prompt or r.max_tokens < 1:
            raise ValueError("the prompt and max_tokens must not be empty")
        if len(r.prompt) + r.max_tokens > self.max_len:
            raise ValueError(
                f"prompt ({len(r.prompt)}) + max_tokens ({r.max_tokens}) is over the limit "
                f"of {self.max_len} tokens"
            )
        with self.wake:
            if self.stopping:
                raise QueueFull("the server is shutting down")
            if len(self.waiting) >= self.max_queue:
                self.stats.reject()
                raise QueueFull(f"{self.max_queue} requests are already waiting")
            self.waiting.append(r)
            self.wake.notify()

    def cancel(self, r: Request) -> None:
        r.cancelled = True

    def snapshot(self) -> dict:
        out = self.stats.snapshot()
        out |= {
            "mode": self.mode,
            "batch_size": len(self.running),
            "max_batch": self.max_batch,
            "queue_length": len(self.waiting),
            "max_queue": self.max_queue,
            # Sizes only, never text: this page is public.
            "rows": [[r.id, len(r.prompt), len(r.output)] for r in list(self.running)],
        }
        if self.device.type == "cuda":
            free, total = torch.cuda.mem_get_info(self.device)
            out |= {"gpu_memory_used": total - free, "gpu_memory_total": total}
        return out

    # Called only from the engine thread

    def _loop(self) -> None:
        while True:
            with self.wake:
                while not (self.waiting or self.running or self.stopping):
                    self.wake.wait()
                if self.stopping:
                    break
            try:
                self.step()
            except Exception:  # one bad step must not leave every later client hanging
                log.exception("engine step failed")
                for r in self.running:
                    self._finish(r, "error")
                self.running.clear()
        for r in [*self.running, *self.waiting]:
            self._finish(r, "cancelled")
        self.running.clear()
        self.waiting.clear()

    def step(self) -> None:
        """Drop finished work, let new requests in, then give every running request one token."""
        self._remove_done()
        if self.mode != "static" or not self.running:
            while new := self._admit():
                self._prefill(new)
                if self.mode != "static":
                    break  # one group per step, so running requests are not held up for long
            self._remove_done()  # max_tokens=1, or the first token was end-of-text
        if self.running:
            self._decode()

    def _admit(self) -> list[Request]:
        new: list[Request] = []
        longest = 0
        with self.wake:
            while self.waiting and len(self.running) + len(new) < self.max_batch:
                r = self.waiting[0]
                if r.cancelled:
                    self._finish(self.waiting.popleft(), "cancelled")
                    continue
                # Prompts are padded to the longest, so the cost is rows x longest. Capping it
                # bounds how long running requests pause for newcomers. One always gets in.
                longest = max(longest, len(r.prompt))
                if new and longest * (len(new) + 1) > self.prefill_budget:
                    break
                new.append(self.waiting.popleft())
        return new

    def _prefill(self, new: list[Request]) -> None:
        first_row = len(self.running)
        self.running += new  # first, so that a failure below still reports back to them
        self._forward(new, [r.prompt for r in new], [0] * len(new), first_row)

    def _decode(self) -> None:
        batch = self.running
        if self.mode == "naive":
            self._forward(batch, [r.prompt + r.output for r in batch], [0] * len(batch), 0)
        else:
            self._forward(batch, [r.output[-1:] for r in batch], [r.cached for r in batch], 0)

    def _forward(self, batch, token_lists, starts, first_row) -> None:
        width = max(map(len, token_lists))
        tokens = torch.tensor([t + [0] * (width - len(t)) for t in token_lists])
        last = torch.tensor([len(t) - 1 for t in token_lists])
        logits = self.model(
            tokens.to(self.device),
            torch.tensor(starts, device=self.device),
            last.to(self.device),
            self.cache,
            first_row,
            max(starts) + width,
        )
        chosen = sample(logits, [r.temperature for r in batch], [r.top_p for r in batch]).tolist()
        now = time.perf_counter()
        self.stats.step(len(batch))
        for r, token in zip(batch, chosen, strict=True):
            r.output.append(token)
            r.first_token = r.first_token or now
            if r.ignore_eos or token not in self.model.cfg.eos_token_ids:
                r.on_token(token, None)

    def _remove_done(self) -> None:
        i = 0
        while i < len(self.running):
            r = self.running[i]
            if r.cancelled:
                reason = "cancelled"
            elif not r.ignore_eos and r.output[-1] in self.model.cfg.eos_token_ids:
                reason = "stop"
            elif len(r.output) >= r.max_tokens:
                reason = "length"
            else:
                i += 1
                continue
            # Fill the hole with the last row, so the running rows stay packed at the front and
            # the GPU never works on empty ones.
            tail = self.running.pop()
            if tail is not r:
                self.cache.move_row(len(self.running), i, tail.cached)
                self.running[i] = tail
            self._finish(r, reason)

    def _finish(self, r: Request, reason: str) -> None:
        self.stats.finish(r, reason)
        r.on_token(None, reason)


def sample(logits, temperature: list[float], top_p: list[float]):
    """Pick one token per row. Temperature 0 means always take the most likely token."""
    best = logits.argmax(-1)
    if not any(temperature):
        return best
    t = torch.tensor(temperature, device=logits.device)[:, None]
    p = torch.tensor(top_p, device=logits.device)[:, None]
    probs, order = torch.softmax(logits / t.clamp(min=1e-5), -1).sort(-1, descending=True)
    # Keep tokens until their total reaches top_p. The first is always kept.
    probs[probs.cumsum(-1) - probs >= p] = 0
    probs[:, 0].clamp_(min=1e-9)
    drawn = order.gather(-1, torch.multinomial(probs, 1))[:, 0]
    return torch.where(t[:, 0] > 0, drawn, best)
