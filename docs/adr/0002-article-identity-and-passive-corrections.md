# Article identity is the canonical URL; corrections are captured passively

An Article is identified by its normalised canonical URL: known tracking parameters and fragments are removed, parameters that identify distinct articles are kept, and AMP or mobile variants are merged where their equivalence can be established. Feed GUIDs are trusted only within their own feed. Every change to an Article's headline, summary or permitted content adds an immutable **Article Revision**. In v1, revisions are captured only when an item reappears through a permitted feed or API. GNDA does not re-check article pages.

## Considered options

- **Content-hash identity**: rejected. Corrections would look like unrelated duplicates, and the same story would fail to match across collection routes whose snippets differ.
- **Feed GUID identity**: rejected. GUIDs are unique only within one feed, and GDELT provides none.
- **Active page re-checking**: rejected for v1. It spends request and rate-limit budget we cannot afford at ₹0, and it risks breaching publisher terms.

## Consequences

- Comprehensive correction detection is **not guaranteed** in v1. A correction published after an item leaves its feed will be missed, and the spec and dashboard must say so.
- Syndicated copies at different publishers' URLs remain separate Articles, so independence is decided separately from identity.
