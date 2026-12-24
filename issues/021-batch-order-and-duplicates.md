# 021 — Batch results have no defined order, and duplicates are inconsistent

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Lead scoring | Open | `app/api/v1/lead_scoring.py:105-144`; `app/services/lead_scoring.py:102-145` |

## Problem

- Results are cache hits first and then fresh scores in database order, so the order changes as the cache fills. The backend's API description promises "sorted by score descending", but neither service sorts.
- A repeated id is returned once when fresh and several times when cached. Repeated unknown ids are always repeated in `failedIds`.

## Reproduced

`[9, 2, 9, 1, 777, 777]`: the first call gives results `1, 2, 9` with `totalScored` 3, the second gives `9, 2, 9, 1` with `totalScored` 4. `failedIds` is `[777, 777]` both times.

## Suggested fix

Remove duplicates first (`dict.fromkeys(ids)`) and sort the results by score descending, then id.
