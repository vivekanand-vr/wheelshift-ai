# 008 — Requests block each other: synchronous I/O inside `async` handlers

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Performance | Open | `app/api/v1/similarity.py`, `app/api/v1/lead_scoring.py`, `app/main.py:81-90` |

## Problem

All handlers except those for inventory health are `async def` but call synchronous SQLAlchemy, Redis and scikit-learn code. That runs on the event loop, so one worker handles one request at a time, and `/health` waits too. With the backend's 3-second timeout, a few concurrent cold requests are enough for users to see empty recommendations.

## Reproduced

Three concurrent similarity requests, each stubbed to take 1 second, finished together after 3.01 seconds.

## Suggested fix

Change the handlers to plain `def`, so that FastAPI runs them in its thread pool. `get_collaborative_similarity` awaits the content handler for its fallback; remove that `await`. Keep the thread count and the SQLAlchemy pool (5 + 5) in proportion.
