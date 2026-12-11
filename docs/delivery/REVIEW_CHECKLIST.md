# Independent Review Checklist

Every pull request is reviewed by someone who did not write it: a separate reviewer agent or a person. The reviewer works from the diff, the relevant PRD section and this checklist, and posts the review on the PR as a comment. The author fixes the findings and asks for a re-review. A PR merges only after the re-review finds no open blocking items.

## How to record a review

Post one PR comment headed `Independent review — round N` containing:

1. **Inputs used**: the commit SHA reviewed, the PRD sections, the ADRs or contracts consulted.
2. **Findings**: each with a severity (`blocking`, `should-fix`, `nit`), the location (`path:line`) and the reason.
3. **Verdict**: `approve`, `approve with nits` or `changes required`.

Severity guide: `blocking` breaks a PRD requirement, a CLAUDE.md rule, security, a contract, or makes something false. `should-fix` is a real defect or gap that does not block this PR on its own. `nit` is style.

## Checklist

### Scope and truth
- [ ] The change does what the linked story asks, and only that. No unapproved scope changes (PRD header).
- [ ] Every "done" claim in the PR body has evidence: test output, CI link, screenshot.
- [ ] The docs describe what was actually built. Nothing aspirational is written as fact.
- [ ] No invented meetings, approvals, user research or reviews.
- [ ] No broken links or references to files, issues or folders that do not exist (empty folders are not tracked by git).
- [ ] Hard stops respected: brand/design approval (end of Phase 2), anything that creates or raises GCP cost, and production launch each have recorded PO approval before proceeding.

### CLAUDE.md rules
- [ ] **Rule 1, code first**: no model is used where ordinary code can do the job. Any model in use has an ADR and a licence entry in `docs/MODEL_EVALUATION.md`.
- [ ] **No paid AI APIs**: no calls to hosted commercial model APIs. Models are open-weight and self-hosted.
- [ ] **Decision rights**: a new library, framework, schema or internal API choice is recorded in an ADR. Scope, cost, unclear-licence models, game IP beyond descriptive names and paid items have PO approval.
- [ ] **Rule 2, connected journey**: each new screen has a way in, a next step and a way back, and matches `docs/UI_UX_GUIDELINES.md`.
- [ ] **Rule 3, icons and design**: icons are Lucide (React Icons only for gaps). No emoji, placeholder icons, filler text or the generic AI-made look.
- [ ] **Rules 4 and 5, licences and spend**: each new dependency, asset, font or model is free, allows commercial use, and is recorded in `docs/THIRD_PARTY_LICENSES.md`. Nothing paid. A font under the OFL is not sold on its own, and a modified font does not use a Reserved Font Name (ADR 0012).
- [ ] **Cost**: if the change creates or raises GCP cost, it is flagged for PO approval and not merged without it.
- [ ] **Game IP**: no extracted game assets (logos, maps, art, screenshots, audio). Game names are used descriptively only.
- [ ] **No avatars**, lip-sync or AI presenters.

### Engineering
- [ ] Correctness: logic, edge cases and error handling. Failures are surfaced, not swallowed.
- [ ] Tests exist at the right level (unit, integration, API, end-to-end) and they pass in CI.
- [ ] Contracts: any change under `contracts/` has an ADR or the `contract-change` label naming every affected workstream. Producers and consumers validate against the schemas.
- [ ] API: role checks on every endpoint, input validation, consistent error format.
- [ ] Security: no secrets in code or history. Inputs are validated. Authentication and authorisation are enforced on the server. New dependencies pass the scans.
- [ ] Reliability: generation steps persist state, retry safely and resume. Regenerating one part leaves the rest untouched.
- [ ] Agent outputs are validated against their schemas in `contracts/` before being stored (PRD §9).
- [ ] Observability: generation runs log tokens, GPU-seconds and render time.
- [ ] Readability: clear names, no dead code, no copy-paste duplication.

### Frontend (when UI changes)
- [ ] Loading, empty, error and success states are present.
- [ ] Keyboard accessible, visible focus, WCAG 2.2 AA contrast, labelled controls.
- [ ] Responsive down to tablet width (768 px).
- [ ] Uses design tokens and existing components. No one-off styles.

### Process
- [ ] Branch prefix (`feat/`, `fix/`, `docs/`, `chore/`) and Conventional Commit messages.
- [ ] Every section of the PR template is filled in.
- [ ] `CHANGELOG.md` updated for notable changes.
- [ ] Docs are updated in the same PR.
