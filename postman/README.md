# WheelShift AI — Postman collections

```
postman/
├── collections/
│   ├── 01-health             3 requests    service info, health, OpenAPI
│   ├── 02-similarity        18 requests    three engines × car / motorcycle, caching, validation, API key
│   ├── 03-lead-scoring      12 requests    single, batch, validation, API key
│   ├── 04-inventory-health  12 requests    list, single vehicle, validation, API key
│   └── 05-cache              6 requests    invalidation, validation, API key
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

for c in 01-health 02-similarity 03-lead-scoring 04-inventory-health 05-cache; do
  newman run postman/collections/$c.postman_collection.json \
    -e postman/environments/wheelshift-ai-local.postman_environment.json \
    --env-var "apiKey=$API_KEY" || break
done
```

All requests only read business data; the only side effect is cache entries in Redis.

The "Cache" folder in `02-similarity` needs Redis and a `carId` with at least two similar cars in stock. The OpenAPI request in `01-health` works only when the service runs with `ENV=development`. `04-inventory-health` needs `carId` and `motorcycleId` to be in stock, not sold.
