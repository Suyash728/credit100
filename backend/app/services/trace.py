"""Replayable per-run trace feeding the UI over SSE."""

from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import dataclass, field


@dataclass
class RunTrace:
    _events: list[dict] = field(default_factory=list)
    _closed: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _listeners: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = field(default_factory=set)

    def _wake(self) -> None:
        for loop, ready in self._listeners:
            loop.call_soon_threadsafe(ready.set)

    def append(self, event: dict) -> None:
        with self._lock:
            self._events.append(event)
            self._wake()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._wake()

    def events(self) -> list[dict]:
        with self._lock:
            return self._events.copy()

    async def stream(self, cursor: int = 0):
        loop = asyncio.get_running_loop()
        ready = asyncio.Event()
        listener = (loop, ready)
        with self._lock:
            self._listeners.add(listener)
        try:
            while True:
                with self._lock:
                    events = self._events[cursor:]
                    closed = self._closed
                    ready.clear()
                for event in events:
                    yield event
                cursor += len(events)
                if closed:
                    return
                try:
                    await asyncio.wait_for(ready.wait(), timeout=15)
                except TimeoutError:
                    yield None
        finally:
            with self._lock:
                self._listeners.remove(listener)


_runs: dict[str, RunTrace] = {}


def open_run(run_id: str) -> RunTrace:
    run = RunTrace()
    _runs[run_id] = run
    return run


def remove_run(run_id: str) -> None:
    if run := _runs.pop(run_id, None):
        run.close()


def emit(
    run_id: str, node: str, status: str, tier_used: str | None = None, ms: int = 0, **extra
) -> None:
    if run := _runs.get(run_id):
        run.append(
            {
                "node": node,
                "status": status,
                "tier_used": tier_used,
                "ms": ms,
                "ts": time.time(),
                **extra,
            }
        )


def events(run_id: str) -> list[dict]:
    run = _runs.get(run_id)
    return run.events() if run else []
