import { useEffect, useState } from "react";
import { experimental_ProviderIcon as ProviderIcon, experimental_useProviders as useProviders,
  useRpc, useSdk } from "@get-bb/plugin-sdk/app";
import type { Quota, rpcContract, SessionStats, UsageSummary } from "./server";

const number = new Intl.NumberFormat();
const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });

const tokscaleClient: Record<string, string> = { "claude-code": "claude" };
const quotaProvider: Record<string, string> = { "claude-code": "claude" };

type Snapshot = {
  providerId: string; model: string | null; reasoning: string | null;
  context: { used: number; max: number } | null;
  reportedTokens: number | null;
  stats: SessionStats | null; quotas: Quota[];
};

function localDay(ms: number) {
  return new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(ms));
}

function useThreadStats(threadId: string) {
  const sdk = useSdk();
  const rpc = useRpc<typeof rpcContract>();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    let providerThreadId: string | null = null;
    let running = false, pending = false, last = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function latest(type: "thread/contextWindowUsage/updated" | "thread/tokenUsage/updated") {
      const [row] = await sdk.threads.events.list({ threadId, types: [type], order: "desc", limit: "1", signal });
      return row?.data as any;
    }
    async function load() {
      if (running) { pending = true; return; }
      running = true; last = Date.now();
      try {
        const [detail, options] = await Promise.all([sdk.threads.get({ threadId, signal }) as Promise<any>,
          sdk.threads.defaultExecutionOptions({ threadId }) as Promise<any>]);
        const providerId: string = detail.providerId;
        {
          const [identity] = await sdk.threads.events.list({ threadId, types: ["thread/identity"], order: "desc", limit: "1", signal });
          providerThreadId = (identity?.data as any)?.providerThreadId ?? null;
        }
        const [ctx, usage] = await Promise.all([latest("thread/contextWindowUsage/updated"), latest("thread/tokenUsage/updated")]);
        // BB publishes either a nested `snapshot` or the flat fields, depending on the provider and turn.
        const win = ctx?.contextWindowUsage;
        const used = win?.snapshot?.usedTokens ?? win?.usedTokens;
        const max = win?.snapshot?.contextWindowTokens ?? win?.modelContextWindow ?? usage?.tokenUsage?.modelContextWindow;
        const context = typeof used === "number" && typeof max === "number" && max > 0 ? { used, max }
          : typeof max === "number" && max > 0 && typeof usage?.tokenUsage?.last?.totalTokens === "number" ? { used: usage.tokenUsage.last.totalTokens, max } : null;
        const [stats, quotas] = await Promise.all([
          providerThreadId ? rpc.call("sessionStats", { client: tokscaleClient[providerId] ?? providerId, sessionId: providerThreadId,
            since: localDay(detail.createdAt - 86400000) }).catch(() => null) : null,
          rpc.call("quotas").catch(() => [] as Quota[]),
        ]);
        if (!signal.aborted) setSnapshot({ providerId, model: options?.model ?? null,
          reasoning: options?.reasoningLevel ?? null, reportedTokens: usage?.tokenUsage?.total?.totalTokens ?? null, context, stats, quotas });
      } catch { /* Keep the previous snapshot; the next trigger retries. */ }
      finally { running = false; if (pending && !signal.aborted) { pending = false; schedule(); } }
    }
    function schedule() {
      clearTimeout(timer);
      timer = setTimeout(() => void load(), Math.max(0, 2000 - (Date.now() - last)));
    }
    const unsubscribe = sdk.subscribe({ event: "thread:changed", threadId, callback: schedule });
    const poll = setInterval(() => void load(), 15000);
    void load();
    return () => { controller.abort(); unsubscribe(); clearInterval(poll); clearTimeout(timer); };
  }, [sdk, rpc, threadId]);
  return snapshot?.providerId ? snapshot : null;
}

function QuotaChips({ quotas }: { quotas: Quota[] }) {
  return <>{quotas.map(q => <span key={q.provider + q.account} className="nexus-chip" data-idle={!q.active}
    title={`${q.account}${q.plan ? " · " + q.plan : ""}${q.observedAt ? " · observed " + new Date(q.observedAt).toLocaleTimeString() : ""}`}>
    {q.account}{q.windows.map(w => <b key={w.label} data-hot={w.usedPercent >= 90}
      title={w.resetsAt ? "resets " + new Date(w.resetsAt).toLocaleString() : undefined}> {w.label} {w.usedPercent}%</b>)}</span>)}</>;
}

