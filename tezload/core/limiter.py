"""Speed limit: a token bucket. Tokens are bytes, and they refill at the chosen speed."""

import asyncio
import time


class TokenBucket:
    # Unused speed is kept for this long. It must be longer than a slow disk flush (0.4 seconds was
    # measured), or a busy PC would download slower than the limit.
    BURST_SECONDS = 0.5

    def __init__(self, rate: int | None = None):
        self._rate = rate or None
        self._tokens = 0.0
        self._last = time.monotonic()
        self._turn = asyncio.Lock()
        self._changed = asyncio.Event()

    @property
    def rate(self) -> int | None:
        return self._rate

    def set_rate(self, rate: int | None) -> None:
        self._refill()
        self._rate = rate or None
        if self._rate is None:
            self._tokens = 0.0
        self._changed.set()  # wake a waiting download, so the new speed starts at once

    def _refill(self) -> None:
        now = time.monotonic()
        if self._rate:
            most = self._rate * self.BURST_SECONDS
            self._tokens = min(most, self._tokens + (now - self._last) * self._rate)
        self._last = now

    async def take(self, count: int) -> None:
        """Pay for bytes that were received, waiting until the bucket is no longer in debt."""
        if self._rate is None:
            return
        async with self._turn:  # first come, first served
            self._refill()
            self._tokens -= count
            while self._rate and self._tokens < 0:
                self._changed.clear()
                try:
                    async with asyncio.timeout(-self._tokens / self._rate):
                        await self._changed.wait()
                except TimeoutError:
                    pass
                self._refill()
