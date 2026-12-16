# The collector is a portable run-once command, hosted on Oracle Always Free with a local fallback

GNDA's backend is a stateless Python command that runs one complete Collection Cycle and exits. All state lives in the database, and a database-backed lease prevents overlapping cycles. Any scheduler can run it: cron on an Oracle Always Free VM (preferred, if registration and capacity allow) or Windows Task Scheduler on a team member's computer (development and fallback). Vercel Hobby hosts only the Next.js dashboard, authentication and lightweight read APIs. GitHub Actions runs only CI: tests, linting, builds, deployments and fixture-based Connector tests.

## Considered options

- **GitHub Actions as the collector**: rejected. GitHub's Additional Product Terms (effective 27 Aug 2026) say Actions should not be used "as part of a serverless application", nor, on GitHub-hosted runners, for activity unrelated to producing, testing, deploying or publishing the software. Scheduled runs are also best-effort and are disabled after 60 idle days.
- **Vercel cron**: rejected. Hobby allows at most one run per day.
- **Google Cloud Run + Scheduler**: rejected. It needs a billing account, and overruns are charged rather than blocked, which breaks the ₹0 guarantee.
- **Cloudflare Workers cron**: rejected. The free plan's CPU limit per run is too small for parsing and grouping in Python.

## Consequences

- Continuous operation is not guaranteed. If Oracle is unavailable, v1 runs locally, and the product and reflection must say so plainly.
- We never upgrade plans or inflate resource usage to avoid Oracle's idle-instance reclamation.
- Every cycle writes a Cycle Record, and the dashboard reports measured freshness, gaps and success rate instead of claiming 24/7 operation.
- Hosting configuration is kept separate from the application, so moving host means changing a scheduler entry, not code.
