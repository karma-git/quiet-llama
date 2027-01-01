import { execFile, spawn, type ChildProcess } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";

export type FreefallMode = "drive" | "dry-run" | "background" | "guide";

export interface FreefallConfig {
  port: number;
  provider?: string;
  decider?: string;
  stt?: string;
  waylandCapture: string;
  maxTurns: string;
  maxSeconds: string;
  envFileExists: boolean;
  envFilePath: string;
  ownerTokenPath: string;
  brainUrl: string;
  brainLogPath: string;
  talkLogPath: string;
  rawEnv: Record<string, string>;
}

export interface ProcessInfo {
  pid: number;
  command: string;
  args: string[];
}

export interface FreefallBinaries {
  freefall: string | null;
  freefallLinux: string | null;
  freefallDrive: string | null;
  freefallTalk: string | null;
}

export interface FreefallStatus {
  config: FreefallConfig;
  brainListening: boolean;
  brainProcesses: ProcessInfo[];
  activeAgents: ProcessInfo[];
  activeTalkProcesses: ProcessInfo[];
  binaries: FreefallBinaries;
  checkedAt: string;
}

export type RunStatus = "running" | "succeeded" | "failed" | "stopped";

export interface RunRecord {
  id: string;
  createdAt: string;
  finishedAt?: string;
  task: string;
  mode: FreefallMode;
  privateTarget?: string;
  maxWidth: number;
  seconds: number;
  status: RunStatus;
  exitCode?: number | null;
  pid?: number;
  logPath: string;
}

export interface TaskInput {
  task: string;
  mode: FreefallMode;
  privateTarget?: string;
  maxWidth: string | number;
  seconds: string | number;
}

export type TaskValidationResult =
  | {
      ok: true;
      task: string;
      mode: FreefallMode;
      privateTarget?: string;
      maxWidth: number;
      seconds: number;
    }
  | {
      ok: false;
      field: "task" | "privateTarget" | "maxWidth" | "seconds";
      message: string;
    };

export interface LogTailResult {
  exists: boolean;
  path: string;
  content: string;
  sizeBytes: number;
  mtimeMs?: number;
  truncated: boolean;
}

export interface JsonlRunFile {
  name: string;
  path: string;
  sizeBytes: number;
  mtimeMs: number;
}

export interface CommandResult {
  ok: boolean;
  exitCode: number | null;
  output: string;
}

export interface BrainStartResult {
  started: boolean;
  alreadyRunning: boolean;
  port: number;
  logPath: string;
}

export interface InteractiveRunHandle {
  record: RunRecord;
  child: ChildProcess;
  done: Promise<RunRecord>;
  stop: () => void;
}

export const DEFAULT_PORT = 18765;
export const DEFAULT_MAX_WIDTH = 1280;
export const DEFAULT_SECONDS = 240;
export const DEFAULT_MAX_TURNS = "20";
export const DEFAULT_MAX_SECONDS = "300";
export const MAX_HISTORY_RUNS = 30;
export const RUNS_LOG_DIR = "/tmp/freefall-vicinae-runs";
export const TALK_LOG_PATH = "/tmp/freefall-talk.log";

export function getHomeDir(homeDir?: string): string {
  return homeDir ?? os.homedir();
}

export function getConfigDir(homeDir?: string): string {
  return path.join(getHomeDir(homeDir), ".config", "freefall");
}

export function getStateDir(homeDir?: string): string {
  return path.join(getHomeDir(homeDir), ".freefall");
}

export function getHistoryPath(homeDir?: string): string {
  return path.join(getStateDir(homeDir), "vicinae-runs.json");
}

export function getBrainLogPath(port: number): string {
  return `/tmp/freefall-drive-brain-${port}.log`;
}

export function getExitMetadataPath(logPath: string): string {
  return `${logPath}.exit.json`;
}

/**
 * Parse a shell-compatible KEY=VALUE env file (like ~/.config/freefall/env).
 * Supports blank lines, # comments, optional `export ` prefix, and single/double quotes.
 */
