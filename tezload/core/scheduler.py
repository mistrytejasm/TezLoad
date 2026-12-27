"""Start and stop times of queues. All times are local. Pure functions plus one small class."""

import datetime as dt
from collections.abc import Callable, Iterable

from tezload.core.models import Queue, Schedule

DAY = dt.timedelta(days=1)


def check_schedule(plan: Schedule) -> None:
    """Raises ValueError with a readable text."""
    try:
        start = dt.time.fromisoformat(plan.start)
        stop = dt.time.fromisoformat(plan.stop) if plan.stop else None
        if plan.date:
            dt.date.fromisoformat(plan.date)
    except (TypeError, ValueError):
        raise ValueError("The time or date is not valid") from None
    if stop == start:
        raise ValueError("The start and stop times must be different")
    if not plan.date and not plan.days:
        raise ValueError("Choose at least one day")
    if any(day not in range(7) for day in plan.days):
        raise ValueError("The day is not valid")


def windows(plan: Schedule, first: dt.date, last: dt.date):
    """Every (start, stop or None) whose start is on a day from first to last."""
    start = dt.time.fromisoformat(plan.start)
    stop = dt.time.fromisoformat(plan.stop) if plan.stop else None
    day = first
    while day <= last:
        if day.isoformat() == plan.date if plan.date else day.weekday() in plan.days:
            begin = dt.datetime.combine(day, start)
            end = None
            if stop:
                end = dt.datetime.combine(day + DAY if stop < start else day, stop)
            yield begin, end
        day += DAY


def is_open(plan: Schedule, now: dt.datetime) -> bool:
    """True inside a start-stop window. A schedule without a stop time has no window."""
    return any(
        end is not None and begin <= now < end
        for begin, end in windows(plan, now.date() - DAY, now.date())
    )


def last_action(plan: Schedule, after: dt.datetime, until: dt.datetime) -> str | None:
    """The newest "start" or "stop" with after < time <= until. Covers a PC that was asleep."""
    if until <= after:  # the clock was moved back
        return None
    first = max(after.date() - DAY, until.date() - 7 * DAY)
    moments = []
    for begin, end in windows(plan, first, until.date()):
        moments.append((begin, "start"))
        if end:
            moments.append((end, "stop"))
    due = [m for m in moments if after < m[0] <= until]
    # At the same moment, "start" of the next window wins over "stop" of the previous one.
    return max(due, key=lambda m: (m[0], m[1] == "start"))[1] if due else None


class Scheduler:
    def __init__(self, clock: Callable[[], dt.datetime] = dt.datetime.now):
        self.clock = clock
        self.last: dt.datetime | None = None

    def due(self, queues: Iterable[Queue]) -> list[tuple[int, str]]:
        """What to do now, as (queue id, "start" or "stop")."""
        now, before = self.clock(), self.last
        self.last = now
        result = []
        for queue in queues:
            if not queue.schedule:
                continue
            if before is None:  # the app has just started
                action = "start" if is_open(queue.schedule, now) else None
            else:
                action = last_action(queue.schedule, before, now)
            if action:
                result.append((queue.id, action))
        return result
