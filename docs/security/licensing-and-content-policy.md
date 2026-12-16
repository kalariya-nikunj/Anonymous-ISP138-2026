# Licensing and content policy (for both developers and both Claude accounts)

This consolidates ADR-0006, 0010, 0018, 0019 and 0020. When in doubt, **don't collect, store, commit, display or send it to AI. Ask instead.**

## What may enter the repository
- Code, docs, ADRs, JSON Schemas, tests.
- **Synthetic Fixtures**: fictional names, `example.org` URLs, a `SYNTHETIC` label in the text, and `meta.synthetic=true`.
- Official content, but only after the Publication's Terms Review confirms that redistribution is allowed.
- The reference UI file (user-supplied design reference; never edit it).

## What never enters Git, CI artifacts, logs, issues, screenshots or submissions
- Secrets of any kind: API keys, database passwords, the Supabase service-role key, tokens, SSH or backup keys, Claude credentials, `.env` files.
- Real publisher headlines, snippets or articles, recorded feed responses, and screenshots of restricted content.
- Real portfolio or Demat data, production database exports, sensitive logs.
- Real-data evaluation datasets. These are kept privately, outside Git.

## Collection
- Only registered Publications, with an APPROVED Terms Review and, for activation, a second approval.
- Never bypass paywalls, CAPTCHAs, logins, rate limits, robots rules or automation bans, and never rotate identities. A permissive robots.txt is not a licence.
- Headline-and-Link: store the headline and link only where permitted. AI processing is off by default.
- GDELT: discovery metadata and links only.

## AI (Gemini free tier)
- Send content only if **every** source permits third-party AI processing, including the provider's retention and model training.
- The key holder is 18 or older and has accepted the terms personally. No paid fallback.

## Display
- Dashboard access is invite-only. Auth does not override licensing.
- Every financial item carries attribution.
- Screenshots and academic evidence come only from Screenshot-Safe Mode: Open content, Synthetic Fixtures or authorised aggregates.

## Before every push
`gitleaks detect --source . --no-banner`. Then review `git diff --cached` for restricted content. CI runs Gitleaks too.