export function parseEnvFile(content: string): Record<string, string> {
  const result: Record<string, string> = {};
  for (const rawLine of content.split(/\r?\n/)) {
    let line = rawLine.trim();
    if (!line || line.startsWith("#")) {
      continue;
    }
    if (line.startsWith("export ")) {
      line = line.slice("export ".length).trim();
    }
    const eqIndex = line.indexOf("=");
    if (eqIndex <= 0) {
      continue;
    }
    const key = line.slice(0, eqIndex).trim();
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(key)) {
      continue;
    }
    let value = line.slice(eqIndex + 1).trim();
    if (value.startsWith('"') && value.endsWith('"') && value.length >= 2) {
      value = value
        .slice(1, -1)
        .replace(/\\n/g, "\n")
        .replace(/\\"/g, '"')
        .replace(/\\\\/g, "\\");
    } else if (value.startsWith("'") && value.endsWith("'") && value.length >= 2) {
      value = value.slice(1, -1);
    } else {
      const commentMatch = value.match(/\s+#.*$/);
      if (commentMatch && commentMatch.index !== undefined) {
        value = value.slice(0, commentMatch.index).trim();
      }
    }
    result[key] = value;
  }
  return result;
}

export function inferWaylandCapture(
  explicitCapture: string | undefined,
  xdgCurrentDesktop: string | undefined,
): string {
  if (explicitCapture && explicitCapture.trim()) {
    return explicitCapture.trim();
  }
  const desktop = (xdgCurrentDesktop ?? "").toUpperCase();
  if (desktop.includes("COSMIC") || desktop.includes("GNOME") || desktop.includes("KDE")) {
    return "portal";
  }
  return "wlr";
}

export function loadFreefallConfig(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): FreefallConfig {
  const homeDir = getHomeDir(options?.homeDir);
  const processEnv = options?.processEnv ?? process.env;
  const cfgDir = getConfigDir(homeDir);
  const envFilePath = path.join(cfgDir, "env");
  const ownerTokenPath = path.join(cfgDir, "owner-token");

  let rawEnv: Record<string, string> = {};
  let envFileExists = false;
  if (fs.existsSync(envFilePath)) {
    envFileExists = true;
    try {
      rawEnv = parseEnvFile(fs.readFileSync(envFilePath, "utf8"));
    } catch {
      rawEnv = {};
    }
  }

  const pick = (key: string): string | undefined => {
    const fromFile = rawEnv[key];
    if (fromFile !== undefined && fromFile !== "") {
      return fromFile;
    }
    const fromProc = processEnv[key];
    return fromProc !== undefined && fromProc !== "" ? fromProc : undefined;
  };

  const parsedPort = Number.parseInt(pick("FREEFALL_PORT") ?? "", 10);
  const port = Number.isInteger(parsedPort) && parsedPort > 0 && parsedPort <= 65535 ? parsedPort : DEFAULT_PORT;

  return {
    port,
    provider: pick("FREEFALL_PROVIDER"),
    decider: pick("FREEFALL_DECIDER"),
    stt: pick("FREEFALL_STT"),
    waylandCapture: inferWaylandCapture(pick("FREEFALL_WAYLAND_CAPTURE"), processEnv.XDG_CURRENT_DESKTOP),
    maxTurns: pick("FREEFALL_MAX_TURNS") ?? DEFAULT_MAX_TURNS,
    maxSeconds: pick("FREEFALL_MAX_SECONDS") ?? DEFAULT_MAX_SECONDS,
    envFileExists,
    envFilePath,
    ownerTokenPath,
    brainUrl: `ws://127.0.0.1:${port}/v1/session`,
    brainLogPath: getBrainLogPath(port),
    talkLogPath: TALK_LOG_PATH,
    rawEnv,
  };
}

export function ensureOwnerToken(options?: { homeDir?: string }): string {
  const cfgDir = getConfigDir(options?.homeDir);
  const tokenPath = path.join(cfgDir, "owner-token");
  fs.mkdirSync(cfgDir, { recursive: true, mode: 0o700 });
  try {
    fs.chmodSync(cfgDir, 0o700);
  } catch {
    // Ignore if chmod fails on a virtual filesystem.
  }

  if (fs.existsSync(tokenPath)) {
    const existing = fs.readFileSync(tokenPath, "utf8").trim();
    if (existing.length > 0) {
      return existing;
    }
  }

  const token = crypto.randomBytes(32).toString("hex");
  fs.writeFileSync(tokenPath, `${token}\n`, { encoding: "utf8", mode: 0o600 });
  try {
    fs.chmodSync(tokenPath, 0o600);
  } catch {
    // Ignore if chmod fails on a virtual filesystem.
  }
  return token;
}

export function buildExecutionEnv(
  config: FreefallConfig,
  options?: {
    homeDir?: string;
    processEnv?: NodeJS.ProcessEnv;
    ownerToken?: string;
  },
): NodeJS.ProcessEnv {
  const homeDir = getHomeDir(options?.homeDir);
  const baseEnv = options?.processEnv ?? process.env;
  const localBin = path.join(homeDir, ".local", "bin");
  const currentPath = baseEnv.PATH ?? "/usr/local/bin:/usr/bin:/bin";
  const pathParts = currentPath.split(path.delimiter).filter(Boolean);
  const mergedPath = pathParts.includes(localBin) ? currentPath : `${localBin}${path.delimiter}${currentPath}`;

  const ownerToken = options?.ownerToken ?? ensureOwnerToken({ homeDir });

  return {
    ...baseEnv,
    ...config.rawEnv,
    PATH: mergedPath,
    FREEFALL_PORT: String(config.port),
    FREEFALL_OWNER_TOKEN: ownerToken,
    FREEFALL_OWNER_BRAIN: config.brainUrl,
    FREEFALL_MAX_TURNS: config.maxTurns,
    FREEFALL_MAX_SECONDS: config.maxSeconds,
    FREEFALL_WAYLAND_CAPTURE: config.waylandCapture,
  };
}

export function resolveBinary(
  name: string,
  options?: { homeDir?: string; processEnv?: NodeJS.ProcessEnv },
): string | null {
  const homeDir = getHomeDir(options?.homeDir);
  const envPath = (options?.processEnv ?? process.env).PATH ?? "";
  const candidates = [
    path.join(homeDir, ".local", "bin", name),
    ...envPath
      .split(path.delimiter)
      .filter(Boolean)
      .map((dir) => path.join(dir, name)),
  ];

  const seen = new Set<string>();
  for (const candidate of candidates) {
    if (seen.has(candidate)) {
      continue;
    }
    seen.add(candidate);
    try {
      fs.accessSync(candidate, fs.constants.X_OK);
      return candidate;
    } catch {
      // Not present or not executable.
    }
  }
  return null;
}

export function discoverBinaries(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): FreefallBinaries {
  return {
    freefall: resolveBinary("freefall", options),
    freefallLinux: resolveBinary("freefall-linux", options),
    freefallDrive: resolveBinary("freefall-drive", options),
    freefallTalk: resolveBinary("freefall-talk", options),
  };
}

/**
 * Parse Linux /proc/net/tcp or /proc/net/tcp6 content and return all listening TCP ports.
 */
export function parseProcNetTcpListeningPorts(content: string): Set<number> {
  const ports = new Set<number>();
  const lines = content.split(/\r?\n/);
  for (let i = 1; i < lines.length; i += 1) {
    const trimmed = lines[i].trim();
    if (!trimmed) {
      continue;
    }
    const cols = trimmed.split(/\s+/);
    if (cols.length < 4) {
      continue;
    }
    // State 0A is TCP_LISTEN
    if (cols[3].toUpperCase() !== "0A") {
      continue;
    }
    const localAddr = cols[1];
    const colonIdx = localAddr.lastIndexOf(":");
    if (colonIdx === -1) {
      continue;
    }
    const portHex = localAddr.slice(colonIdx + 1);
    const port = Number.parseInt(portHex, 16);
    if (Number.isInteger(port) && port > 0 && port <= 65535) {
      ports.add(port);
    }
  }
  return ports;
}

export async function isPortListening(port: number): Promise<boolean> {
  let readProc = false;
  for (const procPath of ["/proc/net/tcp", "/proc/net/tcp6"]) {
    try {
      const content = fs.readFileSync(procPath, "utf8");
      readProc = true;
      if (parseProcNetTcpListeningPorts(content).has(port)) {
        return true;
      }
    } catch {
      // Ignore if unavailable.
    }
  }
  if (readProc) {
    return false;
  }

  return new Promise<boolean>((resolve) => {
    const socket = net.createConnection({ host: "127.0.0.1", port });
    let settled = false;
    const finish = (value: boolean) => {
      if (settled) {
        return;
      }
      settled = true;
      socket.destroy();
      resolve(value);
    };
    socket.setTimeout(250);
    socket.once("connect", () => finish(true));
    socket.once("timeout", () => finish(false));
    socket.once("error", () => finish(false));
  });
}

export type ProcessKind = "brain" | "agent" | "talk";

export function classifyProcessArgs(args: string[], port: number): ProcessKind | null {
  if (args.length === 0) {
    return null;
  }
  const arg0 = path.basename(args[0]);
  const arg1 = args[1] ? path.basename(args[1]) : "";

  if (arg0 === "freefall-linux") {
    if (args.slice(1).includes("stop")) {
      return null;
    }
    return "agent";
  }

  if (arg0 === "freefall-talk" || arg0 === "freefall-talk.py" || arg1 === "freefall-talk" || arg1 === "freefall-talk.py") {
    return "talk";
  }

  const isFreefallCli = arg0 === "freefall" || arg1 === "freefall";
  if (isFreefallCli && args.includes("serve")) {
    const portIdx = args.indexOf("--port");
    if (portIdx !== -1 && args[portIdx + 1]) {
      const parsed = Number.parseInt(args[portIdx + 1], 10);
      return parsed === port ? "brain" : null;
    }
    const inlinePort = args.find((arg) => arg.startsWith("--port="));
    if (inlinePort) {
      const parsed = Number.parseInt(inlinePort.slice("--port=".length), 10);
      return parsed === port ? "brain" : null;
    }
    return port === 8765 ? "brain" : null;
  }

  return null;
}

export function scanFreefallProcesses(port: number): {
  brainProcesses: ProcessInfo[];
  activeAgents: ProcessInfo[];
  activeTalkProcesses: ProcessInfo[];
} {
  const brainProcesses: ProcessInfo[] = [];
  const activeAgents: ProcessInfo[] = [];
  const activeTalkProcesses: ProcessInfo[] = [];

  let entries: string[];
  try {
    entries = fs.readdirSync("/proc");
  } catch {
    return { brainProcesses, activeAgents, activeTalkProcesses };
  }

  for (const entry of entries) {
    if (!/^\d+$/.test(entry)) {
      continue;
    }
    const pid = Number.parseInt(entry, 10);
    if (pid === process.pid) {
      continue;
    }
    try {
      const raw = fs.readFileSync(`/proc/${entry}/cmdline`, "utf8");
      if (!raw) {
        continue;
      }
      const args = raw.split("\0").filter((part) => part.length > 0);
      const kind = classifyProcessArgs(args, port);
      if (!kind) {
        continue;
      }
      const info: ProcessInfo = {
        pid,
        command: args.join(" "),
        args,
      };
      if (kind === "brain") {
        brainProcesses.push(info);
      } else if (kind === "agent") {
        activeAgents.push(info);
      } else if (kind === "talk") {
        activeTalkProcesses.push(info);
      }
    } catch {
      // Process may have exited or belong to another user.
    }
  }

  return { brainProcesses, activeAgents, activeTalkProcesses };
}

export async function getFreefallStatus(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): Promise<FreefallStatus> {
  const config = loadFreefallConfig(options);
  const [brainListening, procs, binaries] = await Promise.all([
    isPortListening(config.port),
    Promise.resolve(scanFreefallProcesses(config.port)),
    Promise.resolve(discoverBinaries(options)),
  ]);

  return {
    config,
    brainListening,
    brainProcesses: procs.brainProcesses,
    activeAgents: procs.activeAgents,
    activeTalkProcesses: procs.activeTalkProcesses,
    binaries,
    checkedAt: new Date().toISOString(),
  };
}

export function supportsLiveOutput(mode: FreefallMode): boolean {
  return mode === "dry-run" || mode === "guide";
}

export function validateTaskInput(input: TaskInput): TaskValidationResult {
  const task = input.task.trim();
  if (!task) {
    return {
      ok: false,
      field: "task",
      message: "Enter a task instruction for Freefall.",
    };
  }

  const privateTarget = input.privateTarget?.trim() || undefined;
  if (input.mode === "background" && !privateTarget) {
    return {
      ok: false,
      field: "privateTarget",
      message: "Background mode requires a target application/window name or pid:N.",
    };
  }

  const maxWidthRaw = typeof input.maxWidth === "number" ? input.maxWidth : Number.parseInt(input.maxWidth.trim(), 10);
  if (!Number.isInteger(maxWidthRaw) || maxWidthRaw < 320 || maxWidthRaw > 3840) {
    return {
      ok: false,
      field: "maxWidth",
      message: "Max screenshot width must be an integer between 320 and 3840.",
    };
  }

  const secondsRaw =
    typeof input.seconds === "number" ? input.seconds : Number.parseInt(input.seconds.trim() || String(DEFAULT_SECONDS), 10);
  if (!Number.isInteger(secondsRaw) || secondsRaw < 10 || secondsRaw > 3600) {
    return {
      ok: false,
      field: "seconds",
      message: "Time limit must be an integer between 10 and 3600 seconds.",
    };
  }

  return {
    ok: true,
    task,
    mode: input.mode,
    privateTarget,
    maxWidth: maxWidthRaw,
    seconds: secondsRaw,
  };
}

export function buildBrainServeArgs(config: FreefallConfig): string[] {
  const args = ["serve", "--host", "127.0.0.1", "--port", String(config.port)];
  if (config.provider) {
    args.push("--provider", config.provider);
  }
  if (config.decider) {
    args.push("--decider", config.decider);
  }
  return args;
}

export function buildClientArgs(params: {
  brainUrl: string;
  task: string;
  mode: FreefallMode;
  privateTarget?: string;
  maxWidth: number;
  seconds: number;
}): string[] {
  const args = [
    "--brain",
    params.brainUrl,
    "--mode",
    params.mode,
    "--yes",
    "--max-width",
    String(params.maxWidth),
    "--seconds",
    String(params.seconds),
  ];
  if (params.privateTarget && params.privateTarget.trim()) {
    args.push("--private", params.privateTarget.trim());
  }
  args.push("--text", params.task);
  return args;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function ensureBrainRunning(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
  timeoutMs?: number;
}): Promise<BrainStartResult> {
  const config = loadFreefallConfig(options);
  if (await isPortListening(config.port)) {
    return {
      started: false,
      alreadyRunning: true,
      port: config.port,
      logPath: config.brainLogPath,
    };
  }

  const freefallBin = resolveBinary("freefall", options);
  if (!freefallBin) {
    throw new Error("Could not find `freefall` binary in ~/.local/bin or PATH.");
  }

  const env = buildExecutionEnv(config, options);
  const serveArgs = buildBrainServeArgs(config);
  const logFd = fs.openSync(config.brainLogPath, "w", 0o600);
  try {
    const child = spawn(freefallBin, serveArgs, {
      env,
      detached: true,
      stdio: ["ignore", logFd, logFd],
    });
    child.unref();
  } finally {
    fs.closeSync(logFd);
  }

  const timeoutMs = options?.timeoutMs ?? 6000;
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await isPortListening(config.port)) {
      return {
        started: true,
        alreadyRunning: false,
        port: config.port,
        logPath: config.brainLogPath,
      };
    }
    await sleep(50);
  }

  const tail = readLogTail(config.brainLogPath, 30);
  const details = tail.content.trim() ? `\n\n${tail.content.trim()}` : "";
  throw new Error(
    `Failed to start Freefall Brain on 127.0.0.1:${config.port} within ${timeoutMs}ms (see ${config.brainLogPath}).${details}`,
  );
}

