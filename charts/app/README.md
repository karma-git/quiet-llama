# Helm App

The `app` Helm chart deploys single-process services on Kubernetes with cluster-agnostic, secure-by-default baselines (`PodSecurity`, `ClusterIP`, default-deny `NetworkPolicy`), `appkit`-first five-port conventions, Traefik and Gateway API routes, pre-deployment migration jobs, Bitnami Sealed Secrets, and a Bitnami-style `tpl` `extraDeploy` escape hatch.

Non-Go and custom workloads work cleanly with the same chart by setting `appkitDefaults: false`, which disables automatic `args: ["serve"]`, default ports, default probes, and default environment variables so you only declare what the container needs.

## Quick start

Save this minimal values file as `my-values.yaml`. [values.schema.json](values.schema.json) requires `image.repository` and at least one of `image.tag` or `image.digest` (implicit `:latest` is rejected).

```yaml
image:
  repository: ghcr.io/example-org/orders
  tag: v1.0.0

migration:
  enabled: true

routes:
  tlsSecretName: orders-tls
  public:
    enabled: true
    hostnames:
      - api.example.com
    pathPrefix: /v1/orders
  internal:
    enabled: true
    hostnames:
      - orders.internal.example.com
  grpc:
    enabled: true
    hostnames:
      - orders-grpc.internal.example.com

secretFiles:
  - env: POSTGRES_DSN_FILE
    secretName: orders-db
    key: dsn

env:
  LOG_LEVEL: info
```

Render the manifests locally and confirm the Kubernetes context before installing.

```sh
helm template orders ./charts/app -f my-values.yaml
kubectl config current-context
helm upgrade --install orders ./charts/app -f my-values.yaml
```

Once published to GitHub Container Registry, install the chart from OCI.

```sh
helm upgrade --install orders oci://ghcr.io/karma-git/charts/app --version 0.0.1 -f my-values.yaml
```

## Five-port contract (`appkitDefaults`)

When `appkitDefaults: true` (the default), the chart sets `args: ["serve"]` (unless `args` is overridden, including `args: []`), enables the standard ports and probes below, and injects `SERVICE_NAME`, `SERVICE_VERSION`, `HTTP_PORT`, `GRPC_PORT`, `HTTP_INTERNAL_PORT`, `MCP_PORT`, `ADMIN_PORT`, `SHUTDOWN_TIMEOUT`, `SHUTDOWN_DELAY`, and `OTEL_SERVICE_NAME`. Environment variables are deduplicated with precedence `env` > `secretFiles` > `appkitDefaults`.

| Port | Service port name | `appProtocol` | Default (`appkitDefaults: true`) | Purpose |
| --- | --- | --- | --- | --- |
| `8080` | `http` | `http` | Enabled | Public HTTP/REST traffic (`routes.public` / `routes.ingress`). |
| `8081` | `grpc` | `grpc` | Enabled | Internal gRPC `h2c` traffic (`routes.grpc`). |
| `8082` | `http-internal` | `http` | Enabled | Internal HTTP/REST and webhook traffic (`routes.internal`). |
| `8083` | `mcp` | `http` | Disabled | Opt-in Streamable HTTP `/mcp` traffic (`routes.mcp`, sets `MCP_ENABLED=true`). |
| `9090` | `admin` | `http` | Enabled | Cluster-internal `/healthz`, `/readyz`, and `/metrics` probes and optional `ServiceMonitor`. |

When `appkitDefaults: false`, all default ports, probes, and `args` are disabled unless explicitly enabled (`enabled: true`) or provided. Portless workloads omit the Kubernetes `Service` automatically.

## Routing and NetworkPolicy

- **Traefik `IngressRoute` (default for `routes.{public,internal,grpc,mcp}`):** Each route defaults to `entryPoints: ["websecure"]` and `tls: true` (falling back to `routes.tlsSecretName` or `{}`). Override per route with `entryPoints`, `tlsSecretName`, `tls: false` (for plain HTTP `web` or tunnel scenarios), a Traefik TLS map (for example `tls: { certResolver: letsencrypt }`), and `middlewares: [{ name, namespace }]`. Customize the Traefik `NetworkPolicy` peer via `networkPolicy.traefik` (defaults to namespace `traefik` and pod label `app.kubernetes.io/name: traefik`).
- **Gateway API:** Supply `gatewayRef` on a route to render a `gateway.networking.k8s.io/v1` `HTTPRoute` or `GRPCRoute` instead of a Traefik `IngressRoute`. `routes.public` cannot share a `Gateway` with `internal`, `grpc`, or `mcp` routes.
- **Standard Kubernetes `Ingress`:** Set `routes.ingress.enabled: true` to expose the `http` port through a standard `networking.k8s.io/v1` `Ingress`. Because `networkPolicy.enabled` defaults to `true` (default-deny ingress), configure `networkPolicy.ingressController` (or custom `networkPolicy.ingress` rules) so your Ingress controller can reach the pods:

```yaml
routes:
  ingress:
    enabled: true
    className: nginx
    hosts:
      - host: web.example.com
        paths:
          - path: /
            pathType: Prefix

networkPolicy:
  ingressController:
    namespace: ingress-nginx
    podLabels:
      app.kubernetes.io/name: ingress-nginx
```

## Key capabilities

- **Cluster-agnostic defaults:** Only standard Kubernetes resources (`ServiceAccount`, `Deployment`, `Service`, `NetworkPolicy` with DNS egress) render by default. External CRDs and stack integrations are opt-in: `metrics.enabled: false` (`ServiceMonitor`), `networkPolicy.allowAmbientHbone: false`, `networkPolicy.allowIstiod: false`, `authorizationPolicy.enabled: false`, and `backstage.kubernetesId: ""` (renders `backstage.io/kubernetes-id` only when set).
- **Pluggable workloads:** Set `workload.kind` to `Deployment` (default), `Rollout` (Argo Rollouts), `StatefulSet`, `DaemonSet`, `Job`, or `CronJob`. Batch workloads (`Job` and `CronJob`) omit the `Service`, `ServiceMonitor`, probes, and ports automatically.
- **Immutable images and migrations:** `image.digest` (`sha256:...`) takes precedence over `image.tag`. Enabling `migration.enabled: true` renders a migration `Job` running `migrate up` by default (or custom `migration.command` / `migration.args`) with optional isolated `migration.serviceAccountName` and `migration.secretFiles`. Set `migration.hook` to `helm` (default: `helm.sh/hook: pre-install,pre-upgrade`, supported by both Helm and Argo CD), `argocd` (`PreSync`), or `none`. Migration pods preserve selector labels so they inherit the chart's `NetworkPolicy`.
- **Secrets without plaintext:** Reference existing Secrets via `secretFiles` (mounted `0400` read-only under `/var/run/secrets/app/<secretName>/<key>`) or `envFromSecrets`, or embed `kubeseal` ciphertext under `sealedSecrets` (`encryptedData` only; plaintext `data` and `stringData` are rejected by JSON Schema).
- **Security baseline:** Runs non-root (`65532`), `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, drops `ALL` capabilities, sets `RuntimeDefault` seccomp, disables `automountServiceAccountToken`, and restricts `Service.type` to `ClusterIP`.
- **Escape hatch:** `extraDeploy` accepts YAML objects or raw Helm template strings rendered with `tpl`, and can reuse chart helpers such as `app.fullname` and `app.podTemplate`. Treat `extraDeploy` values as trusted template code.

[Develop and test the chart](../../docs/developers/helm-app.md)
