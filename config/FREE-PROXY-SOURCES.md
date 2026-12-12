# Free-proxy sources from the Ubuntu deployment VPS

Recovered **2026-10-22** from `ubuntu@43.157.224.222` (`VM-0-3-ubuntu`), the box
used for the zcrapers deployment test. Counts are unique normalized endpoints
after removing blank lines, comments, malformed entries, private/loopback
addresses, and duplicates.

## Active list — `config/free_proxies.txt`

**729 HTTP(S) proxies.**

| Source on VPS | Raw count | What it is |
|---|---:|---|
| `/home/ubuntu/zcrapers/data/free_proxies.txt` | 103 | last successfully validated pool |
| `/home/ubuntu/lv-hunt/evidence/egress/working_proxies.json` | 638 | working egress list from the LV test |
| `/home/ubuntu/ph-hunt/followup/working_proxies.txt` | 7 | recent working subset |

These were validated at different times, not all at the same instant. Re-test
before relying on them for a long production run.

## Raw HTTP candidate pool — `config/free_proxies_raw.txt`

**1,933 HTTP(S) candidates.**

Additional source:

| Source on VPS | Raw count | What it is |
|---|---:|---|
| `/home/ubuntu/zcrapers/data/pool_ranked.json` | 1,179 candidates / 103 `ok` | scored validation run |
| `/tmp/proxy_work.txt` | 1,866 lines | raw HTTP proxy scraping output |

This file is deliberately **not** the default worker list: most entries have not
been validated recently. Use `scripts/prep_free_proxies.py` to validate, then
point `ZCRAPERS_FREE_PROXY_LIST` at the resulting `data/free_proxies.txt`.

## SOCKS5 candidate pool — `config/free_proxies_socks5.txt`

**9,979 SOCKS5 candidates.**

| Source on VPS | Raw count | What it is |
|---|---:|---|
| `/home/ubuntu/.hermes/scripts/proxy_pool.json` | 6,661 | old raw SOCKS5 pool |
| `/tmp/mms-hunt/recon/fresh_socks.txt` | 3,920 | fresh SOCKS5 scrape |

The current zcrapers ladder uses `httpx` with HTTP proxies; it does not install
`socksio`, so this file is inventory only. Do not point the HTTP ladder at it
without adding SOCKS support and validating the proxies.

## Operating rule

Free proxies are ephemeral. The committed files are a recovery snapshot, not a
permanent supply. Refresh and validate on the deployment host:

```bash
./scripts/refresh_free_proxies.sh
```

The refresh script writes `data/free_proxies.txt` and refuses to replace the
current pool with fewer than 20 live proxies.