export function isPidAlive(pid: number): boolean {
  if (!Number.isInteger(pid) || pid <= 0) {
    return false;
  }
  try {
    process.kill(pid, 0);
    return true;
  } catch (err) {
    const code = (err as NodeJS.ErrnoException).code;
    return code === "EPERM";
  }
}

export async function stopBrain(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): Promise<{ stoppedPids: number[]; stillListening: boolean }> {
  const config = loadFreefallConfig(options);
  const { brainProcesses } = scanFreefallProcesses(config.port);
  const stoppedPids: number[] = [];

  for (const proc of brainProcesses) {
    try {
      process.kill(proc.pid, "SIGTERM");
      stoppedPids.push(proc.pid);
    } catch {
      // Ignore already exited processes.
    }
  }

  const deadline = Date.now() + 2500;
  while (Date.now() < deadline) {
    if (!(await isPortListening(config.port))) {
      return { stoppedPids, stillListening: false };
    }
    await sleep(50);
  }

  for (const proc of brainProcesses) {
    if (isPidAlive(proc.pid)) {
      try {
        process.kill(proc.pid, "SIGKILL");
      } catch {
        // Ignore.
      }
    }
  }

  await sleep(150);
  return {
    stoppedPids,
    stillListening: await isPortListening(config.port),
  };
}

