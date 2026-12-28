import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  MAX_HISTORY_RUNS,
  buildBrainServeArgs,
  buildClientArgs,
  buildExecutionEnv,
  classifyExitStatus,
  classifyProcessArgs,
  clearRunHistory,
  createRunLogFile,
  ensureOwnerToken,
  formatBytes,
  formatCodeBlock,
  formatRelativeTime,
  getExitMetadataPath,
  inferWaylandCapture,
  launchTaskDetached,
  launchTaskInteractive,
  readRunLog,
  listJsonlRunFiles,
  loadFreefallConfig,
  loadRunHistory,
  parseEnvFile,
  parseProcNetTcpListeningPorts,
  readLogTail,
  upsertRunRecord,
  validateTaskInput,
  type RunRecord,
} from "./freefall";

describe("parseEnvFile", () => {
  it("parses comments, export prefixes, quotes, and inline comments", () => {
    const content = [
      "# Freefall config",
      "FREEFALL_PROVIDER=openai:gpt-5",
      'export FREEFALL_DECIDER="anthropic:claude-sonnet"',
      "FREEFALL_STT='whisper:turbo'",
      "FREEFALL_WAYLAND_CAPTURE=portal # COSMIC desktop",
      "INVALID-KEY=ignored",
      "   ",
    ].join("\n");

    expect(parseEnvFile(content)).toEqual({
      FREEFALL_PROVIDER: "openai:gpt-5",
      FREEFALL_DECIDER: "anthropic:claude-sonnet",
      FREEFALL_STT: "whisper:turbo",
      FREEFALL_WAYLAND_CAPTURE: "portal",
    });
  });
});

describe("inferWaylandCapture", () => {
  it("respects explicit value over desktop detection", () => {
    expect(inferWaylandCapture("wlr", "COSMIC")).toBe("wlr");
  });

  it("chooses portal for COSMIC, GNOME, and KDE", () => {
    expect(inferWaylandCapture(undefined, "COSMIC")).toBe("portal");
    expect(inferWaylandCapture(undefined, "ubuntu:GNOME")).toBe("portal");
    expect(inferWaylandCapture(undefined, "KDE")).toBe("portal");
  });

  it("defaults to wlr for wlroots desktops or unset desktop", () => {
    expect(inferWaylandCapture(undefined, "sway")).toBe("wlr");
    expect(inferWaylandCapture(undefined, undefined)).toBe("wlr");
  });
});

describe("validateTaskInput", () => {
  it("rejects empty task", () => {
    const res = validateTaskInput({
      task: "   ",
      mode: "drive",
      maxWidth: "1280",
      seconds: "240",
    });
    expect(res).toEqual({
      ok: false,
      field: "task",
      message: "Enter a task instruction for Freefall.",
    });
  });

  it("requires target window in background mode", () => {
    const missing = validateTaskInput({
      task: "Click Save",
      mode: "background",
      privateTarget: "  ",
      maxWidth: "1280",
      seconds: "240",
    });
    expect(missing.ok).toBe(false);
    if (!missing.ok) {
      expect(missing.field).toBe("privateTarget");
    }

    const valid = validateTaskInput({
      task: "Click Save",
      mode: "background",
      privateTarget: "Firefox",
      maxWidth: "1920",
      seconds: "120",
    });
    expect(valid).toEqual({
      ok: true,
      task: "Click Save",
      mode: "background",
      privateTarget: "Firefox",
      maxWidth: 1920,
      seconds: 120,
    });
  });

  it("validates seconds and maxWidth bounds", () => {
    const badSeconds = validateTaskInput({
      task: "Check status",
      mode: "dry-run",
      maxWidth: "1280",
      seconds: "5",
    });
    expect(badSeconds.ok).toBe(false);
    if (!badSeconds.ok) {
      expect(badSeconds.field).toBe("seconds");
    }

    const badWidth = validateTaskInput({
      task: "Check status",
      mode: "guide",
      maxWidth: "100",
      seconds: "180",
    });
    expect(badWidth.ok).toBe(false);
    if (!badWidth.ok) {
      expect(badWidth.field).toBe("maxWidth");
    }
  });
});

