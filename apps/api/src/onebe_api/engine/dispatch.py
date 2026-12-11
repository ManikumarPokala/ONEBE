"""Job dispatch: how a ready step reaches a worker (ADR 0004).

The database rows are the source of truth; a job only says "look at step N". A missing job is
repaired by the sweep, and a duplicate job is harmless because claiming a step is exclusive.
`ProcrastinateDispatcher` inserts jobs on the caller's own connection, inside its transaction,
so a step is enqueued if and only if the state change that made it ready commits.
"""

from __future__ import annotations

import heapq
import itertools
import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Protocol

from sqlalchemy.orm import Session

from onebe_api.engine.config import QUEUE

if TYPE_CHECKING:
    import procrastinate

logger = logging.getLogger(__name__)

EXECUTE_STEP_TASK = "onebe.engine.execute_step"
SWEEP_TASK = "onebe.engine.sweep"


class Dispatcher(Protocol):
    def enqueue(
        self, session: Session, step_ids: Sequence[int], *, delay_seconds: float = 0.0
    ) -> None:
        """Queue one job per step, after `delay_seconds`, in `session`'s transaction."""
        ...


class ProcrastinateDispatcher:
    """Defers `onebe.engine.execute_step` jobs on the session's psycopg connection."""

    def __init__(self, app: procrastinate.App) -> None:
        self._app = app

    def enqueue(
        self, session: Session, step_ids: Sequence[int], *, delay_seconds: float = 0.0
    ) -> None:
        from procrastinate.exceptions import AlreadyEnqueued

        schedule_in = {"seconds": delay_seconds} if delay_seconds > 0 else None
        for step_id in step_ids:
            try:
                # A savepoint, because a queueing-lock conflict aborts the statement and
                # would otherwise abort the caller's whole transaction.
                with session.begin_nested():
                    connection = session.connection().connection.dbapi_connection
                    self._app.configure_task(
                        EXECUTE_STEP_TASK,
                        connection=connection,
                        queue=QUEUE,
                        # At most one waiting job per step; a running job does not block this.
                        queueing_lock=f"step:{step_id}",
                        schedule_in=schedule_in,
                    ).defer(step_id=step_id)
            except AlreadyEnqueued:
                logger.debug("step %s already has a waiting job", step_id)


class InlineDispatcher:
    """An in-process queue for tests and local experiments, driven by an injectable clock."""

    def __init__(self, clock: Callable[[], datetime]) -> None:
        self._clock = clock
        self._queue: list[tuple[datetime, int, int]] = []
        self._counter = itertools.count()
        self.enqueued: list[int] = []

    def enqueue(
        self, session: Session, step_ids: Sequence[int], *, delay_seconds: float = 0.0
    ) -> None:
        due = self._clock() + timedelta(seconds=delay_seconds)
        for step_id in step_ids:
            heapq.heappush(self._queue, (due, next(self._counter), step_id))
            self.enqueued.append(step_id)

    def pending(self) -> list[tuple[datetime, int]]:
        return [(due, step_id) for due, _, step_id in sorted(self._queue)]

    def next_due(self) -> datetime | None:
        return self._queue[0][0] if self._queue else None

    def drain(self, execute: Callable[[int], object], *, max_jobs: int = 10_000) -> int:
        """Run every job that is due now (including jobs those jobs enqueue)."""
        ran = 0
        while self._queue and self._queue[0][0] <= self._clock():
            if ran >= max_jobs:
                msg = f"inline queue did not settle after {max_jobs} jobs"
                raise RuntimeError(msg)
            _, _, step_id = heapq.heappop(self._queue)
            execute(step_id)
            ran += 1
        return ran

    def clear(self) -> None:
        self._queue.clear()
