# Audio Recorder for Linux

Record a voice note from Vicinae or a coding agent, then stop it from either interface. Both use the same local recorder. You can install either component on its own.

## Requirements

- Python 3.9+ with its standard library, `pactl` 16+ with JSON output and `parec` (usually in `pulseaudio-utils`).
- A local PulseAudio server or PipeWire with `pipewire-pulse`. Both interfaces need access to the same user's audio server and local data directory. No desktop default is changed.
- For the extension, Vicinae 0.31+ and Node.js 22.20+ with npm. The standalone skill only needs Python and the audio tools. Whisper is optional.

## Install the extension

From a repository checkout run the following commands.

```sh
cd vicinae/audio-recorder
npm ci
npm run build
```

The npm build copies the [shared helper](../../skills/audio-recorder/scripts/recorder.py) into the extension assets, then installs into Vicinae's user extension directory. Use the npm script so the helper is included. Once built, the extension has no dependency on the checkout or an installed skill. To build without installing, use `npm run build -- --out dist` with a disposable output directory. The builder replaces its contents.

Open **Audio Recorder** in Vicinae. Use the microphone dropdown to keep **System Default** or choose a source for this recording. Selecting an input or opening the view does not start capture. Press Enter on **Start Recording** to begin. Check the source and elapsed time. You can close the launcher and return to **Stop Recording** later.

**Recent recordings** shows the newest 30 files with local start times and durations. Press Enter to open one in the default player. The action panel offers **Copy File**, **Copy Path**, **Transcribe** (Ctrl+T) and **Delete Recording**. Delete is permanent and always prompts. Dismiss or cancel to keep the file. The clipboard and default player are separate applications with their own privacy settings.

## Install the Agent Skill

Copy the complete [audio-recorder directory](../../skills/audio-recorder) into the local skills directory of your agent, for example `~/.agents/skills/audio-recorder`. Preserve any previous custom installation. Alternatively, with Node.js 22.20+ run the Skills CLI from the repository root.

```sh
npx skills@1.12.2 add . --skill audio-recorder --global --agent codex claude-code
```

In a new session try “Use Audio Recorder to list microphones and check status without recording.” The [skill](../../skills/audio-recorder/SKILL.md) documents explicit capture, copying, opening and confirmed deletion. From a checkout the same CLI works without installation.

```sh
python3 skills/audio-recorder/scripts/recorder.py inputs
python3 skills/audio-recorder/scripts/recorder.py status
python3 skills/audio-recorder/scripts/recorder.py recent
```

## Local files and transcription

The local directory is `${XDG_DATA_HOME:-$HOME/.local/share}/quiet-llama/audio-recorder` (0700). It must support file locks and hard links. Files are private mono PCM WAVs (16 kHz, 16-bit, about 115 MB/hour). A detached worker holds an exclusive lock, verifies the capture route and stops only its own child. Stop requests are scoped to a unique session. The worker closes the WAV before publishing it. Disconnects or rerouting stop recording and can leave a shorter file. After a crash, unfinished hidden `.part` files stay out of recents. Check free space and the input before starting again.

For optional transcription, put a local whisper.cpp `whisper-cli` on PATH and set `AUDIO_RECORDER_WHISPER_MODEL` to an absolute path to an existing compatible model in the environment of the launcher or agent. Restart the relevant application after changing its environment. Choose **Transcribe** on a saved file, then **Copy Transcript** to copy the text. The helper sends text only to its caller. It stores no transcript, downloads no model and has no network fallback.

## Linux checks and smoke tests

From the repository root, validate the skill with the skill-creator validator (requires PyYAML) and run the offline tests. Adjust the validator location to your local installation.

```sh
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" skills/audio-recorder
python3 -B -m unittest discover -s tests/skills -p 'test_audio_recorder.py'
cd vicinae/audio-recorder
npm ci
npm run lint
npm run typecheck
npm test
npm run build -- --out dist
```

The offline tests use temporary directories, fake audio tools and a simulated launcher. For a live synthetic test, also provide the PulseAudio server binary with `module-sine-source` and FFmpeg. Run `npm run test:virtual` from the extension directory. It builds to `dist`, starts a private server without the desktop startup script, creates two tone sources and exercises the compiled React command through the SDK with a simulated launcher. It checks both control directions, reopening, missing input, duplicate prevention, cancellation, missing Whisper configuration, recents and the decoded frequencies. It does not play audio through speakers or use hardware inputs.

For a manual check, use a disposable Linux desktop with **only virtual inputs**, a fresh data directory and no configured model. Run both interfaces in that environment.

1. In Vicinae choose a virtual input and press Enter. Close and reopen the command. Verify the input and increasing elapsed time. From the skill directory run `python3 scripts/recorder.py status`, then `python3 scripts/recorder.py stop`. Check that one item appears and opens. Cancel Delete and verify it remains.
2. Run `python3 scripts/recorder.py inputs`, then `python3 scripts/recorder.py start --source="$name"` with a listed virtual source name. A second start must fail. Stop in Vicinae and compare the latest path and duration with `python3 scripts/recorder.py recent`. Choose Transcribe to check setup guidance. Try a nonexistent source and confirm that no recording begins.
