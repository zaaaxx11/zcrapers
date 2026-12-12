"""Minimal zcrapers API client — submit, poll, export.

Usage:
    ZCRAPERS_API_KEY=... python examples/client.py "gyms in Berlin" 500
"""
import os
import sys
import time

import httpx

BASE = os.environ.get("ZCRAPERS_BASE_URL", "https://your-deployment.example")
API_KEY = os.environ["ZCRAPERS_API_KEY"]
HEADERS = {"X-API-Key": API_KEY}


def submit(query: str, limit: int) -> str:
    r = httpx.post(
        f"{BASE}/google-maps-search",
        headers=HEADERS,
        json={"query": query, "limit": limit},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["request_id"]


def poll(job_id: str, interval_s: float = 2.0, timeout_s: float = 3600) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        job = httpx.get(f"{BASE}/requests/{job_id}", headers=HEADERS, timeout=30).json()
        if job["status"] in ("completed", "failed", "cancelled"):
            return job
        time.sleep(interval_s)
    raise TimeoutError(job_id)


def main() -> None:
    query = sys.argv[1] if len(sys.argv) > 1 else "specialty coffee shops in Amsterdam"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 200

    job_id = submit(query, limit)
    print(f"job: {job_id}")

    job = poll(job_id)
    print(f"status: {job['status']}, rows: {len(job.get('results', []))}")

    if job["status"] == "completed":
        export = httpx.get(
            f"{BASE}/requests/{job_id}/export/csv", headers=HEADERS, timeout=60
        )
        with open(f"{job_id}.csv", "wb") as f:
            f.write(export.content)
        print(f"saved {job_id}.csv")


if __name__ == "__main__":
    main()
