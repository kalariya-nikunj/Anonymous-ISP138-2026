# Gemini is an optional, budgeted, untrusted helper; GNDA works without it

Deterministic Python rules do everything they can before Gemini is called. Gemini is used only for ambiguous relevance and borderline grouping (batched, LIGHT_MODEL) and for one structured request per new or materially changed Financial Event (SUMMARY_MODEL), which returns summary, entities, category, Occurrence Date and Article Revision citations. Validated outputs are cached by Event version, evidence hash, model version and prompt version, so unchanged Events are never re-analysed. Every response is untrusted until it passes schema, citation, financial-figure (value and context), evidence-grounding, entity-consistency and recommendation-detection checks. A failed response gets one retry within budget; otherwise the Event stays Summary Pending.

We chose this because the free quota is unpublished and can shrink without notice, free-tier inputs may be retained and used for training, and invented financial facts would be the most damaging failure GNDA could have. Collection, filtering, grouping and verification are all deterministic, so a Gemini outage degrades summaries only.

## Consequences

- Configurable AI Budget limits (daily requests, input and output tokens, requests per minute, maximum output size) are set below the observed free quota. Temporary rate limits get bounded backoff; daily exhaustion suspends AI until the reset, whose real timing is measured, not hardcoded. Paid fallback is never enabled.
- Content reaches Gemini only if its Publication permits third-party AI processing, including possible retention and model improvement. Headline-and-Link Publications default to no, so media-only Events have thinner summaries in v1.
- Gemini has no tools, credentials, database write access, user data or portfolio data. It proposes structured output; deterministic code validates and authorises every write. It can never change Verification Status, Access Levels, Credibility Tiers, source permissions or AI budgets.
- Model names are configuration (LIGHT_MODEL, SUMMARY_MODEL), never business logic. If an approved free model disappears, another configured free model is used or the feature is disabled.
