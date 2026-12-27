"""Splits a file into parts. Everything runs in one event loop, so no locks are needed."""

from collections.abc import Sequence
from dataclasses import dataclass

from tezload.core.models import SegmentState

MIN_SPLIT = 1024 * 1024  # do not create pieces smaller than 1 MB


@dataclass(slots=True)
class Segment:
    id: int
    start: int  # first byte
    end: int  # last byte, included
    pos: int  # next byte to write
    active: bool = False

    @property
    def remaining(self) -> int:
        return max(0, self.end - self.pos + 1)


class SegmentMap:
    def __init__(self, size: int, connections: int, min_split: int = MIN_SPLIT):
        if size <= 0 or connections <= 0 or min_split <= 0:
            raise ValueError("size, connections and min_split must be positive")
        self.size = size
        self.min_split = min_split
        count = max(1, min(connections, size // min_split))
        step = size // count
        self.segments = []
        for i in range(count):
            start = i * step
            end = size - 1 if i == count - 1 else start + step - 1
            self.segments.append(Segment(i, start, end, start))

    @classmethod
    def restore(cls, size: int, states: Sequence[SegmentState], min_split: int = MIN_SPLIT):
        """Rebuild a saved map. Raises ValueError unless it covers every byte exactly once."""
        result = cls(size, 1, min_split)
        expected = 0
        for state in sorted(states, key=lambda s: s.start):
            if state.start != expected or not state.start <= state.pos <= state.end + 1:
                raise ValueError("saved segments do not fit together")
            if state.end < state.start:
                raise ValueError("saved segment is empty")
            expected = state.end + 1
        if expected != size:
            raise ValueError("saved segments do not cover the file")
        ordered = sorted(states, key=lambda s: s.id)
        if [s.id for s in ordered] != list(range(len(ordered))):
            raise ValueError("saved segment numbers are wrong")
        result.segments = [Segment(s.id, s.start, s.end, s.pos) for s in ordered]
        return result

    def states(self) -> list[SegmentState]:
        """Copies that are safe to save or to give to another thread."""
        return [SegmentState(s.id, s.start, s.end, s.pos) for s in self.segments]

    @property
    def done_bytes(self) -> int:
        return sum(s.pos - s.start for s in self.segments)

    @property
    def done(self) -> bool:
        return all(s.remaining == 0 for s in self.segments)

    def next_work(self) -> Segment | None:
        """Give a free connection something to do."""
        # 1. Take a waiting segment first.
        for seg in self.segments:
            if not seg.active and seg.remaining:
                seg.active = True
                return seg
        # 2. Otherwise take half of the largest running segment.
        big = max(self.segments, key=lambda s: s.remaining)
        if big.remaining < 2 * self.min_split:
            return None
        middle = big.pos + big.remaining // 2
        new = Segment(len(self.segments), middle, big.end, middle, active=True)
        big.end = middle - 1
        self.segments.append(new)
        return new

    @staticmethod
    def accept(seg: Segment, chunk: bytes) -> bytes:
        """Cut off bytes past the end, because a split may have moved it."""
        return chunk[: seg.remaining]
