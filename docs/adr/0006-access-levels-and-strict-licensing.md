# Publications are gated by human-reviewed Access Levels; explicit automation bans are honoured

Every Publication has an Access Level (Open, Headline-and-Link, Discovery-Only or Unavailable) and stays disabled until a human has reviewed its terms and approved a collection method. Unverified permissions default to disabled. When a Publication's terms explicitly prohibit automated collection, GNDA does not collect from it directly, even if it publishes a public RSS feed. Instead we ask for written permission for non-commercial academic use (starting with NSE, optionally Bloomberg). The v1 dashboard is deployed on Vercel behind authentication for the team, course staff and authorised evaluators; any public view shows only content whose permissions explicitly allow public display.

We rejected treating an advertised RSS feed as consent, because it contradicts what the publisher's terms actually say and our brief forbids bypassing access restrictions. This costs coverage: NSE corporate announcements, probably the most valuable Indian source, stay disabled until permission arrives.

## Consequences

- Third-party discovery (GDELT and similar) gives metadata and links only. It is never treated as permission to reproduce or process the publisher's content.
- Gemini receives only content the Publication permits for AI processing. Summaries use original wording, attribute facts to their sources, never reconstruct restricted articles, and claim no more than headline-only evidence establishes.
- Authentication does not override licensing: private display is still limited to what each Publication permits.
- Realistic v1 coverage is far below the 60 planned Source Groups, and the product must show this honestly.
- Coverage figures shown on the dashboard (planned, registered, reviewed, enabled, operational, discovery-only, restricted, failed) are calculated from connector and source-health records, never hardcoded.
- Sources plug in through a common Connector interface, so a source can be disabled when it stops being free, or added once permission arrives, without changing the core architecture.
