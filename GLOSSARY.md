# Global Finance Agent Coach (GFAC)

A multi-agent financial intelligence platform for Indian retail investors who cannot watch global markets and news around the clock. This glossary currently covers Agent 01, the Global News Data Agent.

## Platform

**GFAC**:
The Global Finance Agent Coach platform as a whole: specialised agents and backend engines that turn global market information into context for Indian retail investors.
_Avoid_: the app, the bot

**Agent**:
One of GFAC's specialised logical units, each owning a single area of responsibility (for example news collection), numbered Agent 01 to Agent 20.
_Avoid_: bot, module, service

**Global News Data Agent (GNDA)**:
Agent 01. It collects, cleans, groups and structures financial news for downstream Agents, and never produces investment recommendations.
_Avoid_: news bot, scraper, news agent

## Sources

**Source Group**:
One of the 60 planned entries in the source plan (35 international media, 5 Indian financial media, 20 official institutions). Each contains one or more Publications.
_Avoid_: outlet, site

**Publication**:
A single named news title or official channel with its own source ID that publishes Articles, for example Moneycontrol or the RBI press releases.
_Avoid_: source (alone), outlet, site, feed

**Media Owner**:
The organisation that owns a Publication, for example Network18 for Moneycontrol and CNBC-TV18. Publications with the same Media Owner never count as independent of each other.
_Avoid_: parent company, publisher

**Official Source**:
A Publication run by a central bank, regulator, exchange, government body or intergovernmental organisation (for example RBI, SEBI, NSE, SEC or OPEC). GNDA gives it priority over media.
_Avoid_: government source, primary source

## News

**Article**:
One item published by one Publication, identified by its canonical web address no matter how GNDA reached it. Full content is stored only where the source permits.
_Avoid_: story, news item, post

**Article Revision**:
A fixed snapshot of an Article's headline, summary and permitted content as GNDA observed it. When the publisher edits or corrects the Article, a new revision is added and earlier ones are kept.
_Avoid_: version (reserved for Financial Events), edit, update

**Syndicated Article**:
An Article that republishes another organisation's original reporting, such as a PTI or Reuters wire copy, under a different publisher's address.
_Avoid_: duplicate, copy, mirror

**Financial Event**:
One distinct real-world financial occurrence (one actor or subject, one action or change, one occurrence date) reported by one or more Articles. GNDA derives it from those Articles and revises it as new reporting arrives.
_Avoid_: event (alone), story, cluster, topic

**Supporting Evidence**:
An Article Revision that directly reports a Financial Event's occurrence. Only Supporting Evidence counts towards Verification Status.
_Avoid_: source, proof

**Related Coverage**:
An Article linked to a Financial Event that analyses, forecasts, reacts to or comments on it, or a live blog. It never raises Verification Status.
_Avoid_: context, background, commentary

**Event Link**:
A neutral connection between two Financial Events, such as a rumour and the later action, or a reported cause and effect. It never asserts causation by itself.
_Avoid_: causal link, dependency, thread

**Occurrence Date**:
When the Financial Event actually happened, as distinct from when Articles were published. It always records whether it is explicit, inferred, a publication-date fallback or unknown.
_Avoid_: event date, publish date

## Verification

**Independent Origin**:
A piece of original reporting that supports a material fact independently of every other origin: a different Media Owner, not a wire copy, and not relying on another Article's reporting.
_Avoid_: independent source, separate report

**Verification Status**:
How strongly the evidence supports a Financial Event. It is one of Officially Confirmed, Corroborated, Single Source or Disputed. It describes the evidence, not the truth.
_Avoid_: credibility, confidence, accuracy

**Officially Confirmed**:
The issuing authority, or the issuer through an Issuer Disclosure, has directly confirmed the material fact or its own action. A filing confirms that a disclosure was made, not the claims inside it.

**Corroborated**:
At least two Independent Origins from Tier 1 or Tier 2 Publications support the same material fact, with no official confirmation.

**Single Source**:
Only one Independent Origin supports the Financial Event, however many Syndicated Articles repeat it.

**Disputed**:
Material supporting evidence has been contradicted, retracted or corrected in a way that invalidates the Event's current claims. It overrides every other status.

**Credibility Tier**:
A human-assigned, justified rating of a Publication's general reliability: Tier 1 Official, Tier 2 Established, Tier 3 General or Tier 4 Low Assurance. It describes the Publication, not any single Event, and is never a probability of truth.
_Avoid_: credibility score, trust score, rating

**Issuer Disclosure**:
A company's own statement about its own action, made through a regulated filing channel (an exchange, a regulator or SEC EDGAR) or its verified official website. PR-wire releases alone do not qualify.
_Avoid_: press release, company announcement (alone)

