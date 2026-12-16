# Downstream Agents consume immutable Event Documents through a transactional Postgres outbox

GNDA publishes one immutable, JSON-Schema-validated Event Document per Financial Event version. In the same Postgres transaction, it appends records to a Notification Outbox. Downstream Agents poll the outbox through dedicated views and restricted roles, keep their own durable Consumer Cursor, and process notifications at-least-once and idempotently: they deduplicate delivery by notification ID and analysis by (Event ID, Event version). They never read GNDA's internal tables or unvalidated AI output. Every restricted content field carries a Permission Envelope, which consumers must honour and which GNDA also enforces at its service and database boundaries.

We chose an outbox in the database we already run over Kafka, RabbitMQ or Redis Streams, which would add a service we cannot host reliably for free. We also rejected direct table access, which would couple every future Agent to GNDA's internals. The outbox sits behind an interface, so a broker or an authenticated HTTP API can replace or front it later without changing the Event Document contract.

## Consequences

- A sequence number alone does not guarantee commit order. Consumers must not be able to miss notifications because concurrent transactions commit out of order. The spec must choose the mechanism, for example a single writer under the Collection Cycle lease with human corrections taking the same lease, or a commit-safe watermark.
- Merges and splits leave tombstones with successor IDs. Material corrections, retractions, disputes and permission withdrawals notify consumers, who must reconsider cached analysis.
- Immutability never overrides legally required deletion or publisher retention limits. Restricted content is removed, and permitted audit metadata and tombstones remain.
- Outbox retention is bounded by the Q8 storage limits. Consumers that fall behind the retention window resynchronise from a snapshot; missing notifications are never silently skipped.
- The contract follows semantic versioning, with published schemas, examples and contract tests. Consumers tolerate unknown optional fields and Event Types.