export async function restartBrain(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): Promise<BrainStartResult> {
  await stopBrain(options);
  return ensureBrainRunning(options);
}

export function classifyExitStatus(exitCode: number | null, signal?: NodeJS.Signals | null): RunStatus {
  if (signal === "SIGUSR1" || signal === "SIGINT" || signal === "SIGTERM") {
    return "stopped";
  }
  if (exitCode === 0) {
    return "succeeded";
  }
  if (exitCode === 130 || exitCode === 138 || exitCode === 143) {
    return "stopped";
  }
  return "failed";
}

function readExitMetadata(logPath: string): { exitCode: number | null; finishedAt?: string } | null {
  const metaPath = getExitMetadataPath(logPath);
  if (!fs.existsSync(metaPath)) {
    return null;
  }
  try {
    const parsed = JSON.parse(fs.readFileSync(metaPath, "utf8")) as {
      exitCode?: unknown;
      finishedAt?: unknown;
    };
    const exitCode = typeof parsed.exitCode === "number" ? parsed.exitCode : null;
    const finishedAt = typeof parsed.finishedAt === "string" ? parsed.finishedAt : undefined;
    return { exitCode, finishedAt };
  } catch {
    return null;
  }
}

export function loadRunHistory(options?: {
  historyPath?: string;
  homeDir?: string;
  checkLiveness?: (pid: number) => boolean;
}): RunRecord[] {
  const historyPath = options?.historyPath ?? getHistoryPath(options?.homeDir);
  const checkAlive = options?.checkLiveness ?? isPidAlive;
  if (!fs.existsSync(historyPath)) {
    return [];
  }

  let raw: unknown;
  try {
    raw = JSON.parse(fs.readFileSync(historyPath, "utf8"));
  } catch {
    return [];
  }
  if (!Array.isArray(raw)) {
    return [];
  }

  let dirty = false;
  const records: RunRecord[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const rec = { ...(item as RunRecord) };
    if (rec.status === "running") {
      const exitMeta = readExitMetadata(rec.logPath);
      if (exitMeta) {
        rec.exitCode = exitMeta.exitCode;
        rec.finishedAt = exitMeta.finishedAt ?? new Date().toISOString();
        rec.status = classifyExitStatus(exitMeta.exitCode);
        dirty = true;
      } else if (rec.pid && !checkAlive(rec.pid)) {
        rec.status = "stopped";
        rec.finishedAt = rec.finishedAt ?? new Date().toISOString();
        dirty = true;
      }
    }
    records.push(rec);
  }

  records.sort((a, b) => (b.createdAt ?? "").localeCompare(a.createdAt ?? ""));

  if (dirty) {
    try {
      saveRunHistory(records, { historyPath, homeDir: options?.homeDir });
    } catch {
      // Non-fatal if history file cannot be updated.
    }
  }

  return records;
}

