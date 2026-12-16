# Incident response runbook (grilling Q18)
Adopted 2026-12-16 (moved from `.scratch/gnda/`). Never write secrets or restricted content into incident notes.

## Covered incidents
Suspected credential leak · compromised account · unauthorised database access · malicious publisher content · unauthorised AI processing · incorrect Publication activation · collector host compromise · restricted content exposure · data corruption · backup restoration.

## Standard procedure
1. **Contain:** stop the harm (pause the collector schedule, disable the Connector, block the route).
2. **Suspend** affected accounts or components (Supabase Auth suspension, Connector DISABLED, revoke the consumer role).
3. **Revoke and rotate** affected credentials (DB role passwords, Review API secret, Gemini key, deployment tokens, SSH keys; rotate backup keys if exposed).
4. **Apply Emergency Restrictions** to block prohibited access or processing immediately.
5. **Preserve** permitted audit evidence (Cycle Records, Review Decisions, access logs) without copying restricted content.
6. **Restore** trusted state (rebuild the host, restore from a verified encrypted backup, rebuild Events from stored Articles where needed).
7. **Verify** recovery (health checks, permission tests, data integrity checks).
8. **Record** the incident in Audit History: timeline, impact, actions, follow-ups.

Per-incident specifics (exact commands, who to contact, where each credential is rotated) are filled in during implementation.
