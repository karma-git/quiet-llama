import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir, hostname } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { DatabaseSync } from "node:sqlite";
import { defineRpcContract, type BbPluginApi } from "@get-bb/plugin-sdk";
import { z } from "zod";

const summary = z.object({
  machine: z.string(),
  capturedAt: z.string().nullable(),
  days: z.array(z.object({ date: z.string(), tokens: z.number().nullable() })),
  clients: z.array(z.object({ name: z.string(), tokens: z.number() })),
});
export type UsageSummary = z.infer<typeof summary>;
const sessionStats = z.object({
  costUsd: z.number().nullable(),
  tokens: z.number().nullable(),
  messages: z.number().nullable(),
  models: z.array(z.string()),
});
const quotaWindow = z.object({ label: z.string(), usedPercent: z.number(), resetsAt: z.number().nullable() });
const quota = z.object({
  provider: z.string(),
  account: z.string(),
  plan: z.string().nullable(),
  active: z.boolean(),
  observedAt: z.number().nullable(),
  windows: z.array(quotaWindow),
});
export type SessionStats = z.infer<typeof sessionStats>;
export type Quota = z.infer<typeof quota>;
export const rpcContract = defineRpcContract({
  usage: { input: z.null(), output: summary },
  sessionStats: { input: z.object({ client: z.string(), sessionId: z.string(), since: z.string() }), output: sessionStats.nullable() },
  quotas: { input: z.null(), output: z.array(quota) },
});

const run = promisify(execFile);
const tokscale = process.env.TOKSCALE_BIN
  ?? [join("/Applications", "Token Monitor.app", "Contents", "Resources", "app.asar.unpacked", "node_modules",
    "@tokscale", "cli-darwin-arm64", "bin", "tokscale")].find(existsSync)
  ?? "tokscale";

async function json(file: string, args: string[]): Promise<unknown> {
  const { stdout } = await run(file, args, { timeout: 20000, maxBuffer: 64 * 1024 * 1024 });
  return JSON.parse(stdout);
}

// Short-lived memoisation so several open threads or panels share one CLI run.
function cached<A, R>(ttlMs: number, key: (arg: A) => string, load: (arg: A) => Promise<R>) {
  const entries = new Map<string, { at: number; value: Promise<R> }>();
  return (arg: A): Promise<R> => {
    const id = key(arg);
    const hit = entries.get(id);
    if (hit && Date.now() - hit.at < ttlMs) return hit.value;
    const value = load(arg);
    entries.set(id, { at: Date.now(), value });
    value.catch(() => entries.delete(id));
    return value;
  };
}

const sessionsSince = cached(4000, (since: string) => since + "|" + (process.env.TOKSCALE_BIN ?? ""),
  (since: string) => json(tokscale, ["models", "--json", "--offline", "--since", since,
    "--group-by", "client,session,model"]) as Promise<{ entries?: Record<string, unknown>[] }>);

async function readSession(input: { client: string; sessionId: string; since: string }): Promise<SessionStats | null> {
  const report = await sessionsSince(input.since);
  const rows = (report.entries ?? []).filter(row => row.client === input.client && row.sessionId === input.sessionId);
  if (!rows.length) return null;
  function sum(keys: string[]) {
    let total = 0;
    for (const row of rows) {
      for (const key of keys) {
        const value = row[key];
        if (typeof value !== "number" || !Number.isFinite(value)) return null;
        total += value;
      }
    }
    return total;
  }
  return { costUsd: sum(["cost"]), messages: sum(["messageCount"]),
    tokens: sum(["input", "output", "cacheRead", "cacheWrite"]),
    models: rows.flatMap(row => typeof row.model === "string" ? [row.model] : []) };
}

const ts = (value: unknown) => typeof value === "string" && !Number.isNaN(Date.parse(value)) ? Date.parse(value) : null;