function Stats({ threadId }: { threadId: string }) {
  const { providers } = useProviders();
  const shot = useThreadStats(threadId);
  if (!shot) return null;
  const provider = providers.find(p => p.id === shot.providerId) ?? { id: shot.providerId };
  const quotas = shot.quotas.filter(q => q.provider === (quotaProvider[shot.providerId] ?? shot.providerId) && q.windows.length);
  const pct = shot.context ? Math.min(100, Math.round(shot.context.used / shot.context.max * 100)) : null;
  return <div className="nexus-stats" aria-live="off">
    <span className="nexus-chip"><ProviderIcon providerKind="agent" provider={provider} /> {"displayName" in provider ? provider.displayName : shot.providerId}</span>
    {shot.model && <span className="nexus-chip">{shot.model}{shot.reasoning ? " · " + shot.reasoning : ""}</span>}
    {shot.context && <span className="nexus-chip" title={`${number.format(shot.context.used)} of ${number.format(shot.context.max)} context tokens`}>
      ctx {compact.format(shot.context.used)}/{compact.format(shot.context.max)}
      <meter min={0} max={100} low={60} high={85} optimum={0} value={pct ?? 0} aria-label="Context used" /> {pct}%</span>}
    {shot.stats?.tokens == null && shot.reportedTokens != null && <span className="nexus-chip" title={number.format(shot.reportedTokens) + " tokens reported by this thread’s provider"}>
      {compact.format(shot.reportedTokens)} tokens</span>}
    {shot.stats?.tokens != null && <span className="nexus-chip" title={`${number.format(shot.stats.tokens)} tokens · ${shot.stats.models.join(", ")}`}>
      {compact.format(shot.stats.tokens)} tok</span>}
    {shot.stats?.costUsd != null && !quotas.length && <span className="nexus-chip" title="Estimated at API list prices">${shot.stats.costUsd.toFixed(2)}</span>}
    {shot.stats?.costUsd != null && quotas.length > 0 && <span className="nexus-chip" title="API-equivalent value of this thread">≈${shot.stats.costUsd.toFixed(2)}</span>}
    <QuotaChips quotas={quotas} />
  </div>;
}

const visibilityKey = "nexus.Thread stats";
function headerVisible() {
  try { return localStorage.getItem(visibilityKey) !== "off"; } catch { return true; }
}
export function ThreadStats({ threadId }: { threadId: string }) {
  const [visible, setVisible] = useState(headerVisible);
  useEffect(() => {
    const sync = () => setVisible(headerVisible());
    window.addEventListener("storage", sync);
    window.addEventListener("nexus-usage-settings", sync);
    return () => {
      window.removeEventListener("storage", sync);
      window.removeEventListener("nexus-usage-settings", sync);
    };
  }, []);
  return visible ? <Stats threadId={threadId} /> : null;
}

export function Usage() {
  const rpc = useRpc<typeof rpcContract>();
  const [data, setData] = useState<UsageSummary | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const next = await rpc.call("usage");
        if (active) { setData(next); setFailed(false); }
      } catch { if (active) setFailed(true); }
      if (active) timer = setTimeout(refresh, 60000);
    }
    void refresh();
    return () => { active = false; clearTimeout(timer); };
  }, [rpc]);
  const today = data?.days.at(-1)?.tokens;
  const max = Math.max(1, ...(data?.days.map(day => day.tokens ?? 0) ?? []));
  return <main className="nexus-usage"><header><div><small>TOKEN MONITOR</small><h1>Usage</h1></div>
    <label><input type="checkbox" defaultChecked={headerVisible()} onChange={event => {
      localStorage.setItem(visibilityKey, event.target.checked ? "on" : "off");
      window.dispatchEvent(new Event("nexus-usage-settings"));
    }} /> Show thread stats</label></header>
    {failed && <p role="status">Token Monitor archive unavailable. Check that Token Monitor has collected sessions on the BB server.</p>}
    {!data && !failed && <p role="status">Reading archive…</p>}
    {data && <><p>{data.machine} · Last capture {data.capturedAt ? new Date(data.capturedAt).toLocaleString() : "unavailable"}</p>
      <section><h2>Today</h2><strong>{today == null ? "No recorded usage" : number.format(today) + " tokens"}</strong></section>
      <section><h2>Last 7 days</h2>{data.days.map(day => <div className="usage-day" key={day.date}>
        <time>{day.date}</time><meter aria-label={day.date + " tokens"} min={0} max={max} value={day.tokens ?? 0}/>
        <span>{day.tokens == null ? "No data" : number.format(day.tokens)}</span></div>)}</section>
      <section><h2>Tokens by tool · 7 days</h2>{data.clients.length ? data.clients.map(client =>
        <p key={client.name}>{client.name} <b>{number.format(client.tokens)}</b></p>) : <p>No recorded usage</p>}</section></>}
  </main>;
}
