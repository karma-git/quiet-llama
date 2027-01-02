import { useState } from "react";
import { useRpc, useSdk } from "@get-bb/plugin-sdk/app";
import type { rpcContract } from "./server";

export function ThemeEditor() {
  const rpc = useRpc<typeof rpcContract>();
  const sdk = useSdk();
  const [name, setName] = useState("");
  const [accent, setAccent] = useState("#5de0ed");
  const [canvas, setCanvas] = useState("#080f1c");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  return <form onSubmit={async event => {
    event.preventDefault();
    setBusy(true);
    try {
      const id = await rpc.call("savePalette", { name, accent, canvas });
      await sdk.theme.set(id);
      setMessage(`Applied ${id}`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not apply palette"); }
    finally { setBusy(false); }
  }}>
    <label>Palette name <input required pattern="[a-z][a-z0-9\-]{0,47}" value={name} onChange={e => setName(e.target.value)} /></label>
    <label>Dark accent <input type="color" value={accent} onChange={e => setAccent(e.target.value)} /></label>
    <label>Dark background <input type="color" value={canvas} onChange={e => setCanvas(e.target.value)} /></label>
    <button disabled={busy}>Save and apply palette</button><p role="status">{message}</p>
  </form>;
}
