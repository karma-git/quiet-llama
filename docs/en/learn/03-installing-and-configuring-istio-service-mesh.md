# 03. Installing and Configuring Istio Service Mesh

## Chapter overview
This chapter covers installation methods, configuration profiles and the IstioOperator API for configuring the mesh, its components and their Kubernetes resources.

The main goals are to

- choose installation options and profiles
- install Istio with istioctl, kubectl or Helm
- configure mesh, component and Kubernetes settings with the IstioOperator API.

## Installation Options and Profiles

### Installation Options
Three installation paths are covered.

1. **Istio CLI** with `istioctl install`.
2. **Kubernetes CLI** with a manifest produced by `istioctl manifest generate`.
3. **Helm** with the Istio charts.

The **IstioOperator API** describes the installation configuration used by istioctl. The CLI packages Helm charts for CRDs and the control plane. When using Helm directly, configure the individual charts through their values.

> The IstioOperator configuration API is separate from the in-cluster operator. The latter was a Kubernetes controller watching IstioOperator resources to reduce the need to manage several CLI versions. Istio deprecated the in-cluster operator in 1.23 and removed it in 1.24.

### Istio Configuration Profiles
The built-in configuration profiles in `manifests/profiles` provide starting points.

| Profile | Description |
|---|---|
| `ambient` | Ambient mode with istiod and ztunnel |
| `default` | istiod and istio-ingressgateway with default settings. A starting point for production and primary clusters |
| `demo` | istiod, ingress and egress gateways, increased tracing and access logging |
| `empty` | No components enabled, useful for a custom installation |
| `minimal` | Default settings without istio-ingressgateway |
| `openshift` | OpenShift configuration including Istio CNI |
| `preview` | Default settings plus experimental features |
| `remote` | Formerly called external. Intended for a remote cluster managed by an external control plane |

Start with the closest profile and override the settings that need to change.

### Option 1: Installing with Istio CLI
The CLI offers extensive validation, diagnostics and customization.

```
istioctl install
istioctl install -f my-operator-resource.yaml   # Multiple -f files overlay from left to right
istioctl install --set profile=demo             # Override a single value
```
Upgrades can require multiple versions of istioctl. Some settings depend on the target Kubernetes environment.

### Option 2: Installing with Kubernetes CLI
```
istioctl manifest generate --set profile=minimal > minimal-profile.yaml
kubectl apply -f minimal-profile.yaml --prune --all
```
The generated manifest uses the IstioOperator API. Applying it with kubectl provides less validation and fewer diagnostics than `istioctl install`.

### Option 3: Installing with Helm
Istio publishes separate Helm charts.

- **Base chart** (`istio/base`) installs cluster-wide CRDs first.
- **CNI chart** (`istio/cni`) installs the optional network plugin. In the example it precedes istiod.
- **Istiod chart** (`istio/istiod`) — control plane
- **Gateway chart** (`istio/gateway`) can be installed repeatedly for ingress and egress gateways.
- **Ztunnel chart** (`istio/ztunnel`) installs ztunnel for ambient mode.

The installation order in these notes is base → optional CNI → istiod → optional gateway. The istiod chart installs the control plane separately from the gateway.

> Istio also supports on-demand gateway provisioning with the Kubernetes Gateway API. This can replace a separate static gateway installation.

Inspect or override chart values using the following commands.
```
helm show values istio/istiod
helm install istiod istio/istiod -n istio-system --values values.yaml
```

## Istio Operator API

The IstioOperator API describes the installation and component configuration in three sections.

1. **Global mesh configuration** (`meshConfig`)
2. **Components configuration** (`components`)
3. **Pass-through configuration to Helm templates** (`values`)

Prefer `components` or `meshConfig` when a setting is available there. Reserve `values` for direct chart overrides.

Other top-level fields include `profile`, `hub`, `tag`, `namespace` and `revision`.

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
metadata:
  name: myoperator
spec:
  profile: demo
  tag: 1.21.1
  hub: docker.io/istio
  components: ...
  meshConfig: ...
  values: ...
```

### Section 1: Global Mesh Configuration (`meshConfig`)
This section sets mesh-wide defaults for Envoy proxies and related behavior.

- Connection timeouts, TCP keepalive
- Envoy listener ports for inbound and outbound traffic
- HTTP headers to add or change
- Proxy container image
- Envoy runtime configuration
- Additional proxy environment variables
- Tracing options

Override individual proxies with the `proxy.istio.io/config` pod annotation. Other mesh settings include access logs, outbound traffic policy, mTLS and TLS, extension providers and discovery selectors.

```yaml
spec:
  profile: default
  meshConfig:
    accessLogFile: /dev/stdout
    outboundTrafficPolicy:
      mode: REGISTRY_ONLY
    trustDomain: solo.io
    defaultConfig:
      meshId: solo-mesh
      drainDuration: 20s
```

### Section 2: Components Configuration (`components`)
The following types describe the desired state of Istio components.

- **BaseComponentSpec** (`base`) renders CRDs into the resulting YAML. It is normally enabled for local control plane profiles.
- **ComponentSpec** configures `pilot`, `cni`, `ztunnel` and `istiodRemote`. Common fields include namespace, image hub and tag, and Kubernetes resources.
- **GatewaySpec** appears in the `ingressGateways` and `egressGateways` arrays. It adds a gateway `name` and `labels` for its Kubernetes Service.

> The next chapter covers provisioning gateways through the Kubernetes Gateway API.

This example defines multiple ingress gateways.
```yaml
spec:
  profile: demo
  components:
    egressGateways:
      - name: istio-egressgateway
        enabled: false
    ingressGateways:
      - name: istio-ingressgateway
        enabled: false
      - name: app-gateway
        enabled: true
        namespace: my-app
        label:
          appgateway: my-app
      - name: internal-gateway
        enabled: true
        namespace: internal
        label:
          gatewayType: internal
```
With the `empty` profile, gateways start disabled. Explicitly enable `pilot` and `base` for a control plane.

The `k8s` field uses Kubernetes API definitions to set replica counts, Pod and Service annotations, image pull policy, tolerations and environment variables.
```yaml
ingressGateways:
  - name: app-gateway
    enabled: true
    namespace: my-app
    k8s:
      replicaCount: 2
      env:
        - name: MY_VARIABLE
          value: "somevalue"
  - name: internal-gateway
    k8s:
      service:
        ports:
          - name: http-internal
            port: 5000
            targetPort: 5000
```
The ingress configuration in this example includes ports 15021, 80, 443 and 15443. Check health and traffic ports when overriding the service.

### Section 3: Pass-through Configuration (`values`)
The `values` field passes settings straight to the Helm charts, much like a Helm values file. Prefer typed IstioOperator fields for component and mesh settings when available.

## Lab Exercise
**Lab 3. Installing and Customizing Istio Installation** is a PDF exercise on the course portal. Complete it there independently.

## Chapter Summary
You should now be able to

- describe installs with istioctl, kubectl and Helm
- customize Istio and Kubernetes resources through the IstioOperator API
- prepare a kind cluster, create certificates and install the control plane and ingress gateway separately.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