export function saveRunHistory(
  records: RunRecord[],
  options?: { historyPath?: string; homeDir?: string },
): void {
  const historyPath = options?.historyPath ?? getHistoryPath(options?.homeDir);
  const dir = path.dirname(historyPath);
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  try {
    fs.chmodSync(dir, 0o700);
  } catch {
    // Ignore.
  }

  const trimmed = records.slice(0, MAX_HISTORY_RUNS);
  const tmpPath = `${historyPath}.${process.pid}.${crypto.randomBytes(4).toString("hex")}.tmp`;
  fs.writeFileSync(tmpPath, `${JSON.stringify(trimmed, null, 2)}\n`, {
    encoding: "utf8",
    mode: 0o600,
  });
  fs.renameSync(tmpPath, historyPath);
  try {
    fs.chmodSync(historyPath, 0o600);
  } catch {
    // Ignore.
  }
}

export function upsertRunRecord(
  record: RunRecord,
  options?: { historyPath?: string; homeDir?: string },
): RunRecord[] {
  const existing = loadRunHistory(options);
  const idx = existing.findIndex((item) => item.id === record.id);
  const next = idx === -1 ? [record, ...existing] : existing.map((item, i) => (i === idx ? record : item));
  saveRunHistory(next, options);
  return next.slice(0, MAX_HISTORY_RUNS);
}

