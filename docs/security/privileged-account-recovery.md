# Privileged account initialisation and recovery (spec R-AUTH-03, R-AUTH-04; ADR-0017)

## 1. Initialising both ADMINs (once, before any privileged use)
1. Both people are invited through Supabase Auth (signup disabled) and accept the invitation.
2. On a trusted machine, the migrator (Nikunj) runs:
   `gnda bootstrap-admins --admin <nikunj_user_id> --admin <aaryan_user_id>`
3. In one transaction, the command checks:
   - exactly two **distinct** user IDs;
   - both users exist;
   - **no ADMIN exists yet**.

   It then grants ADMIN to both and writes one audit entry naming both, the operator and the host. Any failed check aborts it with no change.
4. Neither ADMIN can use a privileged operation until they have enrolled TOTP MFA and signed in at AAL2.
5. After this, the command always refuses to run. Every later role change is a USER_ROLE_CHANGE Review Decision that a **different** ADMIN approves.

## 2. Routine recovery: one privileged user lost a password or MFA device
- **Password:** the Supabase invite-only reset email. The role doesn't change. MFA still applies.
- **MFA factor lost** (REVIEWER or ADMIN):
  1. Another ADMIN proposes an `ADMIN_ACCOUNT_RECOVERY` decision with a justification of at least 30 characters, after confirming the person's identity out of band (in person or by video call).
  2. A **different** ADMIN approves it. The affected user can never propose or approve their own recovery, so the proposer, approver and affected user must all differ.

     With exactly two ADMINs, recovering one leaves only one approver. In that case the remaining ADMIN proposes, and the approval comes **after an out-of-band confirmation with a VIEWER witness (a professor or TA)**. The witness's name and the date are recorded in the justification.

  3. The collector applies the decision: it removes the factor, revokes the user's privileged sessions and writes the audit entry. The user must re-enrol MFA before privileged access returns.
  4. The recovery is recorded in `handoff/INTEGRATION-STATUS.md`.
- Recovery never grants or changes roles.

## 3. Break-glass: both ADMINs locked out
1. Use it only when no ADMIN can reach AAL2. Both developers must agree in writing (chat or email), and the agreement is kept outside Git.
2. The migrator, on a trusted machine with the `gnda_migrator` credential, runs the audited break-glass SQL script. It removes MFA factors for the named ADMINs only, revokes all sessions, and writes an audit entry marked `BREAK_GLASS`.
3. Both ADMINs re-enrol MFA immediately, then rotate the migrator credential.
4. The event is recorded in INTEGRATION-STATUS and reviewed following the incident runbook.

## 4. Never
- Never self-approve, share an MFA device or seed, or keep an MFA recovery code in the repository or in chat logs.
- Never use the Supabase service-role key from the web app for recovery.
