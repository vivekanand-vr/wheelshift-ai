# Known issues

Open findings from a full review of the service in December 2026: 5 high, 8 medium, 6 low. Reports are deleted once fixed, and numbers are not reused; 001–006 are fixed.

**How they were checked.** The application as reviewed was run against SQLite and an in-memory Redis with sample data. Reports with a *Reproduced* or *Measured* section were confirmed that way. Reports with an *Evidence* section were confirmed by reading the configuration only. MySQL-specific behaviour and the Docker image were not tested.

**Severity.** High: wrong or missing results in normal use, or a broken deployment. Medium: wrong in some cases, a security weakness or a scaling limit. Low: minor or cosmetic.

| # | Issue | Severity | Area |
|---|---|---|---|
| 007 | [Content scores barely distinguish vehicles](007-content-similarity-does-not-rank-well.md) | High | Similarity engine |
| 008 | [Requests block each other: synchronous I/O inside `async` handlers](008-blocking-io-in-async-handlers.md) | High | Performance |
| 009 | [The container health check can never succeed](009-docker-healthcheck-always-fails.md) | High | Deployment |
| 010 | [Most `.env` settings never reach the container](010-compose-ignores-most-settings.md) | High | Deployment |
| 011 | [In full Docker mode the backend never reaches this service](011-backend-container-cannot-reach-ai-service.md) | High | Integration |
| 012 | [One query per candidate or per lead (N+1)](012-one-query-per-candidate.md) | Medium | Performance |
| 013 | [Vehicles that cannot be sold are recommended](013-unavailable-vehicles-recommended.md) | Medium | Similarity engine |
| 014 | [An unknown vehicle id returns 200 with an empty list](014-unknown-vehicle-returns-200.md) | Medium | API |
| 015 | [Internal details are exposed outside development](015-internal-details-exposed.md) | Medium | Security |
| 016 | [Database and Redis passwords with special characters break the connection](016-passwords-not-url-encoded.md) | Medium | Configuration |
| 017 | [The Docker image runs in development mode](017-image-runs-in-development-mode.md) | Medium | Deployment |
| 018 | [Lead scoring weights are only partly configurable](018-lead-weights-not-configurable.md) | Medium | Lead scoring |
| 019 | [Cached results are not invalidated when data changes](019-cache-invalidation-gaps.md) | Medium | Caching |
| 020 | [JSON logs always have `"level": null`](020-json-logs-without-level.md) | Low | Observability |
| 021 | [Batch results have no defined order, and duplicates are inconsistent](021-batch-order-and-duplicates.md) | Low | Lead scoring |
| 022 | [A response dated before the inquiry earns points](022-negative-latency-scores-points.md) | Low | Lead scoring |
| 023 | ["similar price" is shown when the source has no price](023-similar-price-without-a-price.md) | Low | Similarity engine |
| 024 | [A non-ASCII API key returns 500 instead of 403](024-non-ascii-api-key-returns-500.md) | Low | Security |
| 025 | [Unused settings and code, and missing tests](025-dead-code-and-missing-tests.md) | Low | Maintenance |

## Suggested order

1. **Repair the deployment:** 009, 010, 011. All are small changes.
2. **Throughput:** 008, then 012.
3. **Ranking quality:** 007 and 013. These change visible results, so review them with the business.

The Postman collection `04-known-issues` asserts the correct behaviour for 014 and 021. When an issue is fixed, delete its file and its row here, and move the check to the regular collection.
