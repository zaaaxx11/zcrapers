# zcrapers — architecture

This document describes the public, adoptable architecture of zcrapers. The
extraction internals (source adapters, proxy ladder, unblocking strategy) are
deliberately kept in the private engine repo.

## Components

```
┌────────────┐   HTTPS    ┌──────────────────┐
│  client    │──────────▶│  FastAPI layer    │
│ (py/js/any)│            │  app/api          │
└────────────┘            └────────┬─────────┘
                                   │ SQLAlchemy 2.0 (async)
                          ┌────────▼─────────┐
                          │  Postgres        │
                          │  jobs / results  │
                          │  alembic schema  │
                          └────────┬─────────┘
                                   │ SELECT … FOR UPDATE SKIP LOCKED
                          ┌────────▼─────────┐
                          │  worker pool     │
                          │  app/worker      │
                          │  concurrency N   │
                          └────────┬─────────┘
                                   │
                  ┌────────────────▼────────────────┐
                  │  source layers L1..L6 (pluggable)│   ← private repo
                  │  cache · rate limit · proxies    │   ← private repo
                  └────────────────┬────────────────┘
                                   │
                          ┌────────▼─────────┐
                          │  canonical schema │
                          │  106 columns      │
                          └────────┬─────────┘
                                   │
                          ┌────────▼─────────┐
                          │  export csv/xlsx  │
                          └──────────────────┘
```

## Job model

- `POST /google-maps-search` inserts a job row and returns `202` with
  `request_id`. Nothing blocks.
- Workers claim jobs atomically (`SKIP LOCKED`), heartbeat a lease
  (`ZCRAPERS_JOB_VISIBILITY_TIMEOUT`, `ZCRAPERS_JOB_HEARTBEAT_INTERVAL`), and a
  sweeper re-queues jobs whose lease expired (`ZCRAPERS_JOB_TTL_SWEEP_INTERVAL`).
- Failures increment `attempts` up to `ZCRAPERS_MAX_ATTEMPTS`, then the job is
  `failed` and can be retried manually.
- Partial results are visible while the job runs — poll
  `GET /requests/{id}` for `progress` and the rows already completed.

## Concurrency & fairness

- Two limit knobs: `ZCRAPERS_QPS_LIMIT` (API) and `ZCRAPERS_SCRAPE_QPS_LIMIT`
  (engine). Both are token-bucket, shared across workers when
  `ZCRAPERS_RATELIMIT_SHARED=1`.
- Worker concurrency is `ZCRAPERS_WORKER_CONCURRENCY`; one process per box is
  the supported deployment (scale vertically or run additional workers on a
  second box against the same DB).

## Source-layer seam

`app/worker/engine` defines the interface every source layer implements:

```python
class SourceLayer(Protocol):
    name: str
    async def search(self, query: str, limit: int) -> list[dict]: ...
    async def detail(self, place: dict) -> dict | None: ...
```

The public repo ships the seam and a synthetic `fake` engine
(`ZCRAPERS_ENGINE=fake`) so the full job pipeline — queue, worker, export — can
run end-to-end offline with deterministic data. That's what the test suite
exercises (2,528 offline tests).

## Canonical schema

Every row, from any layer, is normalized into the same 106-column schema before
being persisted. Export formats are pure projections of that schema — no
per-format logic, no per-source leakage. This is what makes the output
stable across engine upgrades: clients adopt the schema, not the engine.

## Deployment notes

- Single Ubuntu box, Postgres local or managed; no paid data API anywhere in
  the request path.
- `alembic upgrade head` on deploy; migrations are forward-only.
- Health: `GET /health` for the API process; worker liveness is observable via
  job heartbeats in the DB.
