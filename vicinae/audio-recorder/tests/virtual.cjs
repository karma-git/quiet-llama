// Exercise the compiled command and the separate skill on a disposable PulseAudio
// server. Use the actual SDK and simulate only the launcher and its dialogs.
const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const { existsSync, mkdtempSync, rmSync } = require("node:fs");
const { join, resolve } = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const React = require("react");
const { act, create } = require("react-test-renderer");

const dir = mkdtempSync("/tmp/recorder-");
Object.assign(process.env, {
  HOME: dir,
  XDG_DATA_HOME: dir,
  XDG_RUNTIME_DIR: dir,
  XDG_CONFIG_HOME: dir,
  PULSE_SERVER: "unix:" + dir + "/pulse-test",
  PULSE_RUNTIME_PATH: dir,
  DBUS_SESSION_BUS_ADDRESS: "unix:path=" + dir + "/no-bus",
  DBUS_SYSTEM_BUS_ADDRESS: "unix:path=" + dir + "/no-bus",
  AUDIO_RECORDER_WHISPER_MODEL: "",
});
const toasts = [];
globalThis.vicinae = {
  environ: { assetsPath: resolve("dist/assets") },
  navigationContext: React.createContext({}),
  client: {
    UI: {
      confirmAlert: async () => false,
      showToast: (_id, title, message) => toasts.push([title, message]),
      hideToast: () => {},
    },
  },
};
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const Recorder = require("../dist/recorder.js").default;
let view;
const nodes = (type) => view.root.findAll((node) => node.type === type);
const skill = (...args) =>
  JSON.parse(
    execFileSync("python3", ["../../skills/audio-recorder/scripts/recorder.py", ...args], {
      stdio: "pipe",
      timeout: 15000,
    }),
  );
const close = () => act(async () => view.unmount());

async function launch() {
  await act(async () => {
    view = create(React.createElement(Recorder));
  });
  for (let i = 0; i < 50 && nodes("list")[0].props.isLoading; i++) {
    await act(() => delay(100));
  }
  assert.equal(nodes("list")[0].props.isLoading, false);
}

async function action(title) {
  await act(async () => nodes("deferred").forEach((item) => item.props.onMount(true)));
  const button = nodes("action").find((item) => item.props.title === title);
  assert.ok(button, "Missing action " + title);
  await act(async () => {
    await button.props.onAction();
  });
}

function decode(file, hz) {
  const pcm = execFileSync("ffmpeg", ["-v", "error", "-i", file.path, "-f", "s16le", "-"]);
  assert.ok(file.duration > 0.5);
  assert.equal(pcm.length, Math.round(file.duration * 32000));
  let crossings = 0;
  for (let i = 2; i < pcm.length; i += 2) {
    if (pcm.readInt16LE(i - 2) <= 0 && pcm.readInt16LE(i) > 0) crossings++;
  }
  const measured = crossings / file.duration;
  assert.ok(Math.abs(measured - hz) < 5, "Unexpected frequency " + measured);
  console.log("Decoded", file.duration, "seconds at", measured.toFixed(1), "Hz");
}

async function smoke() {
  const server = spawn(
    "pulseaudio",
    [
      "-n",
      "--use-pid-file=no",
      "--exit-idle-time=-1",
      "--disable-shm",
      "-L",
      "module-native-protocol-unix socket=" + dir + "/pulse-test auth-anonymous=1",
      "-L",
      "module-sine-source source_name=tone440 frequency=440",
      "-L",
      "module-sine-source source_name=tone660 frequency=660",
    ],
    { stdio: "ignore" },
  );
  server.on("error", (error) => console.error(error.message));
  try {
    for (let i = 0; i < 40 && !existsSync(join(dir, "pulse-test")); i++) await delay(50);
    assert.ok(existsSync(join(dir, "pulse-test")), "Check pulseaudio and module-sine-source");
    const inputs = skill("inputs");
    assert.deepEqual(inputs.sources.map((s) => s.name).sort(), ["tone440", "tone660"]);
    assert.equal(inputs.default, "tone440");
    assert.throws(() => skill("start", "--source", "absent"), /unavailable/);
    await launch();
    await act(async () => nodes("dropdown")[0].props.onChange("tone660"));
    assert.equal(skill("status").session, null);
    await action("Start Recording");
    await close();
    const { session } = skill("status");
    assert.equal(session.source.name, "tone660");
    assert.throws(() => skill("start"), /already active/);
    await delay(1100);
    await launch();
    assert.equal(nodes("list-item")[0].props.title, "Stop Recording");
    assert.equal(skill("status").session.id, session.id);
    const first = skill("stop", "--id", session.id);
    assert.deepEqual(skill("recent"), [first]);
    decode(first, 660);
    await action("Refresh Inputs");
    await action("Delete Recording");
    assert.ok(existsSync(first.path));
    await action("Transcribe");
    assert.match(toasts.at(-1)[1], /WHISPER_MODEL/);
    await close();
    const second = skill("start").session;
    await delay(1100);
    await launch();
    await action("Stop Recording");
    assert.deepEqual(
      nodes("list-item")
        .slice(1)
        .map((item) => item.props.id),
      [second.id, first.id],
    );
    decode(skill("recent")[0], 440);
    assert.equal(skill("inputs").default, inputs.default);
    await close();
    const last = skill("start", "--source", "tone660").session;
    const serverArg = "--server=unix:" + dir + "/pulse-test";
    const sources = JSON.parse(execFileSync("pactl", [serverArg, "--format=json", "list", "sources"]));
    const tone = sources.find((s) => s.name === "tone660");
    execFileSync("pactl", [serverArg, "unload-module", String(tone.owner_module)]);
    for (let i = 0; i < 50 && skill("status").session; i++) await delay(100);
    assert.match(skill("status").warning, /disconnected|No audio/);
    assert.equal(skill("recent")[0].id, last.id);
    console.log(
      "Passed both directions, reopen, duplicate, missing input, disconnect, cancel, no model and recents.",
    );
  } finally {
    if (view) await close();
    server.kill();
    rmSync(dir, { recursive: true, force: true });
  }
}
smoke().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
