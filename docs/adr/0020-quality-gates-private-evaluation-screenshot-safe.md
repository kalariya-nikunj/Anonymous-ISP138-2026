# Seven merge gates, private real-data evaluation, and a server-side screenshot-safe mode

Every change must pass seven applicable gates before merging:
1. Code quality: Ruff, ESLint/Prettier, Python and TypeScript type checks.
2. All applicable automated tests.
3. Security and licensing: Gitleaks clean, no unreviewed high or critical vulnerabilities, no restricted content or secrets.
4. At least 90% line coverage for designated critical domain-rule modules, with branch coverage reported.
5. Visual regression within the approved tolerance against the Liquid Glass reference.
6. JSON Schema compatibility, or a documented major-version migration.
7. Updated documentation.

Where the repository plan can't enforce branch protection, the same gates are enforced by a documented merge checklist. Real-data evaluation datasets (grouping, relevance, entity resolution, fact extraction, numerical consistency, summaries) stay outside Git and run only in an authorised private environment. CI uses synthetic and redistribution-permitted data. Results that can't yet be measured are reported as NOT_YET_MEASURED, never replaced by synthetic scores. Academic and portfolio evidence comes from a screenshot-safe mode that redacts and filters by permission on the server, never by CSS alone, and can't modify records.

We chose this because the user's acceptance criteria span correctness, licensing, visual fidelity and honesty about quality, and each needs a gate that can't be skipped to save CI minutes. Evaluation data built from real news would republish restricted headlines if committed. Screenshots for the course are also a redistribution context under ADR-0019.

## Consequences

- No routine CI test touches production databases, real publishers or live Gemini. Heavier tests that don't fit the free CI allowance run in an isolated local environment, with retained, documented results.
- Visual baselines are captured from the reference at 1440, 1024 and 390 px with fixed browser, fonts, device pixel ratio and animations. New GNDA interfaces (Event Detail modal, Agent Control Centre) get their own separately approved baselines.
- Quality reports are versioned and generated from real runs. The dashboard never shows hardcoded test counts or invented metrics.
- Accessibility or security fixes that materially change the reference appearance are documented and reviewed.
