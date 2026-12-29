# Developer guide

Each component has its own build and CI. Start with a clean checkout and run commands from its root unless a guide changes directory.

```sh
git clone https://github.com/karma-git/quiet-llama.git
cd quiet-llama
```

| Change | Guide | Quick feedback |
| --- | --- | --- |
| Node layout, pod filters or a Traefik view | [Headlamp plugins](headlamp.md) | Component tests, TypeScript, lint and build |
| Universal application chart, routes, or schema | [Helm App](helm-app.md) | Lint, render tests, schema guardrails, and package |
| Kubernetes manifest rendering | [Helm Extra](helm-extra.md) | Lint and render a sample values file |
| Desktop launcher or Brain control | [Vicinae](vicinae.md) | Vitest with fake processes |
| Agent routing, platform support or MCP | [Agent Skills](skills.md) | Python unit tests on Linux, macOS and Windows |
| Documentation | [Wiki](wiki.md) | Check page links and preview the Wiki |
| A published version | [Release process](../../RELEASING.md) | Match component, tag and package version |

## Before opening a pull request

1. Keep changes and lockfiles scoped to the component. Include a regression test for behavior changes.
2. Run the checks listed for that component. Use a disposable environment for live integrations.
3. Update the user-facing example. Remove credentials, private window titles and cluster details from logs and screenshots.
4. Describe what changed, how to reproduce the result and which checks you ran. Publish a release separately once the change lands.

[User guide](../users/index.md) · [Learn Istio](../learn/index.md)