export function clearRunHistory(options?: { historyPath?: string; homeDir?: string }): void {
  saveRunHistory([], options);
}

export function createRunLogFile(
  runId: string,
  meta: { task: string; mode: FreefallMode; privateTarget?: string; maxWidth: number; seconds: number },
  logDir = RUNS_LOG_DIR,
): string {
  fs.mkdirSync(logDir, { recursive: true, mode: 0o700 });
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const logPath = path.join(logDir, `${stamp}-${runId}.log`);
  const headerLines = [
    `=== Freefall Vicinae Run ${runId} ===`,
    `Started: ${new Date().toISOString()}`,
    `Mode: ${meta.mode}`,
    `Max Width: ${meta.maxWidth}px`,
    `Time Limit: ${meta.seconds}s`,
  ];
  if (meta.privateTarget) {
    headerLines.push(`Target (--private): ${meta.privateTarget}`);
  }
  headerLines.push(`Task: ${meta.task}`, "---", "");
  fs.writeFileSync(logPath, headerLines.join("\n"), { encoding: "utf8", mode: 0o600 });
  return logPath;
}

const DETACHED_RUNNER_SCRIPT = `
log_path="$1"
exit_path="$2"
mode="$3"
task_preview="$4"
shift 4
"$@" >>"$log_path" 2>&1
rc=$?
finished_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf '{"exitCode":%d,"finishedAt":"%s"}\\n' "$rc" "$finished_at" >"$exit_path"
printf '\\n---\\nFinished: %s (exit %d)\\n' "$finished_at" "$rc" >>"$log_path"
if command -v notify-send >/dev/null 2>&1; then
  if [ "$rc" -eq 0 ]; then
    notify-send -a Freefall -t 4000 "Freefall ($mode) finished" "$task_preview" >/dev/null 2>&1 || true
  elif [ "$rc" -eq 130 ] || [ "$rc" -eq 138 ] || [ "$rc" -eq 143 ]; then
    notify-send -a Freefall -t 4000 "Freefall ($mode) stopped" "$task_preview" >/dev/null 2>&1 || true
  else
    notify-send -a Freefall -u critical -t 6000 "Freefall ($mode) failed (exit $rc)" "$task_preview" >/dev/null 2>&1 || true
  fi
fi
exit "$rc"
`.trim();

/**
 * Ensures the warm Brain is running, records the run in history, and spawns
 * `freefall-linux` detached in the background so it continues cleanly after
 * Vicinae closes its main window.
 */
export async function launchTaskDetached(
  input: TaskInput,
  options?: {
    homeDir?: string;
    processEnv?: NodeJS.ProcessEnv;
    historyPath?: string;
    logDir?: string;
  },
): Promise<RunRecord> {
  const validated = validateTaskInput(input);
  if (!validated.ok) {
    throw new Error(validated.message);
  }

  const clientBin = resolveBinary("freefall-linux", options);
  if (!clientBin) {
    throw new Error("Could not find `freefall-linux` binary in ~/.local/bin or PATH.");
  }

  await ensureBrainRunning(options);
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);

  const runId = crypto.randomBytes(4).toString("hex");
  const logPath = createRunLogFile(runId, validated, options?.logDir);
  const exitPath = getExitMetadataPath(logPath);
  const clientArgs = buildClientArgs({
    brainUrl: config.brainUrl,
    task: validated.task,
    mode: validated.mode,
    privateTarget: validated.privateTarget,
    maxWidth: validated.maxWidth,
    seconds: validated.seconds,
  });

  const taskPreview = validated.task.length > 90 ? `${validated.task.slice(0, 87)}...` : validated.task;
  const child = spawn(
    "/bin/bash",
    [
      "-c",
      DETACHED_RUNNER_SCRIPT,
      "freefall-vicinae-runner",
      logPath,
      exitPath,
      validated.mode,
      taskPreview,
      clientBin,
      ...clientArgs,
    ],
    {
      env,
      detached: true,
      stdio: "ignore",
    },
  );
  child.unref();

  const record: RunRecord = {
    id: runId,
    createdAt: new Date().toISOString(),
    task: validated.task,
    mode: validated.mode,
    privateTarget: validated.privateTarget,
    maxWidth: validated.maxWidth,
    seconds: validated.seconds,
    status: "running",
    pid: child.pid,
    logPath,
  };

  upsertRunRecord(record, options);
  return record;
}