**Reliability Signal**:
A measured fact about a Publication's track record, such as corrections observed, syndication frequency or Connector availability. It informs human tier reviews but never changes a tier automatically.
_Avoid_: credibility metric, score

**Material Correction**:
A change in an Article Revision that alters a financial fact the Event relies on, such as a rate, figure, date or actor. Spelling and formatting fixes are not material.
_Avoid_: correction (alone), update

## Relevance

**Relevance Channel**:
One of the defined routes through which news can plausibly affect Indian financial markets, such as Indian listed companies, global central banks or commodities India depends on. Relevance is always market-level, never tied to a user.
_Avoid_: topic, interest, personalisation

**Filtered Article**:
An Article judged not relevant. It is kept briefly with its Filter Reason for auditing but never grouped into Financial Events or summarised.
_Avoid_: rejected article, spam, junk

**Filter Reason**:
The single recorded cause for filtering an Article, such as non-financial content, personal finance tips, a generic stock recommendation or promotional content.
_Avoid_: rejection reason, tag

**Pending Classification**:
The state of an Article whose relevance the deterministic rules could not decide and that is waiting for AI classification. It is never silently discarded.
_Avoid_: unknown, skipped, queued

**Analyst Action**:
A Financial Event type for a rating upgrade or downgrade issued by a named financial institution. It is always attributed to that institution and never presented as GNDA's own view.
_Avoid_: stock tip, recommendation, call

## Access

**Access Level**:
What GNDA may do with a Publication's content under its reviewed terms. It is one of Open, Headline-and-Link, Discovery-Only or Unavailable, and stays provisional until a human reviews the terms.
_Avoid_: licence, permission tier, source type

**Open**:
Collection, storage, AI processing, summarisation and display are allowed within the reviewed terms, with attribution.

**Headline-and-Link**:
Only explicitly permitted metadata (headline, link, timestamps and, where authorised, feed snippet) is collected, and only the headline and original link are displayed.

**Discovery-Only**:
GNDA knows of the Publication's Articles only through a permitted third-party service such as GDELT, keeps metadata and links only, and never fetches the publisher directly.

**Unavailable**:
No permitted free collection method exists. The Publication stays in the registry, disabled, with the reason recorded.

**Terms Review**:
A human's check of a Publication's terms that approves its collection methods, storage, AI processing and display. Without one, the Publication is never active.
_Avoid_: compliance check, audit

**Connector**:
The component that collects Articles for one Publication through one approved collection method (an RSS feed, an API or GDELT discovery). It can be enabled or disabled without changing the rest of GNDA.
_Avoid_: scraper, crawler, plugin, fetcher

**Operational Publication**:
An enabled Publication whose Connector has recently collected successfully, according to source-health records. Enabled is not the same as operational.
_Avoid_: active (alone), live

## Operations

**Collection Cycle**:
One complete run of GNDA, from polling enabled Connectors to storing updated Articles and Financial Events, after which the process exits.
_Avoid_: job, run, crawl, sync

**Cycle Record**:
The stored account of one Collection Cycle: its timing, host, Connector outcomes, counts, AI usage, errors and final status. Uptime and freshness claims are based only on these records.
_Avoid_: log, run history

**Stale**:
The state of GNDA's data when no Collection Cycle has succeeded within the expected interval. Stale data is kept and shown, but clearly marked.
_Avoid_: old, outdated, expired

**Evidence Archive**:
The encrypted offline store of permitted Article content that has passed its online retention period, tracked by a checksummed manifest so archived evidence stays citable and retrievable.
_Avoid_: backup, cold storage, dump

**Retention Policy**:
The configurable rules for how long each kind of GNDA data stays online, when it moves to the Evidence Archive and when it is deleted. Publisher restrictions always take priority.
_Avoid_: cleanup rules, TTL

## AI

