"""Wall and CPU time for one step of a generation run (CLAUDE.md: log render time).

CPU seconds count this process (all threads) plus child processes that have finished, such
as FFmpeg runs, which is what Cloud Run Jobs bills as vCPU time (ADR 0009).
"""

from __future__ import annotations

import resource
import time
from dataclasses import dataclass


def _cpu_now() -> float:
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + children.ru_utime + children.ru_stime


@dataclass
class Stopwatch:
    """``with Stopwatch() as sw: ...`` then ``sw.wall_s`` and ``sw.cpu_s``."""

    wall_s: float = 0.0
    cpu_s: float = 0.0

    def __enter__(self) -> Stopwatch:
        self._wall0, self._cpu0 = time.perf_counter(), _cpu_now()
        return self

    def __exit__(self, *_: object) -> None:
        self.wall_s = time.perf_counter() - self._wall0
        self.cpu_s = _cpu_now() - self._cpu0
