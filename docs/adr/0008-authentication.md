# ADR 0008: Authentication for allow-listed Google accounts

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:platform

## Context
Only GG Life team members may sign in, with Google accounts on an allow-list (PRD §3). There are four roles: Admin, Course Designer, Domain Reviewer and Viewer. Every API call must check the role. There must be an audit log, and secrets must live in Secret Manager (PRD §12). No public sign-up. Local development must work without GCP.

## Options

| | **A. App-level Google OIDC (Authlib) + server-side sessions + allow-list table** | B. Identity-Aware Proxy (IAP) only | C. Firebase Authentication / Identity Platform | D. Third-party IdP (Auth0, Clerk) |
| --- | --- | --- | --- | --- |
| Quality / fit | Full control of the allow-list and roles in our DB. Works the same locally (with dev sign-in) and in GCP. Audit of sign-in attempts. | Google checks identity before requests reach Cloud Run (free, no load balancer needed: Cloud Run IAP docs, 2026-12-10). But the **app still needs roles** and an allow-list UI, and local dev cannot use IAP. | Hosted auth with SDKs. Adds a vendor SDK and a separate user store. | Feature-rich |
| Licence | Authlib BSD-3-Clause | Managed (no charge for these features) | Managed. Free tier, then paid per MAU tier. | Commercial |
| Cost | $0 | $0 | $0 at our scale, but paid tiers exist | Paid plans. Fails Rule 5. |
| Maintainability | About 300 lines we own, well-trodden OIDC code flow | Config only | SDK upgrades | Vendor lock-in |

## Decision
**Option A**, with **IAP as optional defence in depth** on staging and production, decided in Phase 7.

- **Google OIDC authorisation-code flow with PKCE** via Authlib. The `id_token` is verified: issuer, audience, expiry, and `email_verified` must be true.
- **Allow-list:** an Admin invites a user by email. At first successful sign-in the account is **bound to Google's stable subject ID (`sub`)**, and later sign-ins match on `sub`, not email, because Google account emails can change or be reassigned. An email change is shown to Admins in the audit log. The `users` table holds roles (`admin`, `designer`, `reviewer`, `viewer`) and an active flag. A non-listed or inactive account is refused with a clear screen, and the attempt is audit-logged. The first Admin is seeded by a CLI command. An optional `ONEBE_ALLOWED_EMAIL_DOMAINS` can only *narrow* who may be listed, never grant access by itself.
- **Sessions:** server-side session rows. The browser holds an opaque random session ID in an `HttpOnly; Secure; SameSite=Lax` cookie. Idle timeout 12 h, absolute 7 days, rotated at sign-in, revocable by deleting the row. Unsafe methods require a CSRF token (double-submit) as well as SameSite.
- **Role checks:** every route declares allowed roles through one FastAPI dependency. A test enumerates the app's routes and fails if any `/api` route lacks a guard, mirroring `x-onebe-roles` in the OpenAPI draft.
- **Dev sign-in:** a form that signs in as a seeded local user. It is compiled in but **the app refuses to start** if `ONEBE_AUTH_MODE=dev` while `ONEBE_ENV` is not `local` or `test`. The defaults are secure: a process started with no settings is `production` with `google` sign-in, so dev sign-in needs both variables set on purpose. Both rules are covered by tests.
- **Route guards:** every route is either a system probe (`/health`, `/ready`), a framework docs route (local and test only), an `/api` route with a role guard, or an `/api` route explicitly marked public. A test walks every route of every type (including plain and WebSocket routes) and fails otherwise, and checks that each guard's roles equal the contract's `x-onebe-roles`.
- **Secrets:** OAuth client secret and session key come from env locally and from Secret Manager in GCP.
- **Phase 3 follow-ups:** move sessions to PostgreSQL, and use the `__Host-` cookie prefix once every environment is HTTPS.

## Consequences
- The OAuth client (Google Cloud console) needs a GCP project. This depends on B-003. Until then, dev sign-in is used.
- With IAP enabled later, the app keeps its own role checks. IAP only narrows who can reach it.
