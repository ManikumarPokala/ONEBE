#!/usr/bin/env python3
"""Dependency licence gate (CLAUDE.md Rules 4 and 5, E18-S04).

Lists the licences of every installed Python package (apps/api, contracts) and every npm
package (pnpm workspace), then fails on anything not on the allow-list. Copyleft or
unrecognised licences pass only through a named exception below, which must match the exact
licence string and be recorded in docs/THIRD_PARTY_LICENSES.md. A licence change therefore
fails the gate until someone reviews it.

Run from the repository root after `uv sync` (apps/api, contracts) and `pnpm install`:
    python3 scripts/check_licences.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_PROJECTS = ["apps/api", "contracts"]
OWN_PACKAGES = {"onebe-api", "onebe-contracts", "@onebe/web", "onebe"}

ALLOWED = re.compile(
    r"\b(MIT|BSD|Apache|ISC|PSF|Python Software Foundation|Python-2\.0|MPL|Mozilla Public"
    r"|CC0|BlueOak|Unlicense|0BSD|Zlib|Public Domain)\b",
    re.IGNORECASE,
)
DENIED = re.compile(
    r"(\bA?GPL|\bLGPL|General Public License|\bSSPL|\bBUSL|Business Source|Commons Clause"
    r"|Elastic License|Proprietary|Non-?Commercial|\bNC\b|UNKNOWN|UNLICENSED)",
    re.IGNORECASE,
)

# (ecosystem, package) -> (exact licence string, reason). Keep in step with THIRD_PARTY_LICENSES.md.
EXCEPTIONS: dict[tuple[str, str], tuple[str, str]] = {
    ("python", "psycopg"): (
        "LGPL-3.0-only",
        "PostgreSQL driver, used unmodified in internal services (ADR 0003)",
    ),
    ("python", "psycopg-binary"): (
        "LGPL-3.0-only",
        "Binary build of psycopg, used unmodified in internal services (ADR 0003)",
    ),
    ("npm", "caniuse-lite"): (
        "CC-BY-4.0",
        "Browser-support data read at build time by browserslist; not shipped",
    ),
}


def run(command: list[str], cwd: Path) -> str:
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        sys.exit(f"{' '.join(command)} failed in {cwd}:\n{result.stderr}")
    return result.stdout


def python_packages(project: str) -> list[tuple[str, str]]:
    output = run(["uv", "run", "--frozen", "pip-licenses", "--format=json"], ROOT / project)
    return [(p["Name"], p["License"]) for p in json.loads(output)]


def npm_packages() -> list[tuple[str, str]]:
    output = run(["pnpm", "licenses", "list", "--json"], ROOT)
    return [(p["name"], licence) for licence, pkgs in json.loads(output).items() for p in pkgs]


def verdict(ecosystem: str, name: str, licence: str) -> str | None:
    """None when allowed, else the reason it fails."""
    if name in OWN_PACKAGES:
        return None
    exception = EXCEPTIONS.get((ecosystem, name.lower()))
    if exception:
        expected, _reason = exception
        return None if licence == expected else f"exception expects {expected!r}"
    if DENIED.search(licence):
        return "copyleft, restricted or unknown licence"
    if not ALLOWED.search(licence):
        return "licence not on the allow-list"
    return None


def main() -> int:
    inventory: list[tuple[str, str, str]] = []
    for project in PYTHON_PROJECTS:
        inventory += [("python", n, lic) for n, lic in python_packages(project)]
    inventory += [("npm", n, lic) for n, lic in npm_packages()]

    failures = []
    for ecosystem, name, licence in sorted(set(inventory)):
        reason = verdict(ecosystem, name, licence)
        if reason:
            failures.append(f"  {ecosystem}:{name}: {licence.splitlines()[0][:80]!r} ({reason})")

    print(f"Checked {len(set(inventory))} packages; {len(EXCEPTIONS)} recorded exceptions.")
    if failures:
        print("Licence gate FAILED. Record a reviewed exception or replace the package:")
        print("\n".join(failures))
        return 1
    print("Licence gate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
