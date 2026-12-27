"""Engine settings that do not belong to one download."""

from dataclasses import dataclass


@dataclass(slots=True)
class EngineConfig:
    proxy: str | None = None  # http://, https:// or socks5://; None follows the system setting
    connect_timeout: float = 15
    read_timeout: float = 30
    max_retries: int = 8  # tries in a row without receiving anything new
    retry_base: float = 1.0
    retry_cap: float = 60.0
    longest_server_wait: float = 600.0  # give up if Retry-After asks for more
    save_interval: float = 1.0
    progress_interval: float = 0.25
    min_split: int = 1024 * 1024
