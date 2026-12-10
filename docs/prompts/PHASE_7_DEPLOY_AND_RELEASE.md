Read CLAUDE.md and docs/PRD.md. Phase 6 must be approved and GCP access confirmed by the PO.
Goal: running on GCP at the lowest possible cost, with a final review and release report.
Deliverables:
1.  Separate staging and production on GCP, infrastructure as code, GPU scale-to-zero, spot GPUs for batch rendering, billing budgets and alerts (Rule 5).
2.  CI/CD deploying to staging on merge; production only after PO approval.
3.  Monitoring, logging, daily database backups, storage versioning; restore tested once; rollback tested once.
4.  docs/DEPLOYMENT.md and docs/OPERATIONS_RUNBOOK.md.
5.  Final organisation-wide review: each workstream submits findings, defects and severity in docs/delivery/FINAL_REVIEW.md; fix all release blockers and re-test.
6.  docs/delivery/RELEASE_REPORT.md: every PRD acceptance criterion with evidence links, measured cost per course and projected monthly cost, known limitations.
Stop and wait for PO sign-off before production release.