describe("CLI argument builders", () => {
  it("builds brain serve arguments with optional provider and decider", () => {
    const cfg = loadFreefallConfig({
      homeDir: "/nonexistent-freefall-test-home",
      processEnv: {
        FREEFALL_PORT: "18765",
        FREEFALL_PROVIDER: "chatgpt:gpt-5.4",
        FREEFALL_DECIDER: "ollama:qwen3",
      },
    });

    expect(buildBrainServeArgs(cfg)).toEqual([
      "serve",
      "--host",
      "127.0.0.1",
      "--port",
      "18765",
      "--provider",
      "chatgpt:gpt-5.4",
      "--decider",
      "ollama:qwen3",
    ]);
  });

  it("builds freefall-linux arguments with and without --private", () => {
    expect(
      buildClientArgs({
        brainUrl: "ws://127.0.0.1:18765/v1/session",
        task: "Open terminal",
        mode: "drive",
        maxWidth: 1280,
        seconds: 240,
      }),
    ).toEqual([
      "--brain",
      "ws://127.0.0.1:18765/v1/session",
      "--mode",
      "drive",
      "--yes",
      "--max-width",
      "1280",
      "--seconds",
      "240",
      "--text",
      "Open terminal",
    ]);

    expect(
      buildClientArgs({
        brainUrl: "ws://127.0.0.1:18765/v1/session",
        task: "Click refresh",
        mode: "background",
        privateTarget: "pid:4242",
        maxWidth: 960,
        seconds: 90,
      }),
    ).toContain("--private");
  });
});

describe("proc parsing and process classification", () => {
  it("extracts only listening (0A) ports from /proc/net/tcp", () => {
    const sample = [
      "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode",
      "   0: 0100007F:494D 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 12345",
      "   1: 0100007F:1F90 0100007F:D431 01 00000000:00000000 00:00000000 00000000  1000        0 12346",
      "   2: 00000000:223D 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 12347",
    ].join("\n");

    const ports = parseProcNetTcpListeningPorts(sample);
    expect(ports.has(18765)).toBe(true); // 0x494D
    expect(ports.has(8765)).toBe(true); // 0x223D
    expect(ports.has(8080)).toBe(false); // 0x1F90 is state 01 (ESTABLISHED)
  });

  it("classifies brain, active agent, stop command, and voice talk processes", () => {
    expect(
      classifyProcessArgs(
        ["/home/u/tech/freefall/.venv/bin/python", "/home/u/.local/bin/freefall", "serve", "--host", "127.0.0.1", "--port", "18765"],
        18765,
      ),
    ).toBe("brain");

    expect(
      classifyProcessArgs(["/home/u/.local/bin/freefall", "serve", "--port=19000"], 18765),
    ).toBeNull();

    expect(
      classifyProcessArgs(["/home/u/.local/bin/freefall-linux", "--mode", "drive", "--text", "hi"], 18765),
    ).toBe("agent");

    expect(classifyProcessArgs(["/home/u/.local/bin/freefall-linux", "stop"], 18765)).toBeNull();

    expect(
      classifyProcessArgs(["/usr/bin/python3", "/home/u/.local/bin/freefall-talk", "--toggle"], 18765),
    ).toBe("talk");
  });
});

