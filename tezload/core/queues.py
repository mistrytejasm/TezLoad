"""Runs queues: starts waiting downloads in order, up to each queue's limit."""

from collections.abc import Callable

from tezload.core import events as ev
from tezload.core.manager import DownloadManager
from tezload.core.models import Download, Queue, Status


class QueueRunner:
    def __init__(self, manager: DownloadManager, finished: Callable[[Queue], None]):
        self.manager = manager
        self.queues: dict[int, Queue] = {}
        self.running: set[int] = set()
        self._worked: set[int] = set()  # queues that started something since they began
        self._finished = finished

    def waiting(self, queue_id: int) -> list[Download]:
        found = [
            item
            for item in self.manager.items.values()
            if item.queue_id == queue_id
            and item.status is Status.QUEUED
            and self.manager.can_start(item.id)
        ]
        return sorted(found, key=lambda item: (item.queue_order or 0, item.id))

    def active(self, queue_id: int) -> list[Download]:
        items = self.manager.items.values()
        return [i for i in items if i.queue_id == queue_id and self.manager.is_running(i.id)]

    def _open(self, queue_id: int) -> bool:
        """Something still has to be done, also when it is just being moved to another folder."""
        return any(
            item.queue_id == queue_id
            and item.status is Status.QUEUED
            and item.id not in self.manager.held
            for item in self.manager.items.values()
        )

    def start(self, queue_id: int) -> None:
        if queue_id not in self.running:
            self.running.add(queue_id)
            self._worked.discard(queue_id)
            self.manager.emit(ev.QueueStateChanged(queue_id, True))
        self.fill(queue_id)

    async def stop(self, queue_id: int) -> None:
        """Pause what is running, and leave it waiting for the next start."""
        self._end(queue_id)
        for item in self.active(queue_id):
            if item.id not in self.manager.items:
                continue  # removed in the meantime
            await self.manager.pause(item.id)
            self.manager.requeue(item.id)

    def _end(self, queue_id: int) -> None:
        if queue_id in self.running:
            self.running.discard(queue_id)
            self.manager.emit(ev.QueueStateChanged(queue_id, False))

    def fill(self, queue_id: int) -> None:
        if queue_id not in self.running:
            return
        free = self.queues[queue_id].max_active - len(self.active(queue_id))
        for item in self.waiting(queue_id)[: max(0, free)]:
            self._worked.add(queue_id)
            self.manager.start(item)
        if not self.active(queue_id) and not self._open(queue_id):
            self._end(queue_id)
            if queue_id in self._worked:
                self._finished(self.queues[queue_id])

    def job_ended(self, item: Download) -> None:
        for queue_id in list(self.running):
            self.fill(queue_id)
