"""A real worker process with fake agents, killed mid-step by the crash/resume integration test.

Usage: python -m tests.engine_worker_process <database_url> <call_log_path>
The `curriculum` agent blocks for a minute so the test can kill the process while it runs.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from onebe_api.config import Settings
from onebe_api.engine import AgentContext, AgentOutput, AgentRegistry, EngineSettings
from onebe_api.worker import run

from .engine_support import DOC_SCHEMA_ID, FakeAgent, echo_doc, make_agents, make_schemas


class FileLoggedAgent(FakeAgent):
    """Appends `step_key` to a shared file on every call, durably, before working."""

    log_path: Path = Path()
    block_seconds: float = 0.0

    def run(self, context: AgentContext, inputs: Mapping[str, dict[str, Any]]) -> AgentOutput:
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(f"{os.getpid()} {context.step_key}\n")
            handle.flush()
            os.fsync(handle.fileno())
        if self.block_seconds:
            time.sleep(self.block_seconds)
        return AgentOutput(doc=echo_doc(context, inputs, self.version))


def logged_registry(log_path: Path, *, block: str | None = None) -> AgentRegistry:
    agents = []
    for name, agent in make_agents().items():
        logged = FileLoggedAgent(name=name, role=agent.role, output_schema=DOC_SCHEMA_ID)
        logged.log_path = log_path
        logged.block_seconds = 60.0 if name == block else 0.0
        agents.append(logged)
    return AgentRegistry(agents)


def main(argv: list[str]) -> int:
    database_url, log_path = argv[0], Path(argv[1])
    return run(
        drain=False,
        concurrency=1,
        settings=Settings(database_url=database_url, log_level="WARNING", _env_file=None),
        engine_settings=EngineSettings(lease_seconds=2.0, heartbeat_seconds=0.5),
        registry=logged_registry(log_path, block="curriculum"),
        schemas=make_schemas(),
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