describe("config, owner token, history, and logs on disk", () => {
  let tmpHome: string;

  beforeEach(() => {
    tmpHome = fs.mkdtempSync(path.join(os.tmpdir(), "freefall-vicinae-test-"));
  });

  afterEach(() => {
    fs.rmSync(tmpHome, { recursive: true, force: true });
  });

  it("keeps the complete run log beyond the preview byte and line limits", () => {
    const file = path.join(tmpHome, "run.log");
    const content = "start\n" + "output\n".repeat(10000) + "end\n";
    fs.writeFileSync(file, content);
    expect(readLogTail(file).truncated).toBe(true);
    expect(readRunLog(file)).toBe(content);
  });

  it.each(["drive", "background", "dry-run", "guide"] as const)(
    "launches %s against a warm listener with an isolated client and records output",
    async (mode) => {
      const listener = net.createServer();
      await new Promise<void>((resolve, reject) => {
        listener.once("error", reject);
        listener.listen(0, "127.0.0.1", resolve);
      });
      try {
        const { port } = listener.address() as net.AddressInfo;
        const bin = path.join(tmpHome, ".local/bin");
        fs.mkdirSync(bin, { recursive: true });
        fs.symlinkSync("/bin/date", path.join(bin, "date"));
        fs.writeFileSync(path.join(bin, "freefall-linux"), [
          "#!/bin/sh",
          'printf "%s\\n" "$FREEFALL_OWNER_BRAIN" "$FREEFALL_OWNER_TOKEN" "$@"',
          "echo diagnostic >&2",
        ].join("\n"), { mode: 0o700 });
        const options = {
          homeDir: tmpHome,
          processEnv: { PATH: bin, FREEFALL_PORT: String(port) },
          logDir: tmpHome,
        };
        const token = ensureOwnerToken(options);
        const input = { task: "inspect a window", mode, privateTarget: "pid:123", maxWidth: 1280, seconds: 240 };
        if (mode === "drive" || mode === "background") {
          await expect(launchTaskInteractive(input, {}, options)).rejects.toThrow("detached");
          await launchTaskDetached(input, options);
        } else {
          const handle = await launchTaskInteractive(input, {}, options);
          await handle.done;
        }
        await vi.waitFor(() => {
          expect(loadRunHistory(options)[0]).toMatchObject({ mode, status: "succeeded", exitCode: 0 });
        });
        const [run] = loadRunHistory(options);
        const url = `ws://127.0.0.1:${port}/v1/session`;
        expect(readRunLog(run.logPath)).toContain([
          url, token, "--brain", url, "--mode", mode, "--yes", "--max-width", "1280",
          "--seconds", "240", "--private", "pid:123", "--text", input.task,
        ].join("\n"));
        expect(readRunLog(run.logPath)).toContain("diagnostic");
      } finally {
        listener.close();
      }
    },
  );

  it("creates and reuses owner-token with 0600 permissions and builds execution env", () => {
    const cfgDir = path.join(tmpHome, ".config", "freefall");
    fs.mkdirSync(cfgDir, { recursive: true });
    fs.writeFileSync(
      path.join(cfgDir, "env"),
      "FREEFALL_PROVIDER=openai:gpt-5\nFREEFALL_PORT=18765\nFREEFALL_STT=whisper:turbo\n",
      "utf8",
    );

    const token1 = ensureOwnerToken({ homeDir: tmpHome });
    const token2 = ensureOwnerToken({ homeDir: tmpHome });
    expect(token1).toHaveLength(64);
    expect(token2).toBe(token1);

    const mode = fs.statSync(path.join(cfgDir, "owner-token")).mode & 0o777;
    expect(mode).toBe(0o600);

    const cfg = loadFreefallConfig({
      homeDir: tmpHome,
      processEnv: { XDG_CURRENT_DESKTOP: "COSMIC", PATH: "/usr/bin" },
    });
    expect(cfg.envFileExists).toBe(true);
    expect(cfg.provider).toBe("openai:gpt-5");
    expect(cfg.waylandCapture).toBe("portal");

    const env = buildExecutionEnv(cfg, {
      homeDir: tmpHome,
      processEnv: { PATH: "/usr/bin" },
    });
    expect(env.FREEFALL_OWNER_TOKEN).toBe(token1);
    expect(env.FREEFALL_OWNER_BRAIN).toBe("ws://127.0.0.1:18765/v1/session");
    expect(env.FREEFALL_WAYLAND_CAPTURE).toBe("portal");
    expect(env.PATH).toContain(path.join(tmpHome, ".local", "bin"));
  });

  it("persists history with 0600 permissions, caps length, and reconciles completed detached runs", () => {
    const historyPath = path.join(tmpHome, ".freefall", "vicinae-runs.json");
    const logDir = path.join(tmpHome, "logs");

    for (let i = 0; i < MAX_HISTORY_RUNS + 5; i += 1) {
      const logPath = createRunLogFile(
        `run-${i}`,
        { task: `Task ${i}`, mode: "dry-run", maxWidth: 1280, seconds: 60 },
        logDir,
      );
      const record: RunRecord = {
        id: `run-${i}`,
        createdAt: new Date(Date.now() + i * 1000).toISOString(),
        task: `Task ${i}`,
        mode: "dry-run",
        maxWidth: 1280,
        seconds: 60,
        status: i === MAX_HISTORY_RUNS + 4 ? "running" : "succeeded",
        exitCode: i === MAX_HISTORY_RUNS + 4 ? undefined : 0,
        pid: 999999,
        logPath,
      };
      upsertRunRecord(record, { historyPath });
      if (i === MAX_HISTORY_RUNS + 4) {
        fs.writeFileSync(
          getExitMetadataPath(logPath),
          JSON.stringify({ exitCode: 0, finishedAt: "2026-12-26T06:00:00Z" }),
          "utf8",
        );
      }
    }

    const loaded = loadRunHistory({ historyPath, checkLiveness: () => false });
    expect(loaded).toHaveLength(MAX_HISTORY_RUNS);
    expect(loaded[0].id).toBe(`run-${MAX_HISTORY_RUNS + 4}`);
    expect(loaded[0].status).toBe("succeeded");
    expect(loaded[0].exitCode).toBe(0);
    expect(fs.statSync(historyPath).mode & 0o777).toBe(0o600);

    clearRunHistory({ historyPath });
    expect(loadRunHistory({ historyPath })).toEqual([]);
  });

  it("reads log tails and discovers JSONL run files", () => {
    const logPath = path.join(tmpHome, "sample.log");
    fs.writeFileSync(logPath, "line1\nline2\nline3\nline4", "utf8");
    const tail = readLogTail(logPath, 2);
    expect(tail.exists).toBe(true);
    expect(tail.truncated).toBe(true);
    expect(tail.content).toBe("line3\nline4");

    const runsDir = path.join(tmpHome, ".freefall", "runs");
    fs.mkdirSync(runsDir, { recursive: true });
    fs.writeFileSync(path.join(runsDir, "2026-run.jsonl"), '{"step":1}\n', "utf8");
    fs.writeFileSync(path.join(runsDir, "notes.txt"), "ignore me", "utf8");

    const jsonlFiles = listJsonlRunFiles({ homeDir: tmpHome });
    expect(jsonlFiles).toHaveLength(1);
    expect(jsonlFiles[0].name).toBe("2026-run.jsonl");
  });
});

describe("formatting and exit status helpers", () => {
  it("classifies exit codes and signals", () => {
    expect(classifyExitStatus(0)).toBe("succeeded");
    expect(classifyExitStatus(138)).toBe("stopped");
    expect(classifyExitStatus(143)).toBe("stopped");
    expect(classifyExitStatus(null, "SIGUSR1")).toBe("stopped");
    expect(classifyExitStatus(1)).toBe("failed");
  });

  it("formats relative times, byte sizes, and code blocks", () => {
    const now = Date.parse("2026-12-26T10:00:00Z");
    expect(formatRelativeTime("2026-12-26T09:59:30Z", now)).toBe("30s ago");
    expect(formatRelativeTime("2026-12-26T09:45:00Z", now)).toBe("15m ago");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatCodeBlock("hello ```world```")).toBe("```text\nhello '''world'''\n```");
    expect(formatCodeBlock("   ", "No output")).toBe("_No output_");
  });
});