/**
 * Runs `freefall-linux` attached so the UI can stream live output in a Detail view
 * (ideal for dry-run / guide inspection).
 */
export async function launchTaskInteractive(
  input: TaskInput,
  callbacks?: {
    onOutput?: (chunk: string) => void;
  },
  options?: {
    homeDir?: string;
    processEnv?: NodeJS.ProcessEnv;
    historyPath?: string;
    logDir?: string;
  },
): Promise<InteractiveRunHandle> {
  if (!supportsLiveOutput(input.mode)) {
    throw new Error("Drive and Background require a detached run with the launcher closed.");
  }
  const validated = validateTaskInput(input);
  if (!validated.ok) {
    throw new Error(validated.message);
  }

  const clientBin = resolveBinary("freefall-linux", options);
  if (!clientBin) {
    throw new Error("Could not find `freefall-linux` binary in ~/.local/bin or PATH.");
  }

  await ensureBrainRunning(options);
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);

  const runId = crypto.randomBytes(4).toString("hex");
  const logPath = createRunLogFile(runId, validated, options?.logDir);
  const clientArgs = buildClientArgs({
    brainUrl: config.brainUrl,
    task: validated.task,
    mode: validated.mode,
    privateTarget: validated.privateTarget,
    maxWidth: validated.maxWidth,
    seconds: validated.seconds,
  });

  const child = spawn(clientBin, clientArgs, {
    env,
    stdio: ["ignore", "pipe", "pipe"],
  });

  const record: RunRecord = {
    id: runId,
    createdAt: new Date().toISOString(),
    task: validated.task,
    mode: validated.mode,
    privateTarget: validated.privateTarget,
    maxWidth: validated.maxWidth,
    seconds: validated.seconds,
    status: "running",
    pid: child.pid,
    logPath,
  };
  upsertRunRecord(record, options);

  const appendChunk = (chunk: Buffer | string) => {
    const text = chunk.toString();
    try {
      fs.appendFileSync(logPath, text, "utf8");
    } catch {
      // Ignore write failures.
    }
    callbacks?.onOutput?.(text);
  };

  child.stdout?.on("data", appendChunk);
  child.stderr?.on("data", appendChunk);

  const done = new Promise<RunRecord>((resolve) => {
    const finalize = (exitCode: number | null, signal: NodeJS.Signals | null, errorMsg?: string) => {
      if (errorMsg) {
        appendChunk(`\n[error] ${errorMsg}\n`);
      }
      const finishedAt = new Date().toISOString();
      const status = errorMsg ? "failed" : classifyExitStatus(exitCode, signal);
      try {
        fs.appendFileSync(logPath, `\n---\nFinished: ${finishedAt} (exit ${exitCode ?? "signal"})\n`, "utf8");
      } catch {
        // Ignore.
      }
      const updated: RunRecord = {
        ...record,
        finishedAt,
        exitCode,
        status,
      };
      upsertRunRecord(updated, options);
      resolve(updated);
    };

    child.once("error", (err) => finalize(1, null, err.message));
    child.once("close", (code, signal) => finalize(code, signal));
  });

  return {
    record,
    child,
    done,
    stop: () => {
      try {
        child.kill("SIGUSR1");
      } catch {
        // Ignore if already exited.
      }
    },
  };
}

function execFileCaptured(
  bin: string,
  args: string[],
  env: NodeJS.ProcessEnv,
  timeoutMs = 15000,
): Promise<CommandResult> {
  return new Promise<CommandResult>((resolve) => {
    execFile(bin, args, { env, timeout: timeoutMs, maxBuffer: 2 * 1024 * 1024 }, (err, stdout, stderr) => {
      const combined = [stdout, stderr].filter(Boolean).join(stdout && stderr ? "\n" : "").trim();
      if (!err) {
        resolve({ ok: true, exitCode: 0, output: combined });
        return;
      }
      const exitCode = typeof err.code === "number" ? err.code : 1;
      resolve({
        ok: false,
        exitCode,
        output: combined || err.message,
      });
    });
  });
}

export async function stopAgent(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): Promise<CommandResult> {
  const clientBin = resolveBinary("freefall-linux", options);
  if (!clientBin) {
    return {
      ok: false,
      exitCode: 127,
      output: "Could not find `freefall-linux` binary in ~/.local/bin or PATH.",
    };
  }
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);
  return execFileCaptured(clientBin, ["stop"], env, 8000);
}

export function triggerVoiceToggle(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): { ok: boolean; pid?: number; error?: string } {
  const talkBin = resolveBinary("freefall-talk", options);
  if (!talkBin) {
    return {
      ok: false,
      error: "Could not find `freefall-talk` binary in ~/.local/bin or PATH.",
    };
  }
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);
  const child = spawn(talkBin, ["--toggle"], {
    env,
    detached: true,
    stdio: "ignore",
  });
  child.unref();
  return { ok: true, pid: child.pid };
}

