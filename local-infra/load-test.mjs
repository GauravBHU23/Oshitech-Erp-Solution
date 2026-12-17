#!/usr/bin/env node

// Read-only smoke/load test for the public edge. Never point this at a third-party
// service; use the Oshitech origin or a staging URL and keep concurrency modest.
const base = (process.env.LOAD_TEST_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const concurrency = Math.max(1, Number(process.env.LOAD_TEST_CONCURRENCY || 10));
const requestsPerWorker = Math.max(1, Number(process.env.LOAD_TEST_REQUESTS || 20));
const paths = ["/api/v1/public-notices/", "/api/v1/public-overview/", "/api/v1/subscriptions/catalog/"];

const samples = [];
const statuses = new Map();
async function one(path) {
  const started = performance.now();
  try {
    const response = await fetch(`${base}${path}`, { headers: { Accept: "application/json" } });
    const ms = performance.now() - started;
    samples.push(ms);
    statuses.set(response.status, (statuses.get(response.status) || 0) + 1);
    await response.arrayBuffer();
  } catch {
    samples.push(performance.now() - started);
    statuses.set("network-error", (statuses.get("network-error") || 0) + 1);
  }
}

async function worker() {
  for (let index = 0; index < requestsPerWorker; index += 1) {
    await one(paths[index % paths.length]);
  }
}

const started = Date.now();
await Promise.all(Array.from({ length: concurrency }, worker));
samples.sort((a, b) => a - b);
const percentile = (p) => samples[Math.min(samples.length - 1, Math.floor(samples.length * p))] || 0;
console.log(JSON.stringify({
  base,
  total: samples.length,
  concurrency,
  requestsPerWorker,
  durationMs: Date.now() - started,
  p50Ms: Math.round(percentile(0.5)),
  p95Ms: Math.round(percentile(0.95)),
  statuses: Object.fromEntries(statuses),
}, null, 2));
