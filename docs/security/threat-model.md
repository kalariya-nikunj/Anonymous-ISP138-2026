# GFAC / GNDA security threat model (grilling Q18; ADR-0019)
Adopted 2026-12-16 (moved from `.scratch/gnda/`). Update it whenever a future Agent adds financial data or execution capabilities.

## Assets
Publisher content under licence; Financial Events and evidence integrity; Review Decisions and audit history; user accounts and sessions; credentials (DB roles, Review API, Gemini key, auth admin, deployment, backup keys, SSH); encrypted backups and Evidence Archive; Source Registry permissions; AI Budget; availability of the collector and dashboard.

## Actors
VIEWER, REVIEWER, ADMIN (invite-only); collector service account; downstream Agent consumers (read-only roles); external Publications; Gemini; GitHub CI; anonymous internet users; malicious insiders; attackers.

## Components and trust boundaries
Browser <-> Vercel Next.js app (server components, Review API) <-> Supabase Auth / PostgreSQL <- Python collector (Oracle VM or Windows fallback) -> external Publications, GDELT, reference sources, Gemini. GitHub repo + CI (no production credentials). Encrypted backups/archive on the collector host + an offline private key. Untrusted inputs: every byte from Publications, GDELT, reference sources and Gemini, plus all browser input.

## Threats -> controls
| Threat | Controls |
|---|---|
| Malicious feed content (script/HTML, unsafe links, XXE, entity expansion, oversized payloads) | defusedxml or equivalent; HTML -> plain text; response-size limits; safe JSON; URL validation (HTTPS default, HTTP flagged, reject javascript:/data:/file:); React escaping, no unnecessary dangerouslySetInnerHTML; restrictive CSP + secure headers; rel="noopener noreferrer" |
| SSRF / DNS rebinding / malicious redirects | Only registered approved endpoints; validate resolved IPs (block loopback, private, link-local, metadata, reserved, multicast, unsafe IPv6, internal services); re-validate on redirects; Q17 redirect rules; no fetches instructed by Article content, Gemini output or dashboard users |
| Prompt injection | Q10 controls; only authorised content to Gemini; no credentials, shell, DB admin, auth data, holdings, network or config access; all output validated before persistence; AI can never grant permissions, activate Publications or change security policy |
| Credential leakage | Server-side env/host config/secret stores only; .env.example placeholders; .gitignore for env, keys, local DBs, archives, generated sensitive files; separate least-privilege credentials (collector DB, dashboard read, Review API, auth admin, Gemini, backup, deployment); no routine service-role use; never in bundles, screenshots or logs; Gitleaks pre-commit + CI; documented rotation and revocation |
| Account takeover / session abuse | Invite-only Supabase Auth; MFA mandatory for REVIEWER/ADMIN, enforced server-side for privileged operations; secure sessions, shorter privileged sessions, revocation, login + Review API rate limits, server-side authorisation, suspension, secure recovery, CSRF protection; no self-role-modification; audited role changes |
| Database exposure / privilege escalation | No browser access to internal tables; privileged queries server-side only; separate least-privilege roles; deny-by-default + RLS on exposed tables; no anonymous access to private data; Review API inserts Review Decisions only; single writer + transactional outbox preserved |
| Collector host compromise | SSH keys only, no password SSH, no root login, restricted SSH sources, no unnecessary inbound ports, non-root service account, security updates, strict file permissions, protected env files, system logging, resource/process limits, outbound-only; equivalent controls on the Windows fallback; documented recovery/replacement |
| Backup/archive theft | Authenticated or public-key encryption before leaving the DB; collector holds only the public key; private key offline (ADMIN) + protected second copy; no plaintext private key on host; no unattended design needing the private key; periodic restore tests; documented rotation and lost-key limits |
| Supply chain | Lockfiles, pinned versions, minimal deps; pip-audit, npm audit, Gitleaks, Dependabot; Actions pinned to commit SHAs; minimum workflow permissions; no unreviewed external scripts; no secrets exposed to untrusted PRs; accepted risks documented, never auto-suppressed |
| Insider misuse | Append-only Review Decisions; justification for high-risk actions; independent approval with no self-approval where two-person approval applies; Emergency Restrictions reduce access immediately; audit of admin/permission/security actions; audit records protected from ordinary modification |
| Licensing breach via artifacts | Never commit or publish restricted content in commits, history, CI artifacts, logs, recordings, docs, screenshots, demos, academic submissions or issue attachments; synthetic fixtures; official content only after per-source permission checks |
| Spoofed or misleading news | Q3/Q9 verification, tiers, independence, Issuer Disclosure channel rules |
| Personal data | Minimum account data; no Person entities; no unnecessary personal data in logs, prompts or analytics; internal user IDs in logs; privacy notice (data collected, purpose, retention, access, deletion/contact); future Demat data needs its own privacy/security review; verify legal requirements before production |

## Residual risks (initial)
Overnight collector failure unnoticed (dashboard-only visibility); free-tier platform changes or outages; compromise of a team member's device; human error in Terms Review; Gemini provider data retention for permitted content; lost offline private key makes backups unrecoverable. Each needs a named owner, assigned at spec time.

## Security acceptance criteria
No restricted publisher content in GitHub; no production credentials in repo or CI artifacts; unauthorised users can't reach internal data; privileged operations need authorisation + MFA; feed content can't execute scripts; the collector can't reach unauthorised internal destinations; Gemini can't act or change permissions; backups encrypted without the private key on the collector; security-sensitive actions auditable; incident runbook exists; Liquid Glass design preserved; controls fit free-tier limits.

## Required security tests
Malicious HTML/script; unsafe URLs; XML entity expansion/XXE; SSRF; malicious redirects; prompt injection; unauthorised admin access; role escalation; missing MFA on privileged operations; CSRF; unauthorised DB access; restricted content exposure; secret scanning; Review Decision tampering; dependency vulnerabilities; backup restoration. Synthetic fixtures and isolated environments only; never test publishers or third-party services without authorisation.
