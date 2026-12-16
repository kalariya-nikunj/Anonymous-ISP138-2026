# Private repository, synthetic fixtures for restricted content, and a least-privilege security baseline

The GFAC development repository stays private during v1. Nothing restricted is ever committed or published, whatever the repository's visibility: no secrets, keys or tokens; no real Demat or portfolio data; no restricted publisher content or unauthorised recorded feed responses; no production exports or sensitive logs. That applies to commits and history, CI artifacts, debug logs, test recordings, documentation, screenshots, demos, academic submissions and issue attachments. Tests for restricted Publications use clearly labelled synthetic fixtures. Real official content is used only where its storage, processing and redistribution permissions have been verified individually. A sanitised public portfolio repository may be prepared after a full security and licensing audit; the private repository is never simply made public.

We chose this because CI fixtures recorded from real media feeds would republish licensed headlines and snippets. Private visibility reduces exposure, but it doesn't license the content, so synthetic fixtures are required either way.

## Consequences

- Security baseline (detail in the threat model):
  - Hardened XML parsing, HTML-to-text sanitisation, URL scheme allow-list (HTTPS; HTTP flagged; javascript:/data:/file: rejected), CSP and secure headers.
  - SSRF protection: only registered endpoints, resolved-IP validation, DNS-rebinding and redirect re-checks.
  - Secrets only in server-side stores, separate least-privilege credentials per component, and no ordinary use of the Supabase service-role key.
  - Gitleaks before commits and in CI, and no production credentials in CI.
  - MFA enforced on the server for REVIEWER and ADMIN.
  - Deny-by-default RLS where tables are exposed.
  - A hardened, non-root collector host with outbound-only networking.
- Backups and the Evidence Archive are encrypted with public-key encryption. The collector holds only the public key; the private key stays offline with the ADMIN, with a protected second copy held by another authorised team member.
- Supply chain: lockfiles, pinned versions, pip-audit, npm audit, Dependabot, GitHub Actions pinned to commit SHAs, and minimum workflow permissions.
- The threat model and incident runbook must be updated whenever a future Agent adds financial data or execution capabilities.