**AI Budget**:
The configured ceiling on Gemini use per day and per minute (requests, input and output tokens, output size), set below the free quota. Exceeding it never triggers paid usage.
_Avoid_: quota (that is Google's limit), allowance

**Summary Pending**:
The state of a Financial Event that is verified and shown, but whose AI summary hasn't been produced or failed validation. It shows permitted headlines and links instead.
_Avoid_: unsummarised, draft, placeholder

**Validated Summary**:
An AI-produced Event summary that has passed every schema, citation, figure, grounding, entity and recommendation check. Only Validated Summaries are ever displayed.
_Avoid_: AI summary (alone), generated text

## Classification

**Event Taxonomy**:
The versioned two-level list of Categories and Event Types that every Financial Event is classified against.
_Avoid_: tags, topics, labels

**Event Type**:
The specific kind of occurrence a Financial Event is (for example Rate Decision or Buyback). Every Event has exactly one primary Event Type.
_Avoid_: subcategory, tag

**Category**:
The broad grouping an Event Type belongs to (for example Monetary Policy). It is always derived from the Event Type, never assigned separately.
_Avoid_: sector, section, topic

**Attributed Claim**:
A statement GNDA records as something a named source said, such as a reported cause, a projection or a forward-looking statement, rather than as an established fact.
_Avoid_: fact, finding, reason

**Priority**:
A deterministic, explainable ranking (High, Normal or Low) of how urgently a Financial Event deserves attention. It never predicts market impact, returns or the right trade.
_Avoid_: impact, importance score, severity, signal

**Priority Policy**:
The versioned, configurable rules that calculate Priority from Event Type, Credibility Tier, Verification Status, entity importance, Relevance Channel, freshness and material changes.
_Avoid_: scoring model, algorithm

## Entities

**Entity**:
A real-world thing a Financial Event can involve: a Company, Business Group, Institution, Country, Sector, Commodity, Currency or Index. It has a stable internal identity that outlives renames and symbol changes.
_Avoid_: tag, keyword, ticker (an Entity is not its ticker)

**Company**:
A legal entity that issues securities or operates a business, listed or unlisted, Indian or foreign. A Company is an issuer, not a tradable instrument.
_Avoid_: stock, ticker, scrip

**Security**:
A tradable instrument issued by a Company (for example ordinary shares on NSE, or an ADR in New York), identified by ISIN or an exchange-qualified symbol.
_Avoid_: stock (when the issuer is meant), share (alone)

**Business Group**:
A conglomerate grouping of separately incorporated Companies (for example the Tata or Adani groups). A group mention never counts as a mention of each member.
_Avoid_: parent company, holding company

**Institution**:
A central bank, regulator, exchange, government body or intergovernmental organisation acting as an Entity in a Financial Event.
_Avoid_: authority (alone), agency

**Entity Role**:
How an Entity takes part in a Financial Event: Primary Subject (what it is about), Participant (actively involved) or Mentioned (referenced, not central).
_Avoid_: relevance, weight

**Unresolved Mention**:
A name in an Article that could not be linked to exactly one Entity with enough evidence. It keeps the original text and any candidates, waits for human review and never drives portfolio matching.
_Avoid_: unknown entity, guess, fuzzy match

**Entity Master Registry**:
The shared, versioned record of all Entities, their identifiers, Securities, relationships and validity periods, built only from permitted reference sources.
_Avoid_: company list, master data (alone), lookup table

## Grouping

**Grouping Decision**:
The recorded outcome of deciding whether an Article Revision joins an existing Financial Event, with its features, scores, thresholds, policy version and reason. It makes every merge explainable and reversible.
_Avoid_: match, clustering result

**Grouping Policy**:
The versioned configuration of feature weights, thresholds, decision bands and Open Event Windows that grouping follows.
_Avoid_: clustering model, algorithm settings

**Open Event Window**:
The Event Type-specific period during which a Financial Event accepts new Supporting Evidence automatically. After it closes, only reliable late evidence can reopen the Event.
_Avoid_: grouping timeout, TTL

**Borderline**:
The grouping band between attaching and creating a new Event, where rules alone cannot decide. It is resolved by permitted AI help that passes checks, or else by creating a separate Event.
_Avoid_: uncertain match, maybe

## Downstream contract

**Event Document**:
The immutable, schema-validated JSON representation of one Financial Event version that downstream Agents consume. It is GNDA's only public output.
_Avoid_: payload, message, record

**Notification Outbox**:
The append-only, ordered list of notifications telling downstream Agents that an Event Document was created or materially changed. It is written in the same transaction as the Event Document.
_Avoid_: queue, event bus, feed

**Consumer Cursor**:
A downstream Agent's durable record of the last notification it processed successfully, from which it resumes.
_Avoid_: offset, bookmark, pointer

**Permission Envelope**:
The usage permissions attached to each restricted content field (AI processing, display, storage, retention, attribution) that every consumer must enforce. It carries GNDA's licensing obligations along with the data.
_Avoid_: licence tag, metadata (alone), ACL

**Tombstone**:
The kept record of a superseded or withdrawn Financial Event, pointing to its successors or recording why content was removed, so historical references never break.
_Avoid_: deleted event, soft delete

**Key Entity**:
A human-designated Entity of particular financial importance to Indian markets, recorded with a reason, sources, reviewer and date. It can raise Priority but is never a recommendation or market-cap ranking.
_Avoid_: blue chip, index constituent, top stock

**GFAC Sector Taxonomy**:
GFAC's own versioned list of about 20–25 sectors (with optional subsectors) used to classify Companies. It is defined independently of proprietary systems such as GICS.
_Avoid_: GICS, industry code, NSE sector

**Entity Verification Status**:
How well an Entity's identity is supported by authoritative evidence: Verified, Partially Verified, Pending Review or Conflicting Data.
_Avoid_: confidence, quality score

**Reference Data Snapshot**:
A reviewable, versioned extract from approved reference sources, with a diff against the current registry, which a human must approve before material changes apply.
_Avoid_: sync, import, refresh (alone)

## Product surfaces

**Agent Control Centre**:
The separate administration area of GFAC, in the same Liquid Glass design as the main dashboard, where authorised people monitor Agents, review data and configure policies. It is distinct from the investor-facing dashboard.
_Avoid_: admin panel, back office, CMS

**Review Decision**:
An append-only record of an authorised person's judgement (for example resolving a mention, correcting a grouping or approving a Publication), applied to GNDA's data only by the collector after re-checking it.
_Avoid_: edit, override, admin change

**Emergency Restriction**:
An immediate, authorised block on accessing or processing specific content, used when continuing would breach permissions. The domain records are reconciled afterwards through the normal pipeline.
_Avoid_: takedown, kill switch, hotfix

**Data State**:
The label every displayed dataset carries about where it comes from and how current it is: Demo, Planned, Unavailable, Live or Stale. Live is used only for fresh data from an operational source.
_Avoid_: status (alone), mode

## Source health

**Connector Health State**:
A Connector's current condition: Healthy, Degraded, Silent Feed, Failing, Blocked or Disabled. Only Healthy or Degraded Connectors with valid permissions and fresh content count as operational.
_Avoid_: up/down, online, status (alone)

**Expected Cadence**:
How often a Publication normally publishes, allowing for its type, history, official schedules, weekends and holidays. Freshness is judged against it.
_Avoid_: polling interval, refresh rate

**Silent Feed**:
A Connector that keeps responding successfully but has delivered no genuinely new item for far longer than its Expected Cadence allows, such as a frozen feed.
_Avoid_: dead feed, empty feed, healthy

**Blocked**:
The health state of a Connector whose publisher is refusing or restricting access. Collection stops and only a human-approved Terms Review can reactivate it. GNDA never works around it.
_Avoid_: banned, throttled

**Collection Gap**:
A recorded period or set of items GNDA may have missed (for example RSS items that left a feed during an outage). It is shown openly and never presented as recovered without evidence.
_Avoid_: downtime, missing data (alone)

## Licensing hygiene

**Restricted Content**:
Any publisher content that a Publication's reviewed permissions don't allow to be stored, processed, displayed or redistributed in a given context. It must never appear in the repository, CI artifacts, logs, screenshots, demos or submissions.
_Avoid_: copyrighted text (alone), paid content

**Synthetic Fixture**:
Invented, clearly labelled test or demo data that imitates a source's technical structure or failure behaviour without containing any real publisher content.
_Avoid_: mock data (alone), sample feed, recorded fixture

## Quality

**Evaluation Dataset**:
A human-labelled set of real or synthetic examples used to measure GNDA's grouping, relevance, entity resolution, extraction or summary quality. Real-data sets never leave authorised private storage.
_Avoid_: gold standard (alone), test data, training data

**Not Yet Measured**:
The honest status of a quality target that has no real-data measurement yet. It is never replaced by synthetic results or presented as achieved.
_Avoid_: TBD, assumed, passing

**Screenshot-Safe Mode**:
A server-filtered view of GFAC that shows only content permitted for redistribution (permitted sources, labelled Synthetic Fixtures, authorised aggregates), for course submissions, documentation and portfolios.
_Avoid_: demo mode, presentation mode, blur mode

## Figures, periods and time

**Financial Figure**:
A normalised numeric fact (value, currency or unit, scale, precision, measurement context, Entity, period) extracted from evidence, alongside its original wording.
_Avoid_: number, amount (alone), metric value

**Precision Qualifier**:
How exactly a Financial Figure was stated: Exact, Approximate, Lower Bound, Upper Bound or Range.
_Avoid_: accuracy, confidence

**Comparison Outcome**:
The result of comparing two Financial Figures: Equivalent, Compatible, Conflicting, Not Comparable or Insufficient Context. Only Conflicting can indicate a contradiction.
_Avoid_: match, mismatch

**Fiscal Calendar**:
An issuer's verified definition of its financial year and reporting periods, used to turn labels like "Q3 FY27" into dates. Without one, period labels stay unresolved.
_Avoid_: financial year (alone), accounting period

**Market Session Context**:
The factual position of a Financial Event's occurrence time relative to Indian trading hours (for example Post Close or Closed Holiday), with the next scheduled regular opening. It never implies price direction.
_Avoid_: market impact, trading signal, timing cue

**Indian Trading Calendar**:
GFAC's manually curated, versioned record of Indian exchange trading days, holidays and session times, each entry backed by an official reference.
_Avoid_: holiday list (alone), market schedule
