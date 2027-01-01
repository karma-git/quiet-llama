# macOS

Prefer the connected [Freefall MCP tools](mcp.md) when the native app owns the session. For Background, Guide and private app selection, verify the connected app's current mode and target. Keep the chosen window visible. If no client is attached, a server can expose dry-run only.

`detect` checks the usual Applications directories and PATH. The menu bar app and Python CLI are separate installations. If only the app exists and MCP tools are absent, guide the user through the app or report the missing connection. Do not assume a CLI exists inside the bundle.

With the Python CLI on PATH the helper maps the following commands.

| Helper from the skill directory | Native command |
| --- | --- |
| `python3 scripts/freefall_skill.py doctor` | `freefall doctor` |
| `python3 scripts/freefall_skill.py run --text 'Describe the active window'` | `freefall run --dry-run --text 'Describe the active window'` |
| `python3 scripts/freefall_skill.py run --mode drive --allow-input --text 'Open a blank editor and stop'` | `freefall run --live --text 'Open a blank editor and stop'` |

The last row uses the CLI's live input mode. Keep its interactive confirmation. The CLI route does not enforce app-private capture. Use the native app for that scope. Screen Recording and Accessibility permissions belong to the actual capturing/acting process. Leave grants to the user. Use the app's Stop control, Esc twice where enabled or Ctrl+C in the task's own terminal.

[Freefall app and CLI](https://github.com/walidboulanouar/freefall#readme)
