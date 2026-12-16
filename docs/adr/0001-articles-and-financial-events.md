# Store Articles and Financial Events separately

GNDA keeps two linked records instead of one news feed. An **Article** is what one Source Group published, kept with its original metadata and only the content we are permitted to store. A **Financial Event** is derived from one or more Articles and is revised as reporting develops. Downstream Agents consume Financial Events, and every Event links to the Articles that support it.

We chose this over article-only output, which would make every downstream Agent re-group the same news and count one occurrence as many signals. We also rejected event-only output, which would lose source provenance and make grouping mistakes unrecoverable. Grouping happens before any Gemini call, so the number of AI calls scales with Events rather than Articles, which keeps us inside the free tier. Revisions add new versions and never overwrite, so historical evidence is never lost.

## Consequences

- A Financial Event changes after it is first emitted. Consumers must use its version and updated-at time, not assume it is final.
- If grouping is wrong, Events can be rebuilt from the stored Articles without collecting anything again.
