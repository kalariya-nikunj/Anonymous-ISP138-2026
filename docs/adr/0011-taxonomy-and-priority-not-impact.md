# Versioned two-level taxonomy; GNDA ranks Priority, never Impact

Every Financial Event has exactly one primary Event Type from a version-controlled taxonomy; its Category is derived from the Event Type, never chosen separately. Identifiers are stable machine IDs with separate display names. Adding Event Types is backward-compatible; renaming, removing or redefining one is a breaking change that needs an explicit migration. Relevant Events that can't be classified reliably go to Other Financial, whose frequency is monitored for taxonomy gaps. GNDA calculates a deterministic Priority (High, Normal or Low) from Event Type weight, Credibility Tier, Verification Status, entity importance, Relevance Channel, freshness and material changes. It stores the contributing reasons and a separately versioned Priority Policy. GNDA never estimates market Impact.

We separated Priority from Impact because predicting price effects is analysis close to investment advice, which Agent 01 must not give. Priority only says how urgently something deserves a look, and it is reproducible from its inputs.

## Consequences

- A Disputed Event or Material Correction can be High Priority for review without implying it is trustworthy.
- Market movements are recorded only as reported by permitted sources, against configurable instrument-specific thresholds (initially 2% for major equity indices). Causes stay attributed claims. Continuous price monitoring belongs to the future Global Market Data Agent.
- Unofficial IPO grey-market premiums never enter verified Event facts; they belong to the future IPO Intelligence Agent.
- Downstream Agents must tolerate unknown Event Types.
