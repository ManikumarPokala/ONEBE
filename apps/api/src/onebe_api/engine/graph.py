"""DAG checks, ordering and input hashing for run step graphs (ADR 0004)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from onebe_api.engine.types import StepSpec

STEP_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\-]{0,119}$")
MAX_STEPS = 2000


class InvalidGraphError(ValueError):
    """The step graph is not a valid DAG (duplicate key, unknown dependency or a cycle)."""


def validate_specs(specs: Sequence[StepSpec]) -> list[StepSpec]:
    """Check the graph and return its steps in a deterministic topological order.

    Ties keep the caller's order, so a stable plan always produces the same `order_index`.
    """
    if not specs:
        raise InvalidGraphError("a run needs at least one step")
    if len(specs) > MAX_STEPS:
        raise InvalidGraphError(f"a run may have at most {MAX_STEPS} steps")
    by_key: dict[str, StepSpec] = {}
    for spec in specs:
        if not STEP_KEY.fullmatch(spec.key):
            raise InvalidGraphError(f"invalid step key {spec.key!r}")
        if spec.key in by_key:
            raise InvalidGraphError(f"duplicate step key {spec.key!r}")
        if spec.max_attempts is not None and not 1 <= spec.max_attempts <= 20:
            raise InvalidGraphError(f"step {spec.key!r}: max_attempts must be 1 to 20")
        by_key[spec.key] = spec
    for spec in specs:
        if len(set(spec.depends_on)) != len(spec.depends_on):
            raise InvalidGraphError(f"step {spec.key!r} lists a dependency twice")
        for dep in spec.depends_on:
            if dep == spec.key:
                raise InvalidGraphError(f"step {spec.key!r} depends on itself")
            if dep not in by_key:
                raise InvalidGraphError(f"step {spec.key!r} depends on unknown step {dep!r}")
    position = {spec.key: index for index, spec in enumerate(specs)}
    order = topological_order({spec.key: spec.depends_on for spec in specs}, position)
    return [by_key[key] for key in order]


def topological_order(
    depends_on: Mapping[str, Iterable[str]], position: Mapping[str, int] | None = None
) -> list[str]:
    """Kahn's algorithm, breaking ties by `position` (caller order)."""
    deps = {key: set(values) for key, values in depends_on.items()}
    rank = position or {key: index for index, key in enumerate(depends_on)}
    dependants: dict[str, set[str]] = {key: set() for key in deps}
    for key, values in deps.items():
        for dep in values:
            dependants[dep].add(key)
    ready = sorted((key for key, values in deps.items() if not values), key=rank.__getitem__)
    order: list[str] = []
    while ready:
        key = ready.pop(0)
        order.append(key)
        for child in dependants[key]:
            deps[child].discard(key)
            if not deps[child]:
                ready.append(child)
        ready.sort(key=rank.__getitem__)
    if len(order) != len(deps):
        cyclic = sorted(key for key, values in deps.items() if values)
        raise InvalidGraphError(f"the step graph has a cycle through {', '.join(cyclic)}")
    return order


def descendants(depends_on: Mapping[str, Iterable[str]], roots: Iterable[str]) -> set[str]:
    """The roots plus every step that depends on them, directly or transitively."""
    dependants: dict[str, set[str]] = {key: set() for key in depends_on}
    for key, values in depends_on.items():
        for dep in values:
            dependants.setdefault(dep, set()).add(key)
    seen: set[str] = set()
    stack = list(roots)
    while stack:
        key = stack.pop()
        if key in seen:
            continue
        seen.add(key)
        stack.extend(dependants.get(key, ()))
    return seen


def canonical_json(value: Any) -> str:
    """Sorted keys, no whitespace, UTF-8: equal documents give equal strings."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def input_hash(
    *,
    agent_name: str,
    output_schema: str,
    params: Mapping[str, Any],
    inputs: Mapping[str, Any],
) -> str:
    """SHA-256 of everything that determines a step's output apart from the model itself."""
    payload = {
        "agent": agent_name,
        "schema": output_schema,
        "params": dict(params),
        "inputs": dict(inputs),
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
