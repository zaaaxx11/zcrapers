#!/usr/bin/env node
/**
 * Minimal zcrapers API client — submit, poll, export.
 *
 * Usage:
 *   ZCRAPERS_API_KEY=... node examples/client.js "gyms in Berlin" 500
 */
const BASE = process.env.ZCRAPERS_BASE_URL || "https://your-deployment.example";
const HEADERS = { "X-API-Key": process.env.ZCRAPERS_API_KEY };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function submit(query, limit) {
  const res = await fetch(`${BASE}/google-maps-search`, {
    method: "POST",
    headers: { ...HEADERS, "Content-Type": "application/json" },
    body: JSON.stringify({ query, limit }),
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return (await res.json()).request_id;
}

async function poll(jobId, intervalMs = 2000, timeoutMs = 3600_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const res = await fetch(`${BASE}/requests/${jobId}`, { headers: HEADERS });
    if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
    const job = await res.json();
    if (["completed", "failed", "cancelled"].includes(job.status)) return job;
    await sleep(intervalMs);
  }
  throw new Error(`timeout waiting for ${jobId}`);
}

async function main() {
  const query = process.argv[2] || "specialty coffee shops in Amsterdam";
  const limit = Number(process.argv[3] || 200);

  const jobId = await submit(query, limit);
  console.log(`job: ${jobId}`);

  const job = await poll(jobId);
  console.log(`status: ${job.status}, rows: ${(job.results || []).length}`);

  if (job.status === "completed") {
    const csv = await fetch(`${BASE}/requests/${jobId}/export/csv`, { headers: HEADERS });
    const { writeFileSync } = await import("node:fs");
    writeFileSync(`${jobId}.csv`, Buffer.from(await csv.arrayBuffer()));
    console.log(`saved ${jobId}.csv`);
  }
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
