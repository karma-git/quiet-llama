# 07. Observability in Istio

## Chapter overview
This chapter covers logs, metrics, distributed tracing and tools that make the mesh observable.

The main goals are to explain

- how Istio collects metrics
- which tools participate
- how to customize metrics
- how distributed tracing works.

## How Observability Data is Collected

Envoy can observe the traffic that passes through it. Proxies emit traces, access logs and statistics about inbound and outbound connections, requests, circuit breaking and fault injection.

Istio uses **extension providers** for metrics, tracing and access logs. Declare providers in the `meshConfig` section of IstioOperator, then reference and configure them in a **Telemetry** resource.

- **Metrics** use **Prometheus** by default. Grafana and Kiali can visualize the results.
- **Distributed tracing** can use backends such as Zipkin, Datadog, SkyWalking and OpenTelemetry. Install a backend, define its provider in `meshConfig` and configure the Telemetry resource.

Install the telemetry backends separately. The Istio distribution includes demo deployments for Prometheus, Grafana, Jaeger, Kiali and Loki under `samples/addons`. For production, follow the integration documentation for your release.

## Metrics in Istio

### Proxy-level Metrics
Istio collects a small set of proxy-level metrics by default to limit proxy overhead and load on the backend. You can adjust that selection.

Table 7.1 lists default collection keys from the example.

| Key | Description | Example statistic |
|---|---|---|
| `cluster_manager` | Upstream cluster statistics | `envoy_cluster_manager_active_clusters` |
| `listener_manager` | Listener discovery service updates | `envoy_listener_manager_lds_update_success` |
| `server` | Envoy uptime, memory and version | `envoy_server_memory_allocated` |
| `cluster.xds-grpc` | Detailed statistics labeled by cluster name | `envoy_cluster_circuit_breakers_default_cx_open{cluster_name="xds-grpc"}` |

### Customizing Proxy-level Metrics
The Envoy bootstrap configuration can specify an **inclusion or exclusion list** for statistics. Select one list and match entries by prefix, suffix, exact string or regular expression.

```
istioctl proxy-config bootstrap [pod_name]   # Inspect the proxy bootstrap configuration
```

Envoy cluster statistics use the form `cluster.[cluster_name].[statistics_name]`. Istio builds the cluster name from traffic direction, port, optional subset and service name.
```
cluster.outbound|8000||backend.default.svc.cluster.local.upstream_cx_total
```

Two configuration scopes are available.

1. **Mesh-wide**, with `proxyStatsMatcher` in IstioOperator.
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    defaultConfig:
      proxyStatsMatcher:
        inclusionRegexps:
          - ".*upstream_cx_.*"
```

2. **Per proxy**, with the `proxy.istio.io/config` annotation.
```yaml
metadata:
  annotations:
    proxy.istio.io/config: |-
      proxyStatsMatcher:
        inclusionRegexps:
          - ".*upstream_cx_.*"
```
For suffix or prefix matching, use `inclusionSuffixes` or `inclusionPrefixes`.

### Service-Level and Control Plane Metrics
Istio adds service metrics for latency, traffic, errors and saturation. For example, `istio_requests_total` is a **counter** with labels such as `destination_app`, `response_code`, `source_app` and `connection_security_policy`.

Three common metric types serve different purposes.

- A **counter** increases monotonically between resets, as with a request count.
- A **gauge** can rise and fall, as with memory use, CPU use or free disk space.
- A **histogram** groups values into buckets. For example, `istio_request_duration_milliseconds` can be used to estimate latency percentiles.

Standard metric names and labels make it possible to compare services and reuse dashboards.

Control plane metrics include `pilot_total_xds_rejects` for rejected xDS responses, `pilot_services` for known services and `pilot_xds_push_time`. The Grafana add-on includes an Istio Control Plane Dashboard.

### Customizing service metrics with Telemetry
The **Telemetry** resource controls which metrics to generate and how to label them. It can apply to the entire mesh, a namespace or a specific workload.

```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: metrics
  namespace: istio-system
spec:
  metrics:
    - providers:
        - name: prometheus
      overrides:
        - match:
            metric: REQUEST_COUNT
          tagOverrides:
            destination_port:
              value: "string(destination.port)"
            request_host:
              value: "request.host"
```
In an installation whose root namespace is `istio-system`, a selector-free policy there applies across the mesh.

### Creating an override

1. Select the metric with `match.metric` or specify a `customMetric` without Istio's built-in name validation.
2. Set `mode` to `SERVER`, `CLIENT` or `CLIENT_AND_SERVER` for inbound, outbound or both directions.
3. Use `tagOverrides` with a label name and a CEL expression over Envoy attributes. The default `UPSERT` adds or updates a tag. Use `REMOVE` to delete it.

The following example removes labels.
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: remove-labels
spec:
  metrics:
    - providers:
        - name: prometheus
      overrides:
        - match:
            metric: REQUEST_COUNT
          tagOverrides:
            response_code:
              operation: REMOVE
            request_protocol:
              operation: REMOVE
```
> Consolidate overrides at each scope. Avoid overlapping Telemetry resources selecting the same workload or multiple selector-free policies in a namespace.

