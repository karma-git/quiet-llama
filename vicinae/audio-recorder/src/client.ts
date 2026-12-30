import { execFile } from "node:child_process";
import { join } from "node:path";
import { promisify } from "node:util";

type Source = { name: string; label: string };
export type Recording = { id: string; path: string; timestamp: string; duration: number };

export interface Dashboard {
  sources: Source[];
  default: string;
  inputError?: string;
  warning?: string;
  session: { id: string; source: Source; elapsed: number } | null;
  files: Recording[];
}

const run = promisify(execFile);

export function recorder(assets: string) {
  async function invoke<T>(...args: string[]): Promise<T> {
    try {
      const { stdout } = await run("python3", [join(assets, "recorder.py"), ...args], {
        maxBuffer: 8 * 1024 * 1024,
      });
      return JSON.parse(stdout);
    } catch (error) {
      const { code, stderr } = error as { code?: string; stderr?: string };
      if (code === "ENOENT") throw new Error("Install Python 3.9+ on PATH.");
      if (stderr?.trim()) throw new Error(stderr.trim());
      throw error;
    }
  }

  return {
    dashboard: () => invoke<Dashboard>("dashboard"),
    start: (name: string) => invoke("start", ...(name ? ["--source=" + name] : [])),
    stop: (id: string) => invoke<Recording>("stop", "--id", id),
    show: (id: string) => invoke<Recording>("show", id),
    delete: (id: string) => invoke("delete", id, "--confirm"),
    transcribe: (id: string) => invoke<{ text: string }>("transcribe", id),
  };
}

export function duration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const parts = [Math.floor(seconds / 60) % 60, Math.floor(seconds) % 60];
  if (hours) parts.unshift(hours);
  return parts.map((value) => String(value).padStart(2, "0")).join(":");
}

// Keep dictated Markdown (including remote images) inert in the Detail view.
export function transcriptBlock(text: string) {
  const ticks = text.match(/`+/g) ?? [];
  const fence = "`".repeat(ticks.reduce((n, s) => Math.max(n, s.length + 1), 3));
  return fence + "\n" + text + "\n" + fence;
}
