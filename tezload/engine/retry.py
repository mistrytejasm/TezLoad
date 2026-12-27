"""Growing waits with some randomness, so many connections do not all retry at once."""

import asyncio
import random

from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, Temporary


class Backoff:
    def __init__(self, config: EngineConfig):
        self.config = config
        self.failures = 0

    def reset(self) -> None:
        self.failures = 0

    @property
    def exhausted(self) -> bool:
        return self.failures >= self.config.max_retries

    def delay(self, error: Temporary) -> float:
        cfg = self.config
        grown = min(cfg.retry_cap, cfg.retry_base * 2 ** min(self.failures, 30))
        own = grown * random.uniform(0.5, 1.0)
        return max(own, error.wait or 0)

    async def wait(self, error: Temporary) -> None:
        if self.exhausted:
            raise DownloadError(error.code, error.message) from error
        if error.wait is not None and error.wait > self.config.longest_server_wait:
            minutes = round(error.wait / 60)
            raise DownloadError(error.code, f"The server asks us to wait {minutes} minutes")
        delay = self.delay(error)
        self.failures += 1
        await asyncio.sleep(delay)
