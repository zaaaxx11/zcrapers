# zcrapers — public API contract

Base URL: `https://your-deployment.example` (self-hosted)

Auth: every request needs `X-API-Key: <ZCRAPERS_API_KEY>`.

Error shape (uniform):

```json
{ "detail": "human-readable message", "code": "machine_code" }
```

## POST /google-maps-search

Submit a search job. Returns immediately.

Request:

```json
{
  "query": "specialty coffee shops in Amsterdam",
  "limit": 200,
  "options": {
    "detail_route": true,
    "enrich_website": false
  }
}
```

`202 Accepted`:

```json
{ "request_id": "8f14e45f-…", "status": "queued", "estimate": { "places": 200, "eta_s": 30 } }
```

## Job lifecycle

```
queued ─▶ running ─▶ completed
              │─▶ failed        (retriable: POST /requests/{id}/retry)
              └─▶ cancelled     (POST /requests/{id}/cancel)
```

`GET /requests/{id}` →

```json
{
  "request_id": "8f14e45f-…",
  "status": "running",
  "progress": { "done": 87, "total": 200 },
  "results": [ { "…106 columns…" } ]
}
```

## Canonical result schema (excerpt)

106 columns, fixed order. Sample:

| column | type | notes |
|---|---|---|
| `place_id` | string | stable Google place id |
| `name` | string | |
| `category` | string | normalized |
| `lat`, `lng` | float | WGS84 |
| `rating` | float | nullable |
| `reviews_count` | int | nullable |
| `phone_intl` | string | E.164 |
| `website` | string | nullable |
| `address_*` | string | split fields (street/city/postcode/country) |
| `opening_hours` | json | per-day map |
| `…` | | full list via `GET /requests/{id}/export/json` |

## Export

```
GET /requests/{id}/export/csv
GET /requests/{id}/export/xlsx
GET /requests/{id}/export/json
```

Streams the full result set in the requested format. Content-Disposition is set
for direct download.

## Estimate

```
POST /queries/estimate  { "query": "dentists in Jakarta", "limit": 5000 }
→ { "places": 5012, "search_seconds": 173, "detail_seconds": 7200 }
```

Use it to size a job before submitting; never billed, never runs the engine.

## Rate limits

Default `ZCRAPERS_QPS_LIMIT` / `ZCRAPERS_SCRAPE_QPS_LIMIT` — 429 responses carry
`Retry-After`.