const pooledCodex = cached<void, Quota[]>(5000, () => "pool", async () => {
  const bb = process.env.BB_CLI ?? "bb";
  const data = await json(bb, ["pool", "account", "list", "--json"]) as { accounts?: Record<string, any>[] };
  return (data.accounts ?? []).filter(a => a.provider === "codex").map(a => ({
    provider: "codex", account: String(a.label ?? a.email ?? a.id), plan: a.subscriptionType ?? null,
    active: a.enabled === true, observedAt: typeof a.observedAt === "number" ? a.observedAt : null,
    windows: ((a.limitWindows ?? []) as Record<string, any>[]).map(w => ({
      label: w.windowMinutes === 300 ? "5h" : w.windowMinutes === 10080 ? "week" : `${w.windowMinutes}m`,
      usedPercent: Math.round(Number(w.utilization) * 100), resetsAt: typeof w.resetAt === "number" ? w.resetAt : null })),
  }));
});

const tokscaleUsage = cached<void, Quota[]>(30000, () => "usage", async () => {
  const rows = await json(tokscale, ["usage", "--json"]) as Record<string, any>[];
  return rows.filter(r => r.provider !== "Codex").map(r => ({
    provider: String(r.provider).toLowerCase(), account: String(r.account?.label ?? r.email ?? r.provider),
    plan: r.plan ?? null, active: r.account?.is_active !== false,
    observedAt: typeof r.freshness?.fetched_at === "number" ? r.freshness.fetched_at * 1000 : null,
    windows: ((r.metrics ?? []) as Record<string, any>[]).map(m => ({
      label: String(m.label), usedPercent: Math.round(Number(m.used_percent)), resetsAt: ts(m.resets_at) })),
  }));
});

async function readQuotas(): Promise<Quota[]> {
  // One source failing must not hide the other.
  const parts = await Promise.allSettled([pooledCodex(), tokscaleUsage()]);
  return parts.flatMap(part => part.status === "fulfilled" ? part.value : []);
}

function archivePath() {
  const home = homedir();
  const base = process.platform === "darwin" ? join(home, "Library", "Application Support")
    : process.platform === "win32" ? process.env.APPDATA ?? join(home, "AppData", "Roaming")
    : process.env.XDG_CONFIG_HOME ?? join(home, ".config");
  return join(base, "Token Monitor", "session-usage-archive.sqlite");
}

function readArchive(): UsageSummary {
  const formatter = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" });
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date();
    date.setDate(date.getDate() - 6 + index);
    return { date: formatter.format(date), tokens: null as number | null };
  });
  const clients = new Map<string, number>();
  const db = new DatabaseSync(archivePath(), { readOnly: true });
  try {
    db.exec("BEGIN");
    const rows = db.prepare(`
      SELECT d.key AS day, json_extract(s.entry_json, '$.client') AS client,
             sum(json_extract(d.value, '$.session.totalTokens')) AS tokens
      FROM sessions s, json_each(s.entry_json, '$.days') d
      WHERE d.key BETWEEN ? AND ?
        AND json_type(d.value, '$.session.totalTokens') = 'integer'
      GROUP BY d.key, client
    `).all(days[0].date, days[6].date);
    for (const row of rows) {
      const day = days.find(d => d.date === row.day);
      if (!day || typeof row.tokens !== "number" || typeof row.client !== "string") continue;
      day.tokens = (day.tokens ?? 0) + row.tokens;
      clients.set(row.client, (clients.get(row.client) ?? 0) + row.tokens);
    }
    const last = db.prepare("SELECT max(json_extract(entry_json, '$.capturedAt')) AS at FROM sessions").get();
    return { machine: hostname(), capturedAt: typeof last?.at === "string" ? last.at : null, days,
      clients: [...clients].map(([name, tokens]) => ({ name, tokens })).sort((a,b) => b.tokens-a.tokens) };
  } finally { db.close(); }
}

export default function nexus(bb: BbPluginApi) {
  bb.rpc.register(rpcContract, { usage: readArchive, sessionStats: readSession, quotas: readQuotas });
}
