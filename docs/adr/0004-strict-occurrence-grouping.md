# Financial Events are single occurrences, grouped conservatively

A Financial Event is one distinct real-world occurrence, identified by its primary actor or subject, its action or change, its event type, its occurrence date, the entities involved and its material facts. Separate occurrences are never merged just because they share a company, institution or topic. Only Articles that directly report the occurrence are supporting evidence. Analysis, opinion, forecasts, reactions and live blogs are Related Coverage and never raise Verification Status. Causes and effects, rumours, expectations, scheduled announcements and confirmed actions are all separate Events joined by neutral links. When grouping is uncertain, Events are not merged.

We rejected topic-level grouping because it would mix rumours, actions and opinions in one Event and make the Verification Status meaningless. A wrong split is visible and fixable. A wrong merge silently corrupts verification, so we choose to err towards splitting.

## Consequences

- GNDA never infers causation. A causal link that an authorised source explicitly reports is stored as an attributed claim with its evidence. Deeper causal analysis belongs to the future Cross-Market Impact Analysis Agent.
- A rumour is never converted into a confirmed fact. It stays a separate Event, linked to the later action.
- Merge and split operations must keep historical Event IDs, versions and citations, so grouping errors can be fixed later without losing evidence.
- v1 has no multi-day saga aggregation and no all-pairs AI comparison. Grouping uses cost-efficient methods, with AI help only for ambiguous cases.
