import { useEffect, useState } from "react";
import { definePluginApp, experimental_useSidebarThreads as useFleet,
  experimental_useProviders as useProviders, experimental_ProviderIcon as ProviderIcon,
  useSdk } from "@get-bb/plugin-sdk/app";
import "./fleet.css";
import { ThemeEditor } from "./editor";
import { mountRail } from "./rail";

type Thread = ReturnType<typeof useFleet>["threads"][number];

function state(thread: Thread) {
  if (thread.hasPendingInteraction || thread.indicator === "waiting-for-input") return "Waiting for input";
  if (thread.runtimeStatus === "error") return "Failed";
  if (thread.runtimeStatus === "active") return "Running";
  if (thread.runtimeStatus !== "idle") return thread.runtimeStatus.replaceAll("-", " ");
  if (thread.indicator === "unread-success") return "Completed";
  if (thread.indicator === "unread-error") return "Failed";
  return "Idle";
}

const effects = ["Glow", "Glass", "Motion", "Cityscape", "Implants", "Rail icons"] as const;

function readEffects() {
  return Object.fromEntries(effects.map(name => {
    try { return [name, localStorage.getItem("nexus." + name) !== "off"]; }
    catch { return [name, true]; }
  }));
}

function useEffects() {
  const [enabled, setEnabled] = useState(readEffects);
  useEffect(() => {
    function sync() { setEnabled(readEffects()); }
    window.addEventListener("storage", sync);
    window.addEventListener("nexus-effects", sync);
    return () => {
      window.removeEventListener("storage", sync);
      window.removeEventListener("nexus-effects", sync);
    };
  }, []);
  function toggle(name: string) {
    const next = !enabled[name];
    try { localStorage.setItem("nexus." + name, next ? "on" : "off"); window.dispatchEvent(new Event("nexus-effects")); } catch { /* Session only. */ }
    setEnabled(previous => ({ ...previous, [name]: next }));
  }
  return { effects, enabled, toggle };
}

function useQuotas(hostIds: string) {
  const sdk = useSdk();
  type Report = Awaited<ReturnType<typeof sdk.system.usageLimits>>;
  const [reports, setReports] = useState<Record<string, Report>>({});
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      const pairs = await Promise.all((JSON.parse(hostIds) as string[]).map(async hostId => {
        try {
          return [hostId, await sdk.system.usageLimits({ hostId, signal: controller.signal })];
        } catch { return [hostId, {}]; }
      }));
      if (controller.signal.aborted) return;
      setReports(Object.fromEntries(pairs));
      timer = setTimeout(refresh, 60000);
    }
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [sdk, hostIds]);
  return reports;
}

// Decorative implant schematics stay outside the navigation and tab order.
function ImplantStrip() {
  return <div className="nexus-implants" aria-hidden="true">
    <svg viewBox="0 0 48 48"><path d="M4 23 14 12h20l10 11-10 12H14ZM8 23h6m20 0h6M16 9l4-4h10"/><circle cx="24" cy="23" r="8"/><circle cx="24" cy="23" r="3"/></svg>
    <svg viewBox="0 0 48 48"><path d="m19 5 10 2-1 7-10-2Zm-2 12 11 2-2 7-11-3Zm-3 12 11 2-1 7-11-3ZM28 10l8 3 4 5m-13 5 8 3 3 5m-14 3 8 4 2 5M18 10l-7 2-5 5m10 3-7 3-4 5m9 4-6 3-3 5"/></svg>
    <svg viewBox="0 0 48 48"><path d="m10 32 4-17 3 1-1 9 2 1 4-19 4 1-3 18 2 1 5-18 4 1-4 18 2 1 4-13 4 2-4 17-9 8-11-3Zm4-4-5-7-4 2 5 12m6 5-1 5m11-3-1 4"/><circle cx="23" cy="34" r="3"/></svg>
  </div>;
}

function ThreadBanner() {
  const { enabled } = useEffects();
  if (!enabled.Cityscape && !enabled.Implants) return null;
  return <div className="nexus-thread-banner" data-city={enabled.Cityscape} data-glow={enabled.Glow}>
    {enabled.Implants && <ImplantStrip />}
    <a href="/plugins/nexus/fleet">Nexus fleet ↗</a>
  </div>;
}

function Fleet() {
  const { threads, projects, status } = useFleet();
  const { providers } = useProviders();
  const { effects, enabled, toggle } = useEffects();
  const visible = threads.filter(thread => !thread.isArchived && !thread.isHidden);
  const hosts = visible.flatMap(thread => thread.host ? [thread.host.id] : []);
  const reports = useQuotas(JSON.stringify([...new Set(hosts)].sort()));
  const groups = new Map<string, Thread[]>();
  for (const thread of visible) {
    if (!groups.has(thread.projectId)) groups.set(thread.projectId, []);
    groups.get(thread.projectId)!.push(thread);
  }
  return <main className="nexus" data-glow={enabled.Glow} data-glass={enabled.Glass} data-motion={enabled.Motion} data-city={enabled.Cityscape} data-implants={enabled.Implants}>
    <header>{enabled.Implants && <ImplantStrip />}<div><small>NEXUS</small><h1>Agent fleet</h1></div>
      <details><summary>Theme settings</summary><ThemeEditor />{effects.map(name =>
        <label key={name}><input type="checkbox" checked={enabled[name]} onChange={() => toggle(name)} /> {name}</label>)}</details>
    </header>
    {status !== "ready" && <p role="status">{status === "loading" ? "Loading fleet…" : "Fleet unavailable"}</p>}
    {status === "ready" && !groups.size && <p>No visible threads.</p>}
    {[...groups].map(([id, members]) => <section key={id}><h2>{projects.find(p => p.id === id)?.name ?? id} <span>{members.length}</span></h2>
      <div className="nexus-grid">{members.map(thread => {
        const provider = providers.find(p => p.id === thread.providerId);
        const label = state(thread);
        const report = thread.host && reports[thread.host.id]?.[thread.providerId];
        return <a key={thread.id} href={thread.href} data-status={label}>
          <div className="nexus-meta"><ProviderIcon providerKind="agent" provider={provider ?? { id: thread.providerId }} />
            {provider?.displayName ?? thread.providerId}</div>
          <strong>{thread.displayTitle}</strong><span className="nexus-state">{label}</span>
          {report?.status === "ok" && report.windows.map((w, index) =>
            <small key={index}>Provider quota · {w.label} · {w.usedPercent}% used</small>)}
        </a>;
      })}</div></section>)}
  </main>;
}

export default definePluginApp(app => {
  app.contentScripts.register({ id: "nexus-rail", mount: () => mountRail(() => readEffects()["Rail icons"]) });
  app.slots.experimental_threadHeaderRow({ id: "nexus-skyline", component: ThreadBanner });
  app.slots.navPanel({ id: "fleet", title: "Nexus fleet", icon: "Radar", path: "fleet", component: Fleet });
});
