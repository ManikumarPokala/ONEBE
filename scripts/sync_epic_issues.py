"""Sync GitHub epic issue bodies and labels from docs/delivery/TRACEABILITY.md.

Run from the repo root with an authenticated gh CLI: python3 scripts/sync_epic_issues.py
"""
import re, subprocess, json
src = open("docs/delivery/TRACEABILITY.md").read()
issues = dict(re.findall(r"^\| (E\d+) .*?\| \[#(\d+)\]", src, re.M))
def phases_of(txt):
    out=set()
    for a,b in re.findall(r"(\d)\s*[–-]\s*(\d)", txt): out|=set(range(int(a),int(b)+1))
    out|={int(x) for x in re.findall(r"\d", re.sub(r"\d\s*[–-]\s*\d","",txt))}
    return sorted(out)
for b in re.split(r"^### ", src, flags=re.M)[1:]:
    head=b.splitlines()[0]
    m=re.match(r"(E\d+) (.+?) \[(ws:\w+)\] — Phases? ([\d–, ]+) — (.+)", head)
    if not m: continue
    eid,title,ws,ph,prd=m.groups(); n=issues[eid]
    rows=[r for r in b.splitlines() if r.startswith(f"| {eid}-S")]
    lines=[f"**Epic {eid}: {title}**","",f"- Owner workstream: `{ws}` (a story may name a different owner in brackets)",f"- Planned phase(s): {ph}",f"- PRD: {prd}",
           f"- Source of truth: https://github.com/ManikumarPokala/ONEBE/blob/main/docs/delivery/TRACEABILITY.md (section {eid}). This issue is synced from that file.","","### Stories",""]
    for r in rows:
        c=[x.strip() for x in r.strip("|").split("|")]
        lines.append(f"- [ ] **{c[0]} {c[1]}** — AC: {c[2]}")
    cur=json.loads(subprocess.run(["gh","issue","view",n,"--json","labels"],capture_output=True,text=True).stdout)["labels"]
    cur={l["name"] for l in cur}
    want={"type:epic",ws}|{f"phase:{p}" for p in phases_of(ph)}
    args=["gh","issue","edit",n,"--title",f"[EPIC] {eid} {title}","--body","\n".join(lines)]
    for l in want-cur: args+=["--add-label",l]
    for l in cur-want: args+=["--remove-label",l]
    subprocess.run(args,check=True,capture_output=True)
    print(eid,n,len(rows),sorted(want))
