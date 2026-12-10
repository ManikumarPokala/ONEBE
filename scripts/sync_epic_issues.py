"""Sync GitHub epic issue bodies and labels from docs/delivery/TRACEABILITY.md.

Run from the repo root with an authenticated gh CLI:

    python3 scripts/sync_epic_issues.py            # update issues
    python3 scripts/sync_epic_issues.py --dry-run  # report differences only
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

TRACEABILITY = Path("docs/delivery/TRACEABILITY.md")
REPO_URL = "https://github.com/ManikumarPokala/ONEBE"
MANAGED_LABEL = re.compile(r"^(type:epic|ws:\w+|phase:\d)$")
HEADER = re.compile(r"(E\d+) (.+?) \[(ws:\w+)\] — Phases? ([\d–, ]+) — (.+)")


def phases_of(text: str) -> list[int]:
    """Expand '1, 3–7' into [1, 3, 4, 5, 6, 7]."""
    phases: set[int] = set()
    for start, end in re.findall(r"(\d)\s*[–-]\s*(\d)", text):
        phases.update(range(int(start), int(end) + 1))
    singles = re.sub(r"\d\s*[–-]\s*\d", "", text)
    phases.update(int(d) for d in re.findall(r"\d", singles))
    return sorted(phases)


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def build_body(eid: str, title: str, ws: str, phases: str, prd: str, rows: list[str]) -> str:
    lines = [
        f"**Epic {eid}: {title}**",
        "",
        f"- Owner workstream: `{ws}` (a story may name a different owner in brackets)",
        f"- Planned phase(s): {phases}",
        f"- PRD: {prd}",
        f"- Source of truth: {REPO_URL}/blob/main/{TRACEABILITY} (section {eid}). "
        "This issue is synced from that file.",
        "",
        "### Stories",
        "",
    ]
    for row in rows:
        story_id, story, criteria = [c.strip() for c in row.strip("|").split("|")][:3]
        lines.append(f"- [ ] **{story_id} {story}** — AC: {criteria}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="report differences, change nothing")
    dry_run = parser.parse_args().dry_run

    source = TRACEABILITY.read_text(encoding="utf-8")
    issue_numbers = dict(re.findall(r"^\| (E\d+) .*?\| \[#(\d+)\]", source, re.M))
    for block in re.split(r"^### ", source, flags=re.M)[1:]:
        match = HEADER.match(block.splitlines()[0])
        if not match:
            continue
        eid, title, ws, phases, prd = match.groups()
        number = issue_numbers[eid]
        rows = [r for r in block.splitlines() if r.startswith(f"| {eid}-S")]
        body = build_body(eid, title, ws, phases, prd, rows)
        current = json.loads(gh("issue", "view", number, "--json", "title,body,labels"))
        # Only labels this script owns are compared and changed. Others (blocker, po-decision,
        # severity:*) are left alone. Extra ws:* and phase:* labels are removed: an epic has
        # exactly one owner workstream and the phases its stories list.
        have = {label["name"] for label in current["labels"] if MANAGED_LABEL.match(label["name"])}
        want = {"type:epic", ws} | {f"phase:{p}" for p in phases_of(phases)}
        new_title = f"[EPIC] {eid} {title}"
        changed = current["body"].strip() != body.strip() or current["title"] != new_title or have != want
        print(f"{eid} #{number}: {len(rows)} stories, {'differs' if changed else 'in sync'}")
        if not changed or dry_run:
            continue
        args = ["issue", "edit", number, "--title", new_title, "--body", body]
        for label in sorted(want - have):
            args += ["--add-label", label]
        for label in sorted(have - want):
            args += ["--remove-label", label]
        gh(*args)


if __name__ == "__main__":
    main()
