# 11. Troubleshooting

## Chapter overview
Start with the Istio CLI (`istioctl`) and Kubernetes CLI (`kubectl`) when investigating mesh behavior. A typical case is a new Gateway or VirtualService that fails to route requests as expected.

The main goals are to

- validate and verify an Istio installation
- diagnose installation problems
- inspect Envoy proxy configuration and status.

## Installation Issues

Before installation, check cluster prerequisites and validate the manifest.
```
istioctl x precheck        # Check cluster prerequisites (experimental command)
istioctl validate -f istio-operator.yaml   # Validate the Istio resource
```
In the versions used for these notes, `validate` checks installation values, mesh configuration, tag, revision, hub and ingress or egress gateway names. A typical error looks like this.
```
Error: 1 error occurred:
* IstioOperator//: failed to unmarshall mesh config: unknown field "wrongValue" in istio.mesh.v1alpha1.MeshConfig
```

If installation hangs or times out, inspect the reported error. Use kubectl to check Deployments and pods in `istio-system` for insufficient CPU or memory and Kubernetes networking problems.

### Configuration Issues
Typos and indentation errors are often easy to identify. Istio rejects many malformed configurations when they are submitted.

For an accepted resource that behaves unexpectedly, run `istioctl analyze`.
```
istioctl analyze
```
Run analysis on configuration files before applying them or against the cluster. It can identify deprecated features, invalid annotations, conflicting mTLS policies and unreachable VirtualService rules.

In this example the Gateway selector matches no ingress gateway pod.
```
Error [IST0101] (Gateway default/my-gateway) Referenced selector not found: "app=my-gateway-controller"
```

`istioctl validate` reads YAML files. Its checks include Istio port naming conventions on Kubernetes Services, canonical version and name labels on Deployments and support for the supplied installation configuration.

## Control Plane Logs

When the API accepts a resource but traffic still behaves unexpectedly, check the **istiod** control plane logs. Look for configuration pushes to the data plane and related warnings or errors.

The example uses a syntactically valid ServiceEntry with `resolution: STATIC` and no endpoints.
```json
Push Status: {
  "pilot_eds_no_instances": {
    "outbound|443||api.github.com": {}
  }
}
```

**ControlZ** provides visibility into istiod and controls its logging scopes.
```
istioctl dashboard controlz deployment/istiod.istio-system
```
This command opens a port-forward to istiod and displays a dashboard in the browser. Inspect memory usage, environment, arguments, version and process details. Increase logging for a specific scope if needed. Keep this dashboard local and redact sensitive output.

## Envoy Proxy Status and Configuration

The following five tools help inspect the Envoy configuration that Istio generated.

### `istioctl proxy-status`
Check whether the data plane has received and acknowledged cluster, listener, route and endpoint configuration.
```
istioctl ps
```
```
NAME                                  CLUSTER     CDS          LDS          EDS          RDS          ECDS     ISTIOD                 VERSION
curl-...default                       Kubernetes  SYNCED (0s)  SYNCED (0s)  SYNCED (0s)  SYNCED (0s)  IGNORED  istiod-...              1.26.3
istio-ingressgateway-...istio-system  Kubernetes  SYNCED (3s)  SYNCED (3s)  SYNCED (3s)  IGNORED      IGNORED  istiod-...              1.26.3
```
In this example `RDS: IGNORED` means the ingress gateway has no relevant Gateway configuration. Once the Gateway is applied and acknowledged, the status becomes `SYNCED`. A delayed acknowledgment can show as `STALE`.

### `istioctl proxy-config`
Retrieve listeners, clusters, routes or the full Envoy configuration for one pod. Select a table, YAML or JSON as needed.
```
istioctl pc cluster deploy/httpbin.default
istioctl pc cluster deploy/httpbin.default --port 8000
istioctl pc cluster deploy/httpbin.default --port 8000 -o json
```
The output can identify the associated DestinationRule or the VirtualService behind a route.

### `proxy-config log`
Inspect the log levels of Envoy components in a specific pod.
```
istioctl pc log deploy/httpbin.default
```
Change an individual logger with `--level` in `logger:level` format.
```
istioctl pc log deploy/httpbin.default --level http:debug
```
Separate multiple loggers with commas. Restore the original levels after diagnosis.

### Capturing Network Traffic Using Debug Containers
In a disposable, authorized lab, Kubernetes **ephemeral containers** can help diagnose traffic between a workload and its sidecar. Limit inspection to your own test data.
```
kubectl debug -it $(kubectl get pod -l app=httpbin -ojsonpath='{.items[0].metadata.name}') --image=nicolaka/netshoot --target istio-proxy
```
This starts an ephemeral container with the `nicolaka/netshoot` diagnostic image, targeting the `istio-proxy` container.

The `eth0` interface shows traffic entering and leaving the pod.
```
tcpdump -i eth0
```
The loopback interface `lo` shows local traffic between the proxy and the application.
```
tcpdump -i lo
```

### The Envoy Proxy Dashboard
Open the dashboard for the selected Envoy proxy.
```
istioctl dashboard proxy deploy/httpbin.default
```
The browser displays the proxy configuration, statistics, runtime information and logging controls.

## Chapter Summary
You should now be able to

- validate and verify an Istio installation
- investigate installation problems and inspect Envoy configuration
- use ControlZ to check Istio control plane status.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
