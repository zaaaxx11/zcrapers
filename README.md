# zcrapers

API-first Google Maps data extraction service. Submit a query, get a `jobId` back
immediately, poll for the result. Self-hosted on a single box, with **no paid data
API in the request path**.

> This is a curated public mirror. The extraction engine, source-layer adapters and
> proxy strategy live in a private repository. What's shown here is the public
> contract: the API surface, the job lifecycle, and how to adopt it as a client.

## Highlights

| | |
|---|---|
| Marginal cost per query | **$0** |
| Throughput | **29 places/second** (search layer) |
| Canonical output | **106 columns**, fixed names and order |
| Job model | Async: `POST` → `jobId` → poll → export |
| Test suite | **2,528 passing** (offline, fully synthetic) |

## Public API surface

```
POST   /google-maps-search          submit a search (query + options)
GET    /requests                    list jobs
GET    /requests/{id}               job status + partial results
POST   /requests/{id}/cancel        cancel a running job
POST   /requests/{id}/retry         retry a failed job
GET    /requests/{id}/export/{fmt}  export (csv / xlsx / json)
DELETE /requests/{id}               delete a job
POST   /queries/estimate            dry-run volume/cost estimate
GET    /health                      liveness
```

All endpoints are authenticated with `X-API-Key` (`ZCRAPERS_API_KEY`).

## Adopt it via the API

No SDK needed — the surface is plain HTTP + JSON.

**Submit + poll (Python):**

```python
import time, httpx

BASE = "https://your-deployment.example"
HEADERS = {"X-API-Key": "YOUR_KEY"}

resp = httpx.post(f"{BASE}/google-maps-search",
                  headers=HEADERS,
                  json={"query": "specialty coffee shops in Amsterdam",
                        "limit": 200})
job_id = resp.json()["request_id"]

while True:
    job = httpx.get(f"{BASE}/requests/{job_id}", headers=HEADERS).json()
    if job["status"] in ("completed", "failed", "cancelled"):
        break
    time.sleep(2)

rows = job["results"]          # 106-column canonical schema
print(len(rows), "places")
```

**Submit + poll (JavaScript):**

```js
const BASE = "https://your-deployment.example";
const HEADERS = { "X-API-Key": process.env.ZCRAPERS_API_KEY };

const { request_id } = await fetch(`${BASE}/google-maps-search`, {
  method: "POST",
  headers: { ...HEADERS, "Content-Type": "application/json" },
  body: JSON.stringify({ query: "gyms in Berlin", limit: 500 }),
}).then(r => r.json());

let job;
do {
  await new Promise(r => setTimeout(r, 2000));
  job = await fetch(`${BASE}/requests/${request_id}`, { headers: HEADERS })
    .then(r => r.json());
} while (!["completed", "failed", "cancelled"].includes(job.status));

console.log(job.results.length, "places");
```

A runnable `examples/` client is included.

## Architecture (10,000-foot view)

```
client ──▶ FastAPI (async API layer)
              │  POST /google-maps-search → job row (Postgres, asyncpg/SQLAlchemy)
              ▼
        job queue (visibility-timeout + heartbeat + TTL sweep)
              │
              ▼
        worker pool ──▶ pluggable source layers (L1..L6)   [private]
                        cache, rate limiting, proxy ladder  [private]
              │
              ▼
        canonical 106-column schema ──▶ export (csv/xlsx/json)
```

- **API layer** (`app/api`): FastAPI routers, request validation, export.
- **Job store** (Postgres + Alembic migrations): jobs, results, retries.
- **Worker** (`app/worker`): concurrency-limited job consumer with heartbeat
  lease and TTL sweep — details in the private repo.
- **Source layers**: abstracted behind an interface; this public mirror ships the
  seam (`app/worker/engine` interface) but not the extraction logic.

## Quick start (operator view)

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
cp .env.example .env            # set ZCRAPERS_API_KEY
./.venv/bin/python -m alembic upgrade head
uvicorn app.main:app --port 8000
```

`.env.example` is complete and placeholder-only — every knob (job TTL, worker
concurrency, QPS limits, export formats) is documented inline.

## Repo layout

```
├── alembic/          DB migrations (jobs, results, retries)
├── config/           runtime config (proxy allowlists placeholdered)
├── examples/         client.py · client.js — adopt via API
├── docs/             ARCHITECTURE.md · API.md
├── requirements.txt
├── pytest.ini
└── .env.example
```

## Status

Runs in production on a single Ubuntu box. The private engine repo carries the
full CI (byte-compile + 2,528 offline tests on Python 3.12) — this mirror is the
stable public contract and is updated on releases.

## License

MIT — see [LICENSE](LICENSE).
