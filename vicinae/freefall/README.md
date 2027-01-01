# Freefall for Vicinae

TypeScript/React UI extension for [Vicinae](https://vicinae.com) (`v0.31+`) to control [Freefall](https://github.com/walidboulanouar/freefall) on Linux Wayland/COSMIC.

The optional [Freefall Agent Skill](../../skills/freefall/SKILL.md) lets a coding agent reuse the Brain already running in Control Center. Its [Linux guide](../../skills/freefall/references/linux.md) explains the `--vicinae` option and how to preview a command without starting a session. The launcher and the skill install independently.

## Commands

| Command | Mode | Description |
| --- | --- | --- |
| **Freefall: Run Task** (`run-task`) | `view` | Interactive Raycast-style form to dispatch tasks in `drive`, `dry-run`, `background` (AT-SPI with `--private`), or `guide` mode with live Brain/agent status, resolution (`--max-width`), and time limit (`--seconds`). |
| **Freefall: Control Center** (`dashboard`) | `view` | Live dashboard with Brain server start/restart/stop controls, active agent emergency stop, `freefall doctor` diagnostics, voice toggle, recent run history (`~/.freefall/vicinae-runs.json`), Brain/voice logs, and JSONL trace replay (`freefall replay`). |
| **Freefall: Stop Agent** (`stop-agent`) | `no-view` | Immediately runs `freefall-linux stop` and displays a HUD/toast confirmation. |
| **Freefall: Voice Talk** (`voice-toggle`) | `no-view` | Closes the Vicinae launcher window and toggles `freefall-talk --toggle` detached. |

## How It Works

- Reads `~/.config/freefall/env` (`FREEFALL_PROVIDER`, `FREEFALL_DECIDER`, `FREEFALL_STT`, `FREEFALL_WAYLAND_CAPTURE`, `FREEFALL_PORT` defaulting to `18765`).
- Manages `~/.config/freefall/owner-token` (`0600`) and exports `FREEFALL_OWNER_TOKEN` + `FREEFALL_OWNER_BRAIN="ws://127.0.0.1:${PORT}/v1/session"` identically to `freefall-drive`.
- Automatically starts or reuses the warm Brain server on `127.0.0.1:${PORT}` logging to `/tmp/freefall-drive-brain-${PORT}.log`.
- For acting/capturing modes (`drive`, `background`, `guide`), closes the Vicinae window (`closeMainWindow()`) before capture and launches `freefall-linux` detached so the launcher does not obscure the desktop, sending a desktop notification (`notify-send`) on completion or failure.
- For `dry-run` (and in `guide` via **Run & View Live Output**), streams live output directly inside a Vicinae `Detail` markdown view.
- Persists the last 30 runs in `~/.freefall/vicinae-runs.json` (mode `0600`) with full stdout/stderr logs under `/tmp/freefall-vicinae-runs/`.

## Prerequisites

Expected Freefall executables in `~/.local/bin/` (or on `PATH`):

- `freefall` — Python Brain CLI (`serve`, `doctor`, `replay`)
- `freefall-linux` — Rust Linux Wayland/X11 client
- `freefall-talk` — Voice launcher (`--toggle`)

## Build & Install Locally

```bash
cd vicinae/freefall
npm ci
npx vici build
```

`npx vici build` compiles the extension and installs it into `~/.local/share/vicinae/extensions/freefall`. If `~/.local/share/vicinae/extensions` was just created for the first time, restart the Vicinae daemon once so it picks up the directory:

```bash
systemctl --user restart vicinae
vicinae cmd ls | grep freefall
```

## Development & Verification

```bash
npm run lint       # Validate Vicinae manifest (package.json)
npm run typecheck  # TypeScript strict type check
npm test           # Run Vitest unit tests
npm run build      # Compile & install to ~/.local/share/vicinae/extensions/freefall
npm run dev        # Live hot-reload development session with Vicinae
```
