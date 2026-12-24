# 024 — A non-ASCII API key returns 500 instead of 403

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Security | Open | `app/security.py:33` |

## Problem

`secrets.compare_digest` accepts only ASCII strings and raises `TypeError` otherwise. Access is still refused, but the request is logged as a server error, which any caller can trigger.

## Reproduced

Header `X-API-Key: é` (Latin-1) → 500.

## Suggested fix

Compare bytes: `secrets.compare_digest(api_key.encode(), settings.api_key.encode())`.
