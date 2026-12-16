# Verification status is calculated by deterministic rules, conservatively

A Financial Event's verification status (Officially Confirmed, Corroborated, Single Source or Disputed) is calculated by deterministic Python rules over its supporting Article Revisions. It is never decided by Gemini. Two Articles count as independent only when they have different Media Owners, do not come from the same syndicated wire report, do not rely on each other for the claim, and independently support the same material fact. When independence cannot be established, they are treated as non-independent. Unresolved material contradictions take priority over every positive status.

We chose rules over AI judgement because status drives what downstream Agents trust. It must be reproducible, explainable to users, testable, and free of quota cost. The conservative default means an Event may show a lower status than it deserves, but never a higher one.

## Consequences

- Status describes the evidence, not the truth. An official filing confirms that a disclosure was made, not the claims inside it.
- v1 detects contradictions only through material corrections, retractions, and deterministic comparison of structured facts (rates, percentages, figures) where feasible. General semantic contradiction detection and fact-checking are future work and must be documented as such.
- Status is recalculated whenever supporting evidence changes. Material changes produce a new Event version and a downstream notification.

_Amended by ADR-0009: Corroborated requires Tier 1 or Tier 2 origins, and Issuer Disclosures can establish Officially Confirmed._
