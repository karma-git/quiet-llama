# Linux

## Identify the installation

Run `python3 scripts/freefall_skill.py detect`. Check the reported session, desktop and trusted executable locations. `freefall-linux` is the Rust client. The name `freefall` can refer to either a Python Brain CLI or the upstream AppImage. The helper looks for `freefall-linux`, then `Freefall.AppImage` or a compatible `freefall` on PATH. It may read `--help` from these last two. **Never probe `freefall-drive` with `--help`**. Some wrappers interpret it as a live task.

- The split install needs a running Brain, normally `127.0.0.1:8765`. `freefall-linux` with no task checks a connection without sending a frame. Use `freefall serve --host 127.0.0.1` in a separate terminal only if startup is in scope. Keep its process handle. Stop only the Brain you started.
- An AppImage can start its own Brain. Use the actual image path directly if it is outside PATH. `Freefall.AppImage stop` requests a stop.
- `freefall doctor` diagnoses the Python installation. It may check port 8765 even when a separate launcher uses 18765. Never source a config file just to detect capabilities.

## Rust client

To preview the exact Background route with a Vicinae Brain, use `python3 scripts/freefall_skill.py run --preview --mode background --vicinae --private pid:123 --text 'Type "example" into the empty search box without submitting'`. This reads no token. The output masks the target and task.

Examples for a standard Brain after confirming the share and task. Replace the PID with the user's intended running app.

```sh
python3 scripts/freefall_skill.py run --mode guide --private pid:123 --text 'Explain how to open the search box'
python3 scripts/freefall_skill.py run --mode background --private pid:123 --allow-input --seconds 60 --text 'Type "example" into the empty search box without submitting'
```

The native equivalent for the first example is `freefall-linux --mode guide --private pid:123 --text 'Explain how to open the search box'`. Use `--port N` on the helper for a known local Brain. It accepts loopback ports only. The helper passes neither provider choices nor automatic consent flags to the direct client.

On Wayland, select the same **window** in the portal for Private mode. A restored share may skip the picker. Verify the reported scope. Background needs accessible AT-SPI actions or editable elements and will refuse coordinate input. Keep password managers and sensitive windows out of the share. Stop with `freefall-linux stop` or the active shortcut printed by the client. Shortcut availability varies by compositor.

## Optional COSMIC Drive fork

The [Wayland fork](https://github.com/karma-git/freefall/tree/feat/cosmic-wayland-drive) adds Linux Drive and optional launchers. Upstream preview clients can refuse Drive. Some fork builds still omit it in `--help`. Never switch modes automatically on refusal.

- **Existing Vicinae Brain**. Use `--vicinae` with the native client. The helper binds the existing private `~/.config/freefall/owner-token` to the loopback session at port 18765 (override with `--port N`). It neither starts the Brain nor prints the token. Check the token's permissions and launcher if verification fails. Never retry without the binding. Use Vicinae's Freefall Control Center to start the intended Brain if needed.
- **Direct Drive**. After consent, run `python3 scripts/freefall_skill.py run --mode drive --allow-input --vicinae --text 'Open a blank editor and stop'`. Add `--private pid:123` for a supported bound target. Confirm the target window and coordinate handling before using pointer input in Private mode. A client that needs interactive consent may require a terminal.
- **Wrapper**. Only if the user authorizes full-screen Drive and the configured recipients, `run --mode drive --allow-input --accept-wrapper-sharing --text 'Open a blank editor and stop'` calls `freefall-drive`. This wrapper passes `--yes`, uses its own settings, and can start or reuse a persistent Brain. It cannot honor a private target or helper port/timeout. Keep normal per-action dialogs active. Do not use this route to work around a refusal.
- **Voice**. Only on explicit request, `freefall-talk` takes a microphone utterance and can launch Drive. Its `--dry-run` still records and transcribes. Avoid an unattended loop.

For portal failures check the desktop session, PipeWire and the appropriate portal backend. For `secure_field`, missing AT-SPI focus or a blocked Zenity dialog, report the stage without logging text. Let the user refocus the app or enter sensitive content themselves. Do not disable checks.

## Offline check

With a free local port, start `freefall serve --host 127.0.0.1 --port 18766 --provider fake:demo --decider local` using the Python CLI. Confirm the reported provider and port before `python3 scripts/freefall_skill.py run --port 18766 --fake --text 'hi'`. Use Ctrl+C in that server's own terminal afterwards. No real desktop or external model is needed for this combination.

[Upstream Linux client and stop controls](https://github.com/walidboulanouar/freefall/blob/main/clients/README.md)
