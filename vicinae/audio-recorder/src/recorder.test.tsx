import { execFileSync } from "node:child_process";
import {
  chmodSync,
  copyFileSync,
  existsSync,
  mkdtempSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createContext } from "react";
import { act, create, type ReactTestRenderer } from "react-test-renderer";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { duration, transcriptBlock } from "./client";

const python = execFileSync("python3", ["-c", "import sys; print(sys.executable)"], {
  encoding: "utf8",
}).trim();
const helper = resolve("../../skills/audio-recorder/scripts/recorder.py");
const confirmAlert = vi.fn(async () => false);
const showToast = vi.fn();
const copy = vi.fn();
const open = vi.fn();
const push = vi.fn();
let dir: string;
let view: ReactTestRenderer;

function install(tool: string) {
  const target = join(dir, tool);
  copyFileSync("../../tests/skills/fake_audio.py", target);
  chmodSync(target, 0o700);
}

beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), "recorder-"));
  vi.stubEnv("HOME", dir);
  vi.stubEnv("XDG_DATA_HOME", dir);
  vi.stubEnv("PATH", dir);
  vi.stubEnv("PULSE_SERVER", "unix:" + join(dir, "no-desktop"));
  vi.stubEnv("AUDIO_RECORDER_WHISPER_MODEL", "");
  symlinkSync(python, join(dir, "python3"));
  install("parec");
  install("pactl");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // Exercise the real SDK's list, deferred action panels, alerts and clipboard serialization.
  vi.stubGlobal("vicinae", {
    environ: { assetsPath: resolve("assets") },
    navigationContext: createContext({ push }),
    client: {
      UI: { confirmAlert, showToast, hideToast: vi.fn(), closeMainWindow: vi.fn() },
      Clipboard: { copy },
      Application: { open },
    },
  });
});

function skill(...args: string[]) {
  return JSON.parse(execFileSync(python, [helper, ...args], { encoding: "utf8", stdio: "pipe" }));
}

afterEach(async () => {
  await act(async () => view?.unmount());
  vi.useRealTimers();
  if (skill("status").session) skill("stop");
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  rmSync(dir, { recursive: true, force: true });
});

const nodes = (type: string) => view.root.findAll((node) => node.type === type);
const control = () => nodes("list-item")[0].props;

async function launch() {
  const { default: Recorder } = await import("./recorder");
  await act(async () => {
    view = create(<Recorder />);
  });
  const deadline = Date.now() + 3000;
  while (nodes("list")[0].props.isLoading && Date.now() < deadline) {
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 50));
    });
  }
  expect(nodes("list")[0].props.isLoading).toBe(false);
}

async function action(title: string) {
  await act(async () => {
    for (const node of nodes("deferred")) node.props.onMount(true);
  });
  const button = nodes("action").find((node) => node.props.title === title);
  expect(button, title).toBeDefined();
  await act(async () => {
    await button!.props.onAction();
  });
}

it("starts explicitly, survives a reopen and shares control in both directions", async () => {
  await launch();
  expect(control().title).toBe("Start Recording");
  await act(async () => nodes("dropdown")[0].props.onChange("usb_mic"));
  expect(control().subtitle).toBe("USB");
  expect(existsSync(join(dir, "stream"))).toBe(false);
  await action("Start Recording");
  expect(control().title).toBe("Stop Recording");
  await act(async () => view.unmount());
  const { session } = skill("status");
  expect(session.source.name).toBe("usb_mic");
  expect(() => skill("start")).toThrow(/already active/);
  await launch();
  expect(control().subtitle).toBe("USB");
  expect(control().title).toBe("Stop Recording");
  skill("stop", "--id", session.id);
  await action("Refresh Inputs");
  expect(nodes("list-item").filter((n) => n.props.id === session.id)).toHaveLength(1);
  skill("start");
  await action("Refresh Inputs");
  expect(control().subtitle).toBe("Desk");
  expect(control().title).toBe("Stop Recording");
  await action("Stop Recording");
  const files = skill("recent");
  expect(files).toHaveLength(2);
  expect(
    nodes("list-item")
      .slice(1)
      .map((n) => n.props.id),
  ).toEqual(files.map((f: { id: string }) => f.id));
}, 15000);

it("does not discard an explicit refresh when the poll timer fires during the read", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  await launch();
  await act(async () => nodes("deferred")[0].props.onMount(true));
  skill("start");
  const button = nodes("action").find((node) => node.props.title === "Refresh Inputs");
  await act(async () => {
    const pending = button!.props.onAction();
    vi.advanceTimersByTime(1000);
    await pending;
  });
  expect(control().title).toBe("Stop Recording");
});

it("opens and copies a saved WAV, preserves it on cancel and refreshes on confirmed deletion", async () => {
  skill("start");
  const { path } = skill("stop");
  await launch();
  await action("Open Recording");
  expect(open).toHaveBeenCalledWith(path, undefined);
  await action("Copy File");
  expect(copy).toHaveBeenCalledWith({ urls: [pathToFileURL(path).href] }, { concealed: true });
  await action("Copy Path");
  expect(copy).toHaveBeenCalledWith({ text: path }, { concealed: true });
  await action("Delete Recording");
  expect(confirmAlert).toHaveBeenCalledWith(
    expect.objectContaining({ description: path, rememberUserChoice: false }),
  );
  expect(existsSync(path)).toBe(true);
  expect(skill("recent")).toHaveLength(1);
  confirmAlert.mockResolvedValueOnce(true);
  await action("Delete Recording");
  expect(existsSync(path)).toBe(false);
  expect(nodes("list-item")).toHaveLength(1);
});

it("reports missing Whisper and offers the local transcript for copying", async () => {
  skill("start");
  skill("stop");
  await launch();
  await action("Transcribe");
  expect(showToast).toHaveBeenCalledWith(
    expect.anything(),
    "Audio Recorder",
    expect.stringContaining("WHISPER_MODEL"),
    "Error",
  );
  expect(push).not.toHaveBeenCalled();
  install("whisper-cli");
  const model = join(dir, "model.bin");
  writeFileSync(model, "");
  vi.stubEnv("AUDIO_RECORDER_WHISPER_MODEL", model);
  await action("Transcribe");
  const detail = push.mock.calls[0][0];
  expect(detail.props.markdown).toContain("Test transcript");
  let transcript!: ReactTestRenderer;
  await act(async () => {
    transcript = create(detail);
  });
  const button = transcript.root.find((node) => String(node.type) === "action");
  expect(button.props.title).toBe("Copy Transcript");
  await act(async () => {
    await button.props.onAction();
  });
  expect(copy).toHaveBeenCalledWith({ text: "Test transcript" }, { concealed: true });
  await act(async () => transcript.unmount());
});

it("keeps a disconnected choice visible and prevents silent default fallback", async () => {
  await launch();
  await act(async () => nodes("dropdown")[0].props.onChange("usb_mic"));
  writeFileSync(join(dir, "unplug"), "");
  await action("Refresh Inputs");
  expect(nodes("list-item")[1].props.title).toContain("unavailable");
  expect(nodes("action").some((node) => node.props.title === "Start Recording")).toBe(false);
  expect(existsSync(join(dir, "stream"))).toBe(false);
});

it("formats long recordings and fences Markdown in dictated text", () => {
  expect(duration(9.9)).toBe("00:09");
  expect(duration(3661)).toBe("01:01:01");
  const text = "a\n```\n![image](https://example.org)";
  expect(transcriptBlock(text)).toBe("````\n" + text + "\n````");
});
