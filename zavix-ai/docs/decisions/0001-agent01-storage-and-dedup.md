# 0001 · Agent 01 identity, versions and time rules

Date: 18 Dec 2026 · Status: accepted (pending owner review)

## Decisions

1. **One event = one canonical link.** Links are normalised (lower-case host, no `#fragment`, no `utm_*`/tracking parameters, no default port). The same release seen in two Fed feeds becomes one event.
2. **Same text = repeat; changed text = new version.** The content hash covers title + description after whitespace clean-up. A new hash adds version N+1 and marks the old version `superseded_by`. Old versions are never edited or deleted.
3. **Re-sent old text never undoes a correction.** If a feed re-sends a pre-correction text, it is logged as an `older_version` sighting; the current version stays the correction.
4. **Every sighting is kept** (`observations` table), so "how many times and where was this seen" is answerable.
5. **Knowledge time, not publication time, decides what a historical report may use.** A digest "as of T" only uses runs, versions and sightings observed at or before T.
6. **Imports are idempotent and in time order.** A batch with the same source, mode, time and payload hash is skipped. A batch older than the latest stored run for that source is refused (`out_of_order`), because it could otherwise look like a correction.
7. **Bad timestamps are kept as raw text and stored as unknown.** Unreadable, missing, zone-less (where no rule applies) and future dates get flags that appear in the digest. RBI's zone-less dates are assumed IST and flagged.

## Alternatives rejected

- Deduplicating by title similarity: risks merging two different releases with similar titles. May be added later as a *suggestion* for the Evidence Reviewer, never as an automatic merge.
- Using an AI model for deduplication or "what changed": unnecessary; deterministic code is testable and free.
