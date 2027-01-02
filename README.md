# Quiet Llama

Quiet Llama brings together Kubernetes tools, desktop automation and hands-on Istio labs. Each component has its own dependencies and build commands.

**[GitHub Wiki](https://github.com/karma-git/quiet-llama/wiki)** · [User guide](https://github.com/karma-git/quiet-llama/wiki/Users) · [Developer guide](https://github.com/karma-git/quiet-llama/wiki/Developers) · [Learn Istio](https://github.com/karma-git/quiet-llama/wiki/Learn)

| Component | What you can do |
| --- | --- |
| [BB Nexus](bb/nexus/README.md) | Group agent threads by project and customize the BB theme. |
| [BB Nexus Usage](bb/nexus-usage/README.md) | View token history and thread stats with any BB theme. |
| [Headlamp Node Overview](headlamp/node-overview/README.md) | Map pods to nodes, compare resource usage and filter by namespace. |
| [Headlamp Traefik](headlamp/traefik/README.md) | Trace requests to routes and inspect traffic metrics. |
| [Helm App](charts/app/README.md) | Deploy single-process services with appkit defaults, Traefik/Gateway API routes, PreSync migrations, and Sealed Secrets. |
| [Helm Extra](charts/extra/README.md) | Deploy Kubernetes manifests from `extraDeploy` in a values file. |
| [Audio Recorder](vicinae/audio-recorder/README.md) | Record a Linux microphone from Vicinae or the [Agent Skill](skills/audio-recorder/SKILL.md) and optionally transcribe locally. |
| [Vicinae Freefall](vicinae/freefall/README.md) | Run and stop Freefall tasks on Linux Wayland desktops, including COSMIC. |
| [Freefall Agent Skill](docs/users/freefall.md) | Use an existing Freefall CLI or MCP connection from a coding agent. |
| [Bitwarden Secrets Agent Skill](docs/users/bws-secrets.md) | Inject Bitwarden Secrets Manager secrets into commands via the OS keyring without exposing values. |
| [Istio notes](notes/istio/README.md) | Study the mesh and [try the k3d lab](notes/istio/labs/1-istio-k3d/README.md) in a disposable cluster. |

![Node Overview showing pods on nodes grouped by zone with the ns:payments filter](headlamp/node-overview/demo.gif)

Node Overview runs here as a standalone app with sample data. [Try it on your cluster](headlamp/node-overview/README.md#standalone-app).

## Freefall for coding agents

The [skill](skills/freefall/SKILL.md) works with Codex, Claude Code and other agents that support `SKILL.md`, including agents running in Orca. It uses an existing [Freefall](https://github.com/walidboulanouar/freefall) installation or MCP connection. See the guides for [Linux and Vicinae](skills/freefall/references/linux.md), [macOS](skills/freefall/references/macos.md), [Windows](skills/freefall/references/windows.md) and [MCP](skills/freefall/references/mcp.md).

With Node.js 22.20+ and the [Skills CLI](https://github.com/vercel-labs/skills), run this command from the repository root.

```sh
npx skills@1.12.2 add . --skill freefall --global --agent codex claude-code
```

To install from GitHub, replace `.` with `karma-git/quiet-llama@<ref>` and choose a branch, tag or commit containing `skills/freefall`. For a manual installation, copy the full directory to `~/.agents/skills/freefall` and link it to `~/.claude/skills/freefall` for Claude Code. Back up any custom installation first.

In a new chat, try “Use Freefall to check which clients are installed. Do not capture the screen.” You can also check the helper from this checkout with Python 3.9+.

```sh
python3 skills/freefall/scripts/freefall_skill.py detect
python3 -B -m unittest discover -s tests/skills -p 'test_freefall.py'
```

## Bitwarden Secrets for coding agents

The [Bitwarden Secrets skill](skills/bws-secrets/SKILL.md) and its `with-secrets` CLI keep `BWS_ACCESS_TOKEN` in the OS keyring (`secret-tool` on Linux, Keychain on macOS) and inject scoped Bitwarden Secrets Manager project secrets directly into child process RAM. See the guides for [Bitwarden setup](skills/bws-secrets/references/bitwarden-setup.md) and [Linux and macOS](skills/bws-secrets/references/platforms.md).

```sh
npx skills@1.12.2 add . --skill bws-secrets --global --agent codex claude-code
python3 -B -m unittest discover -s tests/skills -p 'test_bws_secrets.py'
```

## Contributing

Start with the [developer guide](docs/developers/index.md). The [release guide](RELEASING.md) covers component tags, publishing and migration from the standalone repositories. To change the Wiki, [edit the Markdown sources](docs/developers/wiki.md).
