# User guide

Pick a task. Each guide lists its own prerequisites. You can install one component without setting up the rest of the repository.

## Kubernetes

| I want to… | Start here |
| --- | --- |
| Choose a Headlamp plugin and check permissions | [Headlamp](headlamp.md) |
| Find pods without requests or spot a crowded node | [Node Overview](../../headlamp/node-overview/README.md) |
| Find the IngressRoute behind a URL or check 5xx responses | [Traefik](../../headlamp/traefik/README.md) |
| Deploy a single-process service with appkit defaults, routes, and migrations | [Helm App](../../charts/app/README.md) |
| Deploy a few manifests from a values file | [Helm Extra](../../charts/extra/README.md) |
| Build a disposable cluster and expose Headlamp through Istio | [Istio lab](../../notes/istio/labs/1-istio-k3d/README.md) |

## Desktop automation

[Audio Recorder](../../vicinae/audio-recorder/README.md) lets you start a Linux microphone recording in Vicinae or a coding agent and stop it from either interface. You can also transcribe saved files with a local whisper.cpp model.

[Freefall for Vicinae](../../vicinae/freefall/README.md) is a Linux launcher. [Freefall Agent Skill](freefall.md) connects a coding agent to an existing Freefall installation. Both can use the same local Brain. Install either one or both.

For your first check, run `detect` in the skill guide. A real dry run may share the screen. To stop a Linux client from Vicinae, choose **Freefall: Stop Agent** and check the run status in **Control Center**.

[Linux](../../skills/freefall/references/linux.md) · [macOS](../../skills/freefall/references/macos.md) · [Windows](../../skills/freefall/references/windows.md) · [MCP](../../skills/freefall/references/mcp.md)

## Secrets management

[Bitwarden Secrets Agent Skill](bws-secrets.md) pairs the `bws` CLI with `with-secrets` so coding agents run commands with scoped project secrets injected into child process RAM while `BWS_ACCESS_TOKEN` stays in the OS keyring.

[Bitwarden setup](../../skills/bws-secrets/references/bitwarden-setup.md) · [Linux and macOS](../../skills/bws-secrets/references/platforms.md)

[Developer guide](../developers/index.md) · [Learn Istio](../learn/index.md)
