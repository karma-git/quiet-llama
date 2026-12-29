# Helm App

The `app` Helm chart deploys single-process services on Kubernetes with `appkit`-first defaults, a five-port North-South/East-West contract, hardened pod security, Traefik and Gateway API routes, Argo CD `PreSync` database migrations, Bitnami Sealed Secrets, and a Bitnami-style `tpl` `extraDeploy` escape hatch.

Non-Go and custom workloads work with the same chart by setting `appkitDefaults: false` and overriding `command`, `args`, `ports`, and `probes`.

## Quick start

Save this minimal values file as `my-values.yaml`. Only `image.repository` is required by [values.schema.json](values.schema.json).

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
helm upgrade --install orders oci://ghcr.io/karma-git/charts/app --version 0.4.0 -f my-values.yaml
```

## Five-port contract

When `appkitDefaults: true` (the default), the chart wires the service ports and corresponding environment variables (`HTTP_PORT`, `GRPC_PORT`, `HTTP_INTERNAL_PORT`, `MCP_PORT`, `ADMIN_PORT`, `SHUTDOWN_TIMEOUT`, `SHUTDOWN_DELAY`, `SERVICE_NAME`, `SERVICE_VERSION`, and `OTEL_SERVICE_NAME`).

| Port | Service port name | `appProtocol` | Default | Purpose |
| --- | --- | --- | --- | --- |
| `8080` | `http` | `http` | Enabled | Public HTTP/REST traffic (`routes.public`). |
| `8081` | `grpc` | `grpc` | Enabled | Internal gRPC `h2c` traffic (`routes.grpc`). |
| `8082` | `http-internal` | `http` | Enabled | Internal HTTP/REST and webhook traffic (`routes.internal`). |
| `8083` | `mcp` | `http` | Disabled | Opt-in Streamable HTTP `/mcp` traffic (`routes.mcp`, sets `MCP_ENABLED=true`). |
| `9090` | `admin` | `http` | Enabled | Cluster-internal `/healthz`, `/readyz`, and `/metrics` probes and `ServiceMonitor`. |

## Key capabilities

- **Pluggable workloads:** Set `workload.kind` to `Deployment` (default), `Rollout` (Argo Rollouts), `StatefulSet`, `DaemonSet`, `Job`, or `CronJob`. Batch workloads (`Job` and `CronJob`) automatically omit the `Service`, `ServiceMonitor`, probes, and ports unless explicitly overridden.
- **Routing:** Each enabled contour (`routes.public`, `routes.internal`, `routes.grpc`, `routes.mcp`) renders a Traefik `IngressRoute` by default, or a Gateway API `HTTPRoute`/`GRPCRoute` when `gatewayRef` is supplied. `routes.public` cannot share a `Gateway` with internal, gRPC, or MCP routes. Set `routes.ingress.enabled: true` for standard Kubernetes `Ingress`.
- **Immutable images and migrations:** `image.digest` (`sha256:...`) takes precedence over `image.tag`. Enabling `migration.enabled: true` creates an Argo CD `PreSync` Hook `Job` that runs `migrate up` by default (or custom `migration.command` / `migration.args`) with optional isolated `migration.serviceAccountName` and `migration.secretFiles`.
- **Secrets without plaintext:** Reference existing Secrets via `secretFiles` (mounted `0400` read-only under `/var/run/secrets/app/<secretName>/<key>`) or `envFromSecrets`, or embed `kubeseal` ciphertext under `sealedSecrets` (`encryptedData` only; plaintext `data` and `stringData` are rejected by JSON Schema).
- **Security baseline:** Runs non-root (`65532`), `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, drops `ALL` capabilities, sets `RuntimeDefault` seccomp, disables `automountServiceAccountToken`, enforces `ClusterIP` Services, renders a default-deny `NetworkPolicy`, and supports Istio Ambient L4 `AuthorizationPolicy` rules.
- **Escape hatch:** `extraDeploy` accepts YAML objects or raw Helm template strings rendered with `tpl`, and can reuse chart helpers such as `app.fullname` and `app.podTemplate`. Treat `extraDeploy` values as trusted template code.

[Develop and test the chart](../../docs/developers/helm-app.md)
