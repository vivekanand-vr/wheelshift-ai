# WheelShift AI — Postman collections

```
postman/
├── collections/
│   ├── 01-health             3 requests    service info, health, OpenAPI
│   ├── 02-similarity        14 requests    three engines × car / motorcycle, validation, API key
│   ├── 03-lead-scoring      11 requests    single, batch, validation, API key
│   └── 04-known-issues       5 requests    expected to FAIL, see below
└── environments/
    ├── wheelshift-ai-local          http://localhost:8000
    └── wheelshift-ai-production     template, fill in before use
```

These collections call the AI service directly. To test through the backend, with login and roles, use collections 23 and 24 in the wheelshift-backend repository.

## Use in Postman

1. **Import** the files in `collections/` and `environments/`.
2. Select the **WheelShift AI — local** environment.
3. Set `apiKey` to the `API_KEY` in your `.env`. The default is the placeholder from `.env.example`.
4. Set `carId`, `motorcycleId`, `inquiryId`, `inquiryId2` and `inquiryId3` to ids that exist in your database.

The key is sent by the collection's authorization setting, so you do not need to add it to requests. Most requests have a saved example response.

## Environment variables

| Variable | Local value | Meaning |
|---|---|---|
| `baseUrl` | `http://localhost:8000` | Service address, without a trailing slash |
| `apiKey` | placeholder | Sent as `X-API-Key` |
| `carId`, `motorcycleId` | `1` | Source vehicles |
| `inquiryId`, `inquiryId2`, `inquiryId3` | `1`, `2`, `3` | Inquiries to score |
| `unknownId` | `999999999` | An id that does not exist |
| `limit` | `5` | Suggestions per request |

Do not commit a real key. Put it in Postman's *current value*, or pass it on the command line.

## Run with Newman

```bash
npm install -g newman

for c in 01-health 02-similarity 03-lead-scoring; do
  newman run postman/collections/$c.postman_collection.json \
    -e postman/environments/wheelshift-ai-local.postman_environment.json \
    --env-var "apiKey=$API_KEY" || break
done
```

All requests only read business data; the only side effect is cache entries in Redis.

## Known issues collection

`04-known-issues` checks the *correct* behaviour for open reports in [`/issues`](../issues/README.md), so its `[issue NNN]` tests fail until the bug is fixed. Use it to confirm a fix, and do not use it as a CI gate.

| Request | Report |
|---|---|
| Repeated hybrid request is cached | [003](../issues/003-hybrid-results-never-served-from-cache.md) |
| A larger limit returns more | [004](../issues/004-limit-missing-from-cache-key.md) |
| Unknown vehicle is 404 | [014](../issues/014-unknown-vehicle-returns-200.md) |
| Duplicate ids are scored once | [021](../issues/021-batch-order-and-duplicates.md) |

Results depend on the cache: the check for 004 needs a car whose content result is not cached yet and that has at least two similar cars, and one check for 021 fails only when the score is already cached.
