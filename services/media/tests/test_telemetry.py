from __future__ import annotations

import subprocess
import sys

from onebe_media.telemetry import Stopwatch


def test_stopwatch_counts_own_and_child_cpu_time() -> None:
    with Stopwatch() as own:
        sum(i * i for i in range(300_000))
    assert own.cpu_s > 0
    assert own.wall_s > 0
    with Stopwatch() as child:
        subprocess.run([sys.executable, "-c", "sum(i * i for i in range(2_000_000))"], check=True)
    assert child.cpu_s > 0.01