### Upstream and Downstream Peers
Expressions can reference peer metadata such as pod name, namespace, labels, workload name and Istio version. Use `upstream_peer` for outbound and `downstream_peer` for inbound traffic.

For a call from pod A to pod B, the proxy in A sees B as its upstream peer. The proxy in B sees A as its downstream peer. The `reporter` label distinguishes `source` (A) from `destination` (B).

### Envoy's Administrative UI
Each Envoy proxy offers an administrative interface with statistics.
```
istioctl dashboard proxy [pod-name].[pod-namespace]
```
Statistics are available at `/stats` and `/stats/prometheus`.

## Distributed Tracing

A distributed trace follows a request through several microservices so you can identify where latency accumulates.

Envoy can generate an identifier for a request and propagate it in `x-request-id`. The course discusses integrations including Zipkin, Jaeger, Lightstep and the OpenCensus Agent.

### Propagating trace headers
For spans from different proxies to form one trace, each application must carry the incoming trace context into its outgoing calls. This lets the next proxy continue the same trace.

Propagate `x-request-id` and the headers expected by the configured tracer. The Zipkin, Jaeger, OpenCensus Agent and Stackdriver examples use B3 multiple headers.

- `x-b3-traceid`
- `x-b3-spanid`
- `x-b3-parentspanid`
- `x-b3-sampled`
- `x-b3-flags`

Other integrations such as Datadog and Lightstep use different headers. Some client libraries propagate them automatically.

### Customizing Distributed Tracing
For a new installation, declare an extension provider in IstioOperator.
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    enableTracing: true
    defaultConfig:
      tracing: {}
    extensionProviders:
      - name: localtrace
        zipkin:
          service: zipkin.istio-system.svc.cluster.local
          port: 9411
```
For an existing installation, the example configures `extensionProviders` in the `istio` ConfigMap in `istio-system`.

Use Telemetry to configure sampling and custom tags.
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: mesh-default
  namespace: istio-system
spec:
  tracing:
    - providers:
        - name: localtrace
      customTags:
        sometag:
          literal:
            value: my-value
        header_value_tag:
          header:
            name: x-user
            defaultValue: unknown
        env_value_tag:
          environment:
            name: PYTHON_VERSION
      randomSamplingPercentage: 100
```
In this example `randomSamplingPercentage: 100` selects every request for tracing. Tag values can be literals, request headers with a fallback or environment variables. A missing variable can leave the tag unset. Select traffic direction with `CLIENT`, `SERVER` or `CLIENT_AND_SERVER`.

## Logs

**Envoy access logging** writes entries to standard output in the `istio-proxy` container. Read them with `kubectl logs`.

Here is an example entry from Bookinfo.
```
[2024-01-25T23:00:43.001Z] "GET / HTTP/1.1" 200 - via_upstream - "-" 0 1683 3 2 "-" "curl/8.2.1" "0781918d-2349-9de7-b154-28e03d4c2224" "productpage:9080" "10.244.0.15:9080" inbound|9080|| 127.0.0.6:50011 10.244.0.15:9080 10.244.0.18:39774 outbound_.9080_._.productpage.default.svc.cluster.local default
```
Configure the log format with a template containing placeholders such as `%START_TIME%`, `%RESPONSE_CODE%` and `%DURATION%`.

With the default profile in these notes, enable access logging explicitly through Telemetry.
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: mesh-default
  namespace: istio-system
spec:
  accessLogging:
    - providers:
        - name: envoy
```
CEL expressions can filter log entries.
```yaml
spec:
  accessLogging:
    - providers:
        - name: envoy
      filter:
        expression: "response.code >= 500"
```

### Logging Extension Providers

- `envoyFileAccessLog` — Envoy file access log
- `envoyHttpAls` — Envoy HTTP access logging service
- `envoyTcpAls` — Envoy TCP access logging service
- `envoyOtelAls` — Envoy OpenTelemetry access logging service

Define the provider in `meshConfig.extensionProviders` in IstioOperator or through the `istio` ConfigMap.
```yaml
meshConfig:
  extensionProviders:
    - name: envoyfilelog
      envoyFileAccessLog:
        path: /var/log/mylog.txt
        logFormat:
          text: "%RESPONSE_CODE%:path=%REQ(:path)%"
```
Reference the provider in Telemetry. This example keeps only 404 responses.
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: namespace-default
  namespace: default
spec:
  accessLogging:
    - providers:
        - name: envoyfilelog
      filter:
        expression: "response.code = 404"
```

## Lab Exercise
**Lab 7. Observing Traffic in Prometheus, Grafana, Jaeger, and Kiali** is a PDF exercise on the course portal.

## Chapter Summary
You should now be able to

- explain how Istio collects metrics and which tools it uses
- customize metrics for an application
- explain distributed tracing
- adjust metrics with the Telemetry resource.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
