# Freefall Agent Skill

Use [Freefall](https://github.com/walidboulanouar/freefall) from Codex, Claude Code or another agent that understands `SKILL.md`, including agents running in Orca. The skill uses your existing client or MCP connection. Desktop access stays under your control.

## Install

With Node.js 22.20+ and the [Skills CLI](https://github.com/vercel-labs/skills), run the installer in a terminal. To pin an audited version, replace `main` with a commit SHA.

```sh
npx skills@1.12.2 add karma-git/quiet-llama@main --skill freefall --global --agent codex claude-code
```

For a local checkout replace `karma-git/quiet-llama@main` with `.` and run from the repository root. Without Node.js, copy the complete [skill directory](../../../skills/freefall) to `~/.agents/skills/freefall`. For Claude Code, link it at `~/.claude/skills/freefall`. Preserve any previous custom installation first.

## Verify without sharing a frame

Start a fresh chat and ask “Use Freefall to check which clients are installed. Do not capture the screen.” Or run the helper with Python 3.9+ from the installed skill directory.

```sh
cd ~/.agents/skills/freefall
python3 scripts/freefall_skill.py detect
python3 scripts/freefall_skill.py run --preview --text 'Describe the visible window'
```

`detect` lists local candidates. `--preview` checks how a task would be routed and may read client help. Neither starts a desktop session. If the preview cannot find a client, see the platform guide.

| Route | What to check |
| --- | --- |
| [Linux](../../../skills/freefall/references/linux.md) | Wayland portal, client build and optional [Vicinae](../../../vicinae/freefall/README.md) Brain |
| [macOS](../../../skills/freefall/references/macos.md) | Native app, MCP or Python CLI and process permissions |
| [Windows](../../../skills/freefall/references/windows.md) | Preview client, window selection and available modes |
| [MCP](../../../skills/freefall/references/mcp.md) | Attached desktop, session state and stop control |

**Before a real run**, verify the target and the recipients of screen data. Dry-run can still share frames and call a paid model. Drive can move the pointer and type. Background requires a specific target. Keep confirmations for sensitive actions. Stop with the active client's control or `freefall_stop` on the same MCP session and verify the task ended.

[Skill source](../../../skills/freefall/SKILL.md) · [Developer guide](../developers/skills.md)
