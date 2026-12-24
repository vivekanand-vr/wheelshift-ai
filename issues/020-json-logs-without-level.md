# 020 — JSON logs always have `"level": null`

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Observability | Open | `app/utils/logger.py:42-46` |

## Problem

The format string uses `%(level)s`, but the logging attribute is `levelname`. Log tools cannot filter by severity.

## Reproduced

```
{"timestamp": "…", "level": null, "name": "x", "message": "boom", …}
```

## Suggested fix

In `add_fields`, set `log_record['level'] = record.levelname`.
