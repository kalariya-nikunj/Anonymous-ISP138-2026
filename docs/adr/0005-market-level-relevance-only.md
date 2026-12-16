# GNDA filters for market-level relevance only and never sees user data

GNDA decides relevance for Indian financial markets as a whole, through defined Relevance Channels. It never decides relevance for an individual user's portfolio. Personalised relevance, notifications and recommendations belong to downstream Agents, so GNDA needs no access to private portfolio or Demat information. Filtering is deterministic first (source registry, feed categories, dictionaries of companies, tickers, aliases, sectors, commodities and institutions). Gemini is used only for genuinely ambiguous Articles. When quota is unavailable, those Articles wait as Pending Classification and are never silently discarded.

We chose this boundary so that the news agent holds no sensitive user data, which keeps its security footprint small and lets it share free-tier AI services without exposing personal information. It also lets one market-level Financial Event feed many users' personal views downstream.

## Consequences

- Excluded Articles are kept for a configurable time (initially 7 days) with a Filter Reason, so filter quality can be audited and tested. They never enter grouping or AI summarisation.
- Official status does not make news important: an irrelevant Official Source notice is kept and classified but uses no AI quota and raises no high-priority alert.
- A named institution's rating change is recorded as an attributed Analyst Action. Target prices never appear in GNDA summaries, and GNDA never presents a rating as its own view.
