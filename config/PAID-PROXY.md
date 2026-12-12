# Paid residential proxy — config checklist

This is the only place the paid proxy needs to be configured: it is read from
`Settings` (environment / `.env`), never from source code.

## 1. Put the provider URL in `.env`

```bash
ZCRAPERS_PAID_PROXY_URL=http://USER:PASSWORD@HOST:PORT
```

- Use the **HTTP proxy** endpoint from the provider (RainProxy/other residential
  provider). URL-encode special characters in the password.
- Multiple paid URLs are allowed, separated by commas or semicolons.
- Leave it empty for no paid rung.

## 2. Set the budget

```bash
ZCRAPERS_PAID_PROXY_BUDGET=
```

- Empty = unlimited paid attempts. This is the shipped `.env` default.
- Integer = maximum paid attempts in this worker process.
- `0` = paid rung disabled.

## 3. Choose the rung order

Free-first (default, recommended while testing):

```bash
ZCRAPERS_ENGINE=ladder
ZCRAPERS_FREE_PROXY_LIST=config/free_proxies.txt
ZCRAPERS_ALLOW_FREE_PROXY_WHEN_PAID=true
ZCRAPERS_LADDER_PREFER_FREE=true
```

Paid after direct, no free rung:

```bash
ZCRAPERS_ENGINE=ladder
ZCRAPERS_FREE_PROXY_LIST=
ZCRAPERS_ALLOW_FREE_PROXY_WHEN_PAID=false
ZCRAPERS_LADDER_PREFER_FREE=false
ZCRAPERS_PAID_PROXY_URL=http://USER:PASSWORD@HOST:PORT
```

The production ladder is:

```text
L1 direct -> L2 free proxy -> L3 paid proxy
```

The first rung that returns non-empty rows wins; rows are never merged across
rungs. A paid proxy is skipped (attempts=0) when its URL is empty, its budget is
`0`, or no proxy is live.

## 4. Restart and verify

```bash
sudo systemctl restart zcrapers-api zcrapers-worker
curl -fsS http://127.0.0.1:8000/health
```

In a completed job's `ladder_metrics.pool` look for:

```json
{
  "paid_configured": true,
  "paid_live": 1,
  "paid_budget": null,
  "free_live": 729
}
```

`paid_configured` only says the URL is present. `paid_live > 0` and a non-zero
budget mean the paid rung can actually be used.

## 5. Free proxy snapshot

`config/free_proxies.txt` is the **active snapshot** (729 HTTP proxies
recovered from the Ubuntu deployment VPS on 2026-10-22), not a permanent pool.
`config/free_proxies_raw.txt` keeps 1,933 raw HTTP candidates and
`config/free_proxies_socks5.txt` keeps 9,979 raw SOCKS5 candidates for
re-validation. Free proxies die within hours; refresh the production pool with:

```bash
./scripts/refresh_free_proxies.sh
```

The refresh script writes `data/free_proxies.txt` and keeps the previous pool if
the new validation yields fewer than 20 live proxies. Point
`ZCRAPERS_FREE_PROXY_LIST` at `data/free_proxies.txt` after a refresh if you want
the freshly validated list instead of the committed snapshot.
