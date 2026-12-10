# Session 1 ideas

Team Anonymous will select one of these three finance projects at the end of the Session 2 afternoon.

## 1. ReconOps AI

**Payment investigation and resolution**

- **Target user** — A payment operations analyst at a bank, payment gateway or fintech company.
- **Pain today** — A customer sees two debits, or a merchant reports a missing settlement. An analyst must trace the same payment across systems whose references, timestamps and statuses can differ.
- **What the agent does** — Starting from a ticket, locate the order and payment attempts. Follow each reference through gateway events, refunds, settlement batches and bank entries. Test possible explanations, cite the supporting rows, identify missing evidence and recommend a resolution.
- **What a human decides** — The analyst reviews the evidence and approves or rejects a proposed refund, correction, escalation or case closure.
- **Prototype data** — Fictional tickets, transaction logs, settlement reports and bank statements with known outcomes. Include failed payments, duplicate transactions, delayed refunds and missing settlements.
- **First test** — Give the agent two equal debits for one order. In one case both settled. In another, one attempt was reversed. Check whether it distinguishes them, cites the correct entries and asks for more evidence when the bank record is missing. Compare investigation time and incorrect recommendations with a manual review.
- **Comparable product in India** — Cashfree’s settlement reports connect transactions with settlement references, fees, refunds and disputes. Its guide leaves open whether it can investigate a ticket across independent providers and recommend a remedy with row-level evidence. [Cashfree settlement and reconciliation guide](https://www.cashfree.com/settlement-and-reconciliation-guide/)

## 2. Global Finance Agent Coach

**Global market intelligence for Indian investors**

- **Target user** — An Indian investor or market analyst watching domestic equities, ETFs, gold and crude oil.
- **Pain today** — An overseas announcement arrives outside Indian market hours. The reader must find the original release, work out what was already expected and judge which domestic exposures might be affected.
- **What the agent does** — Monitor global indices, policy announcements, geopolitical news and commodities. For a relevant event, compare the announcement with expectations, trace plausible effects on an Indian watchlist and explain the risks behind each scenario. Record the source and time for every observation.
- **What a human decides** — The investor judges the scenarios and approves any simulated trade. Actual investment decisions remain with the investor.
- **Prototype data** — Dated public releases, historical price snapshots and a fictional portfolio. Replay events using only information available at the time and record subsequent outcomes separately.
- **First test** — Replay one Federal Reserve announcement. Produce a short India-market brief with two plausible outcomes, the evidence for each and what would change the assessment. Check timestamps for hindsight and see whether a reader can trace each claim.
- **Broader concept** — A supervisor coordinates agents for global news, markets, prediction, investments, IPOs, risk and tax. The proposed platform also covers live monitoring, personalized coaching, IPO subscription and allotment scenarios, capital-gains estimates, simulated trading and UPI access to eligible funds. The course prototype simulates trades and payments. Any live UPI capability would depend on permissions, partnerships and settlement arrangements. Allotment estimates and projected returns carry uncertainty.
- **Comparable product in India** — Zerodha’s economic calendar tracks releases in India and other major economies and shows prior and current values where comparable. Its description leaves open whether it generates competing India-specific scenarios for a user’s watchlist. [Zerodha Economic Calendar](https://zerodha.com/z-connect/business-updates/introducing-zerodha-economic-calendar)

## 3. InvestIQ AI

**Personalized investment opportunity discovery**

- **Target user** — An investor researching options against a specific financial goal, time horizon and need for access to cash.
- **Pain today** — Factsheets, company reports, prices and news sit in separate places. A highly ranked option can still be unsuitable if the investor will need the money before it can be withdrawn.
- **What the agent does** — Collect the available capital, goals, investment duration, risk tolerance, return expectations, liquidity needs and sector or asset preferences. Research candidates, check eligibility and liquidity constraints, and rank the remaining options using disclosed criteria. Cite fundamentals, risk measures and calculations. Monitor the shortlist and explain what changed when an option’s suitability changes.
- **What a human decides** — The investor confirms the profile, reviews trade-offs and decides whether to invest, wait or revise the goal.
- **Prototype data** — Fictional investor profiles, dated public factsheets and reports, historical prices, costs and liquidity terms. Separate historical observations from estimates.
- **First test** — Give two fictional investors the same capital and risk tolerance. One needs cash in six months and the other in five years. Check whether the agent excludes an option whose lock-in exceeds the first investor’s deadline and cites the relevant term. Then shorten the second investor’s horizon and check the alert.
- **Comparable product in India** — Scripbox evaluates existing mutual fund holdings on factors including concentration, credit quality and downside performance. Its description leaves open whether it searches new opportunities and explains exclusions against an individual investor’s cash deadline. [Scripbox Portfolio Health criteria](https://help.scripbox.com/support/solutions/articles/3000129126-what-are-the-parameters-based-on-which-you-evaluated-my-mutual-fund-holdings-)
