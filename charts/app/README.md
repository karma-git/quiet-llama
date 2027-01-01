# Helm App

Chart **0.1.0** targets [AppKit Go v0.1.0](https://github.com/karma-git/appkit-go/tree/v0.1.0). The default Deployment runs a single binary with `serve`. It needs no optional CRDs, telemetry, database, broker or cache. **Enable only listeners registered by your binary.** Setting a port in Helm cannot start a server.

## Deploy a core service or worker

Save as `my-values.yaml` and replace the image with yours. Use an image whose entrypoint invokes the binary directly so it receives SIGTERM.

```yaml
image:
  repository: ghcr.io/example-org/orders
  tag: v1.0.0
```

```sh
helm template orders ./charts/app -f my-values.yaml
helm upgrade --install orders ./charts/app --kube-context "$TEST_CONTEXT" -f my-values.yaml --wait
```

This renders a Deployment, ServiceAccount and NetworkPolicy. Without a readiness probe, Kubernetes reports a running container as Ready without testing application health. To check dependencies, register an admin server and expose readiness as below.

Use an untagged repository plus a tag or digest. Only `image.digest: sha256:<64 lowercase hex characters>` pins immutable content. It wins over the tag in both the workload and migration Job. A supplied tag still identifies the service version. After publication, use `oci://ghcr.io/karma-git/charts/app --version 0.1.0` in place of the local chart path.

## Deploy HTTP with admin probes

For an application with a public HTTP handler and a separate admin server, use this complete file. It creates a ClusterIP Service. Ingress remains denied by default.

```yaml
image:
  repository: ghcr.io/example-org/orders
  tag: v1.0.0
ports:
  http: {enabled: true}
  admin: {enabled: true}
```

Call `config.LoadBase`, check the loader error and register the two components before `RunCLI`. Use `httpserver.NewServer` with `base.HTTPAddr` and a dedicated public mux. Register `obs.NewAdminServer` with `Addr: base.AdminAddr` and **`Readiness: app.CheckReadiness`**. Without that callback, `/readyz` defaults to success even when critical dependencies fail. See the [working consumer](../../tests/charts/testdata/appkit/main.go).

## SDK and chart contract

| Chart input | Consumer responsibility | Kubernetes effect |
| --- | --- | --- |
| `appkitDefaults: true`, omitted `args` | Pass `os.Args[1:]` to `RunCLI`. Both no arguments and `serve` run registered components. | Sets `args: [serve]`. Explicit `command` and `args` override defaults. `args: []` omits the field, allowing image defaults. |
| `ports.http` → `HTTP_PORT` (8080) | Register public HTTP or explicit public REST bindings. | `http` is the only backend for `routes.public` and `routes.ingress`. |
| `ports.grpc` → `GRPC_PORT` (8081) | Register internal Connect, gRPC and gRPC-Web on the RPC listener. | `grpc` uses `routes.grpc` and Traefik h2c or a GRPCRoute. |
| `ports.httpInternal` → `HTTP_INTERNAL_PORT` (8082) | Register internal HTTP handlers, callbacks or internal REST. | `http-internal` uses `routes.internal` only. |
| `ports.mcp.enabled: true` → `MCP_ENABLED=true`, `MCP_PORT` (8083) | Check the flag and register a dedicated authenticated MCP server. Enforce authorization in the application. | `mcp` can use a separate private `routes.mcp` at `/mcp`. |
| `ports.admin` → `ADMIN_PORT` (9090) | Register admin, wire readiness and provide a gatherer for `/metrics`. | Startup and liveness use `/healthz`, readiness uses `/readyz`. No chart route targets admin. |
| `lifecycle` → `SHUTDOWN_DELAY`, `SHUTDOWN_TIMEOUT` | Pass both loaded values into `appkit.Options`. SIGTERM marks the app unready, then delays, stops components in reverse and finalizes telemetry. | The chart budgets 3s **inside** 25s total, with 30s termination grace. |
| `migration.enabled: true` | Use `RegisterMigrator` before `RunCLI`. `migrate up` bypasses component startup and fails without a migrator. | A separate Job gates install and upgrade in Helm hook mode. |

The SDK supplies address defaults even for unregistered components. In AppKit mode a null or omitted port switch infers HTTP, internal HTTP or gRPC only from its enabled route, and admin only from `metrics.enabled`. These opt-ins assert the corresponding server exists. MCP always requires explicit enablement. An explicit `false` wins. Set `ports.<name>.port` to change the integer across env, Service, pod, policies and routes. Conflicting explicit port env values fail rendering. Set `probes.<name>.enabled: false` to disable any individual check. Custom HTTP probes need an enabled TCP port name or number.

Set **delay < total timeout < termination grace**. Reserve cleanup time after the delay and any application-owned telemetry reserve. Use one nonnegative duration in ms, s or m with up to three decimal places, such as `500ms`, `1.5s` or `1m`. The chart checks the effective env overrides too. The SDK loader defaults to zero delay, while the chart allows three seconds for traffic to drain.

See the pinned [configuration](https://github.com/karma-git/appkit-go/blob/v0.1.0/docs/configuration.md), [runtime](https://github.com/karma-git/appkit-go/blob/v0.1.0/docs/runtime.md) and [exposure matrix](https://github.com/karma-git/appkit-go/blob/v0.1.0/docs/architecture.md#exposure-matrix).

## Routing and access

Add a public Traefik route to the HTTP values above with the following block.

```yaml
routes:
  public:
    enabled: true
    hostnames: [api.example.com]
    pathPrefix: /v1/orders
    tlsSecretName: orders-tls
```

- **Traefik** uses `IngressRoute`, exact DNS hosts and TLS by default. Omit `routes.public.entryPoints` to use `[websecure]`. Enabled Traefik routes reject `null` and `[]`. Set dedicated private `entryPoints` on internal, gRPC and MCP routes. Public and private routes cannot share entrypoints in this release. Ensure only the intended controller serves them. Configure TLS through `routes.tlsSecretName`, per-route `tlsSecretName` or a `tls` map. Use `tls: false` only on a trusted network. Set `middlewares` as required.
- **Gateway API** uses an HTTPRoute or GRPCRoute when a route supplies `gatewayRef: {name: edge, namespace: gateways}`. Choose separate public and private Gateways. The policy matches the Gateway namespace and `gateway.networking.k8s.io/gateway-name` pod label. Confirm that your controller sets that label or add a narrowly scoped `networkPolicy.ingress` rule.
- **Kubernetes Ingress** uses `routes.ingress.enabled`, `className` and `hosts` with `paths`. With NetworkPolicy enabled, set `networkPolicy.ingressController.namespace` and/or `podLabels`, or supply explicit ingress rules.
- **NetworkPolicy** needs an enforcing CNI. By default it permits CoreDNS egress and denies ingress. Traefik peers default to namespace `traefik` and pod label `app.kubernetes.io/name: traefik`. Adjust `networkPolicy.traefik` for your cluster. Allow only the required downstream peers in `networkPolicy.egress`. Policies are additive. Restrict who can create or label pods in trusted namespaces.
- **Monitoring** requires the ServiceMonitor CRD, an admin listener, a Service and a gatherer. `metrics.enabled: true` grants the monitoring namespace TCP access to **all admin paths**. Narrow that peer with `networkPolicy.monitoringPodLabels` and set `networkPolicy.monitoringNamespace`. Keep pprof and API documentation private. Telemetry export is opt-in via `otel.endpoint` and application wiring.
- **Istio** remains opt-in via `networkPolicy.allowAmbientHbone`, `networkPolicy.allowIstiod` and `authorizationPolicy`. Review mesh identities and port rules independently. The chart cannot enforce controller placement, application authentication or which handlers your mux registers.

## Configuration and migrations

The pod runs as UID/GID 65532 with the same `fsGroup`, read-only root filesystem, dropped capabilities, no privilege escalation, RuntimeDefault seccomp and no mounted API token by default. Use synthetic values for tests. Keep plaintext credentials out of values, commands and logs.

```yaml
secretFiles:
  - {env: POSTGRES_DSN_FILE, secretName: orders-runtime, key: dsn}
migration:
  enabled: true
  secretFiles:
    - {env: POSTGRES_DSN_FILE, secretName: orders-ddl, key: dsn}
```

Use this overlay only with a registered migrator. Provision both Secrets and database egress first. Each file mounts read-only at `/var/run/secrets/app/<secretName>/<key>` with mode `0440`. Keep a matching group when overriding pod security settings.

For the same key, `env` overrides `secretFiles`, then generated defaults, then `envFromSecrets` and `envFromConfigMaps`. Generated identity includes `SERVICE_NAME`, `SERVICE_VERSION` and `OTEL_SERVICE_NAME`. Use `env` for non-secret settings only. Audit imported keys and application CLI flags separately. Helm cannot inspect their effective values. AppKit `Secret` and `RequiredSecret` prefer a nonblank `KEY_FILE` over `KEY`, trim trailing CR/LF and report unreadable files through `loader.Err()`. Even an optional Kubernetes mount can leave a selected file unreadable. TLS path settings go directly to their adapters. Optional `sealedSecrets` accepts Bitnami `encryptedData` only.

The migration Job shares the image and security defaults. Its name and generated service identity use a `-migrate` suffix. It takes its own `migration.command`, `args`, `env` and `secretFiles`. It uses the namespace default account or an existing `migration.serviceAccountName`, always with token automount disabled. No workload env imports, extra mounts, init containers, sidecars, probes or listener defaults are inherited.

- `migration.hook: helm` runs before install and upgrade. The migration NetworkPolicy runs first at weight -10, denies ingress and shares the configured egress. Migration labels exclude these pods from workload Services. A failed Job blocks rollout. Inspect the Job and fix the cause before retrying. Helm removes the hook policy on success and replaces prior hooks before retrying. Failed hooks can outlive the release.
- `argocd` emits PreSync resources with the policy at wave -1. Select it only with Argo CD. `none` creates a regular Job without a rollout gate. Manage reruns and immutable Job replacement yourself in that mode.
- Hook inputs, including image pull credentials, must exist before synchronization. A hook cannot rely on the current release's ServiceAccount or SealedSecrets. Supply any namespace baseline policy independently. Allow the CNI time to enforce policy and set the Helm timeout above the migration deadline. Make migrations idempotent and compatible with the previous pods.

## Upgrade from 0.0.1

The pre-1.0 minor bump signals breaking defaults. Re-render complete values before upgrading. Avoid reusing old defaults. To preserve the former four listeners **only for a binary serving all four**, add the following.

```yaml
ports:
  http: {enabled: true}
  grpc: {enabled: true}
  httpInternal: {enabled: true}
  admin: {enabled: true}
```

Move port overrides into `ports`, supply private Traefik entrypoints and verify Gateway peer labels. Review probe targets, shutdown units, Secret group permissions and overrides. Generated Secret volume names now include a hash to avoid truncation collisions. Reference file paths instead of relying on generated volume names. Move migration-specific env and file references into `migration` and provision the hook account and Secrets separately. Plan replacement of any existing immutable batch Job.

Deployment, StatefulSet, DaemonSet and Argo Rollout retain service support. Declare listeners for a chart-managed headless Service or supply an external StatefulSet service name. Job and CronJob need a finite command or args and reject service and listener settings. For non-Go workloads set `appkitDefaults: false` to disable generated args, env, port inference and automatic probes. Explicit ports, `ports.extra` and custom probes still work. Treat `extraDeploy` values as trusted Helm template code.

[Developer checks and cluster fixture](../../docs/developers/helm-app.md)
