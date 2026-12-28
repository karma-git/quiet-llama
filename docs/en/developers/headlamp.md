# Developing Headlamp plugins

Use Node.js 22 to match CI. Install dependencies in the plugin directory. Each block below starts in the repository root.

## Node Overview

[Node Overview](../../../headlamp/node-overview/README.md) is an npm workspace. Keep data conversion, canvas layout, filtering and rendering in [core](../../../headlamp/node-overview/packages/core). The [Headlamp plugin](../../../headlamp/node-overview/packages/headlamp-node-overview) and the [standalone app](../../../headlamp/node-overview/packages/app) share that code. Examples for in-cluster delivery live under [deploy](../../../headlamp/node-overview/deploy).

```sh
cd headlamp/node-overview
npm ci
if [ ! -d packages/headlamp-node-overview/node_modules ]; then
  ln -s ../../node_modules packages/headlamp-node-overview/node_modules
fi
npm test
npm run plugin:tsc
npm run plugin:lint
npm run plugin:build
npm run build
```

The symlink lets the Headlamp CLI find hoisted dependencies. Use `npm run plugin:start` for plugin development. To develop the standalone view, check your cluster context, then run `kubectl proxy --port=8001` and `npm run dev` in separate terminals. Vite forwards `/api` and `/apis` to the proxy.

## Traefik

The [Traefik plugin](../../../headlamp/traefik/README.md) has its own lockfile. Test route matching independently of live metrics. Check an empty result and a missing pod proxy permission when changing the Overview.

```sh
cd headlamp/traefik
npm ci
npm run tsc
npm run lint
npm test
npm run build
```

Use `npm start` to watch changes with Headlamp Desktop. If it loads too many contexts, start it with a smaller kubeconfig. See the [CI for Node Overview](../../../.github/workflows/headlamp-node-overview.yml), [CI for Traefik](../../../.github/workflows/headlamp-traefik-plugin.yml) and [release guide](releases.md).