export async function runDoctor(options?: {
  homeDir?: string;
  processEnv?: NodeJS.ProcessEnv;
}): Promise<CommandResult> {
  const freefallBin = resolveBinary("freefall", options);
  if (!freefallBin) {
    return {
      ok: false,
      exitCode: 127,
      output: "Could not find `freefall` binary in ~/.local/bin or PATH.",
    };
  }
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);
  return execFileCaptured(freefallBin, ["doctor"], env, 15000);
}

export function readRunLog(filePath: string): string {
  try {
    return fs.readFileSync(filePath, "utf8");
  } catch {
    return "";
  }
}

export function readLogTail(filePath: string, maxLines = 140, maxBytes = 64 * 1024): LogTailResult {
  if (!fs.existsSync(filePath)) {
    return {
      exists: false,
      path: filePath,
      content: "",
      sizeBytes: 0,
      truncated: false,
    };
  }

  try {
    const stat = fs.statSync(filePath);
    const sizeBytes = stat.size;
    const readBytes = Math.min(sizeBytes, maxBytes);
    const startOffset = Math.max(0, sizeBytes - readBytes);
    const buffer = Buffer.alloc(readBytes);
    const fd = fs.openSync(filePath, "r");
    try {
      fs.readSync(fd, buffer, 0, readBytes, startOffset);
    } finally {
      fs.closeSync(fd);
    }

    let text = buffer.toString("utf8");
    let truncated = startOffset > 0;
    const lines = text.split(/\r?\n/);
    if (lines.length > maxLines) {
      text = lines.slice(-maxLines).join("\n");
      truncated = true;
    }

    return {
      exists: true,
      path: filePath,
      content: text,
      sizeBytes,
      mtimeMs: stat.mtimeMs,
      truncated,
    };
  } catch (err) {
    return {
      exists: false,
      path: filePath,
      content: err instanceof Error ? err.message : String(err),
      sizeBytes: 0,
      truncated: false,
    };
  }
}

export function listJsonlRunFiles(options?: { homeDir?: string; extraDirs?: string[] }): JsonlRunFile[] {
  const homeDir = getHomeDir(options?.homeDir);
  const dirs = [
    path.join(getStateDir(homeDir), "runs"),
    path.join(homeDir, "tech", "freefall", "runs"),
    ...(options?.extraDirs ?? []),
  ];

  const seenPaths = new Set<string>();
  const files: JsonlRunFile[] = [];

  for (const dir of dirs) {
    if (!fs.existsSync(dir)) {
      continue;
    }
    let entries: string[];
    try {
      entries = fs.readdirSync(dir);
    } catch {
      continue;
    }
    for (const entry of entries) {
      if (!entry.endsWith(".jsonl")) {
        continue;
      }
      const fullPath = path.join(dir, entry);
      if (seenPaths.has(fullPath)) {
        continue;
      }
      seenPaths.add(fullPath);
      try {
        const stat = fs.statSync(fullPath);
        if (stat.isFile()) {
          files.push({
            name: entry,
            path: fullPath,
            sizeBytes: stat.size,
            mtimeMs: stat.mtimeMs,
          });
        }
      } catch {
        // Ignore unreadable file.
      }
    }
  }

  files.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return files.slice(0, 15);
}

export async function runReplayJsonl(
  jsonlPath: string,
  options?: { homeDir?: string; processEnv?: NodeJS.ProcessEnv },
): Promise<CommandResult> {
  const freefallBin = resolveBinary("freefall", options);
  if (!freefallBin) {
    const tail = readLogTail(jsonlPath, 80);
    return {
      ok: tail.exists,
      exitCode: tail.exists ? 0 : 1,
      output: tail.content || "Could not find `freefall` binary to replay JSONL.",
    };
  }
  const config = loadFreefallConfig(options);
  const env = buildExecutionEnv(config, options);
  return execFileCaptured(freefallBin, ["replay", jsonlPath], env, 15000);
}

export function formatRelativeTime(isoOrMs: string | number, nowMs = Date.now()): string {
  const ts = typeof isoOrMs === "number" ? isoOrMs : Date.parse(isoOrMs);
  if (Number.isNaN(ts)) {
    return "unknown";
  }
  const diffSec = Math.max(0, Math.round((nowMs - ts) / 1000));
  if (diffSec < 60) {
    return `${diffSec}s ago`;
  }
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) {
    return `${diffMin}m ago`;
  }
  const diffHours = Math.round(diffMin / 60);
  if (diffHours < 24) {
    return `${diffHours}h ago`;
  }
  const diffDays = Math.round(diffHours / 24);
  return `${diffDays}d ago`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatCodeBlock(text: string, emptyFallback = "(empty)"): string {
  const trimmed = text.trim();
  if (!trimmed) {
    return `_${emptyFallback}_`;
  }
  const safe = trimmed.replace(/```/g, "'''");
  return `\`\`\`text\n${safe}\n\`\`\``;
}
