// BB 0.51 exposes contribution ids on rail wrappers. Home and More are
// direct siblings. Match their glyphs so localization and reordering work.
const rail = "div:has(> [data-nav-rail-item])";
const entry = (id: string) => `[data-nav-rail-item="${id}"] > button`;
const artwork = [
  [`${rail} > button:has(> [data-icon="Home"])`, "M2 12 12 3l10 9-3 1v7h-5v-6h-4v6H5v-7Z", "M4 8l5-5m7 1 4 4"],
  [entry("__bb__/search-threads"), "M2 10l5-6h8l5 6-5 6H7ZM16 16l5 5", "M14 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0"],
  [entry("__bb__/extensions"), "M6 8h12v7l-4 4h-4l-4-4ZM9 8V3m6 5V3m-3 16v3", "M9 12h6m-5 3h4"],
  [entry("__bb__/skills"), "m13 2-9 12h7l-1 8 10-13h-7Z", "M3 8l4-5m11 17 4-5"],
  [entry("__bb__/automations"), "M3 11V8l4-4h11m-3-3 4 3-4 4m6 5v3l-4 4H6m3 3-4-3 4-4", "m10 12 2-2 2 2-2 2Z"],
  [entry("jira-dc/jira-dc"), "M3 5l2 2 3-4m-5 10 2 2 3-4m-5 10 2 2 3-4", "M11 5h10m-10 8h8m-8 8h6"],
  [entry("nexus-usage/usage"), "M3 3v18h18M7 17v-4m5 4V9m5 8V5", "m5 9 5-5 4 1 5-4"],
  [entry("nexus/fleet"), "m12 2 9 5v10l-9 5-9-5V7Zm0 4 5 8-5-2-5 2Z", "M3 7l4 2m10 0 4-2m-9 9v6"],
  [`${rail} > button:has(> [data-icon="MoreHorizontal"])`, "m2 12 2-2 2 2-2 2Zm8 0 2-2 2 2-2 2Zm8 0 2-2 2 2-2 2Z", "M4 6h16M8 18h8"],
];

export function mountRail(readEnabled: () => boolean) {
  const style = document.createElement("style");
  style.textContent = artwork.map(([button, outline, detail]) => {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="#65deed" stroke-width="1.7" d="${outline}"/><path stroke="#c09eff" stroke-width="1.6" d="${detail}"/></svg>`;
    const icon = `${button} > svg[data-icon-root]`;
    return `${icon} { background: #101a2d url("data:image/svg+xml,${encodeURIComponent(svg)}") center / 90% no-repeat; border-radius: 3px; }
      ${icon} > * { visibility: hidden; }`;
  }).join("\n");
  document.head.append(style);
  function sync() { style.disabled = !readEnabled(); }
  sync();
  window.addEventListener("storage", sync);
  window.addEventListener("nexus-effects", sync);
  return () => {
    window.removeEventListener("storage", sync);
    window.removeEventListener("nexus-effects", sync);
    style.remove();
  };
}
