# 004 — `limit` is ignored when a result comes from the cache

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Caching | Open | `app/utils/cache.py:34-36, 121, 135`; `app/api/v1/similarity.py:36-39, 92-95` |

## Problem

The cache key does not include `limit`, and the cached list is returned as it is. A first call with a small limit restricts later callers for 30 minutes (content) or 24 hours (collaborative). A first call with a large limit makes later callers receive more items than they asked for.

## Reproduced

| Endpoint | First call | Second call | Items in second response |
|---|---|---|---|
| `/similar/content` | `limit=2` | `limit=10` | 2 |
| `/similar/collaborative` | `limit=2` | `limit=10` | 2 |

## Suggested fix

Always compute and cache the maximum (50) and slice to `limit` when responding. This keeps one key per vehicle and makes invalidation simple.
