# GNDA Event Document and Notification contract: DRAFT (design artefact from grilling Q14)

The formal JSON Schema files (draft 2020-12), example documents and contract tests are written during implementation from this draft. Contract version starts at 1.0.0 (semver: optional additive fields = minor; compatible corrections = patch; removals, meaning changes or incompatible requirements = major). Timestamps are ISO 8601 UTC; IST is for presentation only. Consumers MUST ignore unknown optional fields and tolerate unknown Event Types.

## Event Document (one per Event version, immutable once published)

| Field | Notes |
|---|---|
| schema_version | Contract semver |
| event_id, event_version | Stable ID; version increments on every change |
| lifecycle_status | ACTIVE \| SUPERSEDED (tombstone) \| WITHDRAWN (content removed under Q6/Q8) |
| successor_event_ids | Present when superseded by a merge or split |
| category, event_type, secondary_tags, taxonomy_version, classification_method | Category derived from event_type (Q11) |
| occurrence_date, occurrence_date_source | explicit \| inferred \| publication_fallback \| unknown (Q4) |
| created_at, updated_at | UTC |
| verification_status | OFFICIALLY_CONFIRMED \| CORROBORATED \| SINGLE_SOURCE \| DISPUTED (Q3/Q9) |
| priority, priority_reasons, priority_policy_version | Never Impact (Q11) |
| entities[] | entity_id, entity_type, role (PRIMARY_SUBJECT \| PARTICIPANT \| MENTIONED), evidence refs (Q12) |
| unresolved_mentions[] | Where permitted; never used for portfolio matching |
| facts[] | Validated financial facts with value, unit, currency, period and evidence refs |
| attributed_claims[] | Claim text, attributed source, evidence refs (causes, projections, forward-looking statements) |
| evidence[] | Article Revision refs with role (SUPPORTING \| RELATED_COVERAGE), Publication ID, Credibility Tier, permitted URL + metadata, publication + retrieval timestamps |
| event_links[] | Neutral links to related Events with link type |
| summary | status (VALIDATED \| SUMMARY_PENDING), text if validated, cited Revision IDs, model version, prompt version |
| permission_envelope | Per restricted field (below); derived summaries inherit the most restrictive permissions of their evidence |

### Permission Envelope (per restricted content field)
internal_processing, third_party_ai_processing, public_display, private_display, storage, retention_or_expiry, attribution_requirement, source_permission_policy_version.

## Notification Outbox record

| Field | Notes |
|---|---|
| notification_id | Unique; consumers deduplicate delivery on it |
| delivery_sequence | Monotonic, commit-safe ordering (mechanism decided in the spec; a sequence alone is not enough) |
| notification_type | EVENT_CREATED, EVENT_MATERIALLY_UPDATED, VERIFICATION_CHANGED, EVENT_CORRECTED, EVENT_DISPUTED, EVENT_MERGED, EVENT_SPLIT, PRIORITY_CHANGED, PERMISSION_CHANGED, CONTENT_WITHDRAWN |
| event_id, event_version, previous_event_version | |
| created_at, reason, schema_version | |

No notifications for duplicate sightings, syndicated copies, spelling-only corrections or Related Coverage that does not materially change the Event. Several notifications may refer to the same Event version; consumers must not merge away their distinct meanings.

## Consumer obligations
Durable Consumer Cursor; bounded batches; advance the cursor only after successful processing; failed-notification records and retries; enforce the Permission Envelope before displaying, storing or sending content to any AI provider; attribute any analysis to the consuming Agent; resynchronise from a snapshot when the cursor falls outside outbox retention.

## Additions from grilling Q20 (minor version, additive)
| Field | Notes |
|---|---|
| facts[].figure | canonical_value (decimal string), currency, unit, original_scale, normalised_scale, precision_qualifier (EXACT/APPROXIMATE/LOWER_BOUND/UPPER_BOUND/RANGE), lower_bound, upper_bound, measurement_context (metric + kind REPORTED/ESTIMATE/FORECAST/REVISED/ACTUAL), entity_id, original_text (Permission Envelope applies), evidence refs |
| facts[].period | original_label, resolved_start, resolved_end, resolution_method, fiscal_calendar_provenance, resolution_status |
| timestamps | occurrence_time, occurrence_time_provenance, publication_time(s), update_time(s), collection_time, processing_time, original source timestamp + IANA zone where permitted |
| market_session | context (PRE_OPEN/MARKET_HOURS/POST_CLOSE/CLOSED_BEFORE_SESSION/CLOSED_WEEKEND/CLOSED_HOLIDAY/SPECIAL_SESSION/UNKNOWN), calendar_id, classified_timestamp, publication_fallback (bool), session_open, session_close, next_regular_open (+ verified flag), trading_calendar_version, calendar_source_refs |
| normalisation_policy_version | |
