import { definePluginApp } from "@get-bb/plugin-sdk/app";
import { ThreadStats, Usage } from "./usage";
import "./usage.css";

export default definePluginApp(app => {
  app.slots.navPanel({ id: "usage", title: "Usage", icon: "ChartColumn", path: "usage", component: Usage });
  app.slots.experimental_threadHeaderRow({ id: "stats", component: ({ threadId }) =>
    <ThreadStats key={threadId} threadId={threadId} /> });
  app.contentScripts.register({ id: "legacy-usage-link", mount() {
    if (location.pathname === "/plugins/nexus/usage") location.replace("/plugins/nexus-usage/usage" + location.search + location.hash);
  } });
});
