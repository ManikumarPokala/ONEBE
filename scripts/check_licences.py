#!/usr/bin/env python3
"""Dependency licence gate (CLAUDE.md Rules 4 and 5, E18-S04).

Lists the licences of every installed Python package (apps/api, contracts, services/media) and every npm
package (pnpm workspace), then fails on anything not on the allow-list. Copyleft or
unrecognised licences pass only through a named exception below, which must match the exact
licence string and be recorded in docs/THIRD_PARTY_LICENSES.md. A licence change therefore
fails the gate until someone reviews it.

Run from the repository root after `uv sync` (apps/api, contracts, services/media) and `pnpm install`:
    python3 scripts/check_licences.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_PROJECTS = ["apps/api", "contracts", "services/media"]
OWN_PACKAGES = {"onebe-api", "onebe-contracts", "onebe-media", "@onebe/web", "onebe"}

ALLOWED = re.compile(
    r"\b(MIT|BSD|Apache|ISC|PSFL?|Python Software Foundation|Python-2\.0|MPL|Mozilla Public"
    r"|CC0|BlueOak|Unlicense|0BSD|Zlib|Public Domain|OFL|SIL Open Font)\b",
    re.IGNORECASE,
)
DENIED = re.compile(
    r"(\bA?GPL|\bLGPL|General Public License|\bSSPL|\bBUSL|Business Source|Commons[- ]Clause"
    r"|Elastic License|Proprietary|Non-?Commercial|\bNC\b|UNKNOWN|UNLICENSED"
    r"|\bcustom\b|[-\s]style\b|[-\s]like\b|\bpaid\b|\bfee\b)",
    re.IGNORECASE,
)
# SPDX licence exceptions that only add permissions. Anything else after WITH fails.
KNOWN_EXCEPTIONS = {
    "llvm-exception", "classpath-exception-2.0", "gcc-exception-3.1", "gcc-exception-2.0",
    "autoconf-exception-3.0", "bison-exception-2.2", "font-exception-2.0", "swift-exception",
    "openjdk-assembly-exception-1.0", "libtool-exception", "linux-syscall-note",
}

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
    # services/media (ADR 0007). Each is permissive by its LICENSE file, but its metadata
    # string is free text the parser cannot judge. Multi-line metadata matches on its title line.
    ("python", "pyglet"): (
        "UNKNOWN",
        "BSD-3-Clause per its bundled LICENSE file; metadata declares no licence (via Manim)",
    ),
    ("python", "reportlab"): (
        "BSD License; BSD license (see license.txt for details), Copyright (c) 2000-2025, "
        "ReportLab Inc.",
        "BSD-3-Clause toolkit (LICENSE file); PDF handouts",
    ),
    ("python", "scipy"): (
        "BSD License; Copyright (c) 2001-2002 Enthought, Inc. 2003, SciPy Developers.",
        "BSD-3-Clause (LICENSE.txt); bundled libraries are BSD/MIT-style (via Manim)",
    ),
    ("python", "pypdfium2"): (
        "BSD-3-Clause, Apache-2.0, dependency licenses",
        "Apache-2.0 / BSD-3-Clause; bundles PDFium (BSD-3-Clause) and permissive dependency "
        "licences; docs CC-BY-4.0. Dev only: renders review stills",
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


def _term_verdict(term: str) -> str | None:
    if DENIED.search(term):
        return "copyleft, restricted or unknown licence"
    if not ALLOWED.search(term):
        return "licence not on the allow-list"
    return None


def _split(expression: str, operator: str) -> list[str]:
    """Split at a top-level SPDX operator (AND / OR), ignoring nested parentheses."""
    parts, depth, start, position = [], 0, 0, 0
    for token in re.split(r"(\(|\)|\s+)", expression):
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
        elif depth == 0 and token and token.upper() == operator:
            parts.append(expression[start:position])
            start = position + len(token)
        position += len(token)
    parts.append(expression[start:])
    return [p.strip() for p in parts if p.strip()]


def _unwrap(text: str) -> str:
    """Drop parentheses that enclose the whole expression."""
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        for index, char in enumerate(text):
            depth += {"(": 1, ")": -1}.get(char, 0)
            if depth == 0 and index < len(text) - 1:
                return text  # the opening parenthesis closes before the end
        text = text[1:-1].strip()
    return text


def expression_verdict(expression: str) -> str | None:
    """SPDX-style expressions: every AND term must pass; at least one OR term must pass.

    Free-text licences (pip-licenses joins classifiers with "; ") are treated as AND: each
    stated licence has to be acceptable, so "MIT AND CC-BY-SA-4.0" cannot pass on its MIT half.
    "X WITH exception" is judged on X, because an SPDX exception only adds permissions.
    """
    text = _unwrap(expression.strip())
    if text.count("(") != text.count(")"):
        return "malformed licence expression"
    alternatives = _split(text, "OR")
    if len(alternatives) > 1:
        reasons = [expression_verdict(a) for a in alternatives]
        return None if any(r is None for r in reasons) else reasons[0]
    # pip-licenses joins classifiers with "; "; free text also uses commas and slashes.
    terms = [
        t for part in _split(text, "AND") for t in re.split(r";\s*|,\s*|\s+/\s+", part) if t.strip()
    ]
    if len(terms) > 1:
        for term in terms:
            reason = expression_verdict(term)
            if reason:
                return f"{reason} in {term.strip()!r}"
        return None
    base, *exception = re.split(r"\s+WITH\s+", text, maxsplit=1, flags=re.IGNORECASE)
    if exception and exception[0].strip().lower() not in KNOWN_EXCEPTIONS:
        return f"unrecognised licence exception {exception[0].strip()!r}"
    return _term_verdict(base)


def verdict(ecosystem: str, name: str, licence: str) -> str | None:
    """None when allowed, else the reason it fails."""
    if name in OWN_PACKAGES:
        return None
    exception = EXCEPTIONS.get((ecosystem, name.lower()))
    if exception:
        expected, _reason = exception
        title = next((line.strip() for line in licence.splitlines() if line.strip()), "")
        return None if expected in (licence, title) else f"exception expects {expected!r}"
    if "\n" in licence.strip():
        # Some packages put the whole licence text in the metadata; judge it by its title line.
        licence = next(line for line in licence.splitlines() if line.strip())
    return expression_verdict(licence)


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
