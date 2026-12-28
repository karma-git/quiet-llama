# 02. Introduction to Istio Service Mesh

## Chapter overview
This chapter covers the service mesh concept, the sidecar pattern, Istio's architecture and capabilities, proxy injection and traffic redirection.

The main goals are to

- define a service mesh
- identify its components
- describe what Istio does.

## What is a Service Mesh?

A **service mesh** is an infrastructure layer for service-to-service communication. Applications used to handle much of this themselves, with libraries such as Hystrix for circuit breaking and Eureka or Ribbon for discovery and load balancing.

Embedding networking logic in libraries brings several costs.

- Applications need to be rebuilt when a library changes.
- Configuration varies across applications.
- The implementation depends on the application's programming language.
- Consistent behavior across a fleet becomes difficult to enforce and easy to misconfigure.

A service mesh moves this logic into a network of proxies. In the sidecar design each application instance has a nearby proxy. Operators manage networking policy while developers focus on application behavior.

### The Sidecar

Deploying a proxy alongside each application instance is the **sidecar pattern**. It intercepts incoming and outgoing traffic without requiring the application to implement proxy logic. Applications can use different programming languages.

```mermaid
flowchart LR
    subgraph Pod
        direction TB
        Sidecar["Sidecar"]
        App["Application"]
        Sidecar -->|to app| App
        App -->|from app| Sidecar
    end
    In(( )) -->|Inbound traffic| Sidecar
    Sidecar -->|Outbound traffic| Out(( ))

    style In fill:#e6007e,stroke:#e6007e
    style Out fill:#6f2da8,stroke:#6f2da8
```
*Figure 2.1. Inbound traffic (pink) passes through the sidecar on the way to the application. Outbound traffic (purple) passes through it on the way out.*

### The Data Plane
The sidecars together form the **data plane**. Each proxy processes traffic according to configuration delivered by the **control plane**. The control plane has two main tasks.

1. Translate operator configuration into a format the proxies understand.
2. Distribute that configuration to the proxies.

## Istio Service Mesh

Istio is an open source service mesh originally developed by engineers from Lyft, Google and IBM. It is part of the CNCF ecosystem.

### Istio Service Mesh Features
The sidecar data plane uses **Envoy**, an open source proxy originally developed at Lyft. Its request processing pipeline accepts Wasm and C++ filters that can, for example, measure latency and failure rates.

**Istio ambient mesh**, originally contributed by Google and Solo.io, removes the need for a sidecar in each pod. Chapter 9 covers this design.

The control plane (istiod) and the Envoy data plane together provide the following capabilities.

- Traffic Management
- Observability
- Security
- Extensibility

### Istio Service Mesh Architecture
The **istiod** binary provides the control plane. It handles

- service discovery across the Kubernetes cluster
- configuration of the data plane
- workload certificate management.

Operators submit YAML using Istio custom resources. The control plane validates the configuration, translates it into Envoy configuration and distributes it to the data plane.

## Validating the Configuration and Injecting Sidecars

### Automatically Injecting Sidecars
Istio uses two types of Kubernetes admission webhook.

- The **validating webhook** checks Istio configuration.
- The **mutating webhook** adds sidecar proxies to new pods.

Label a namespace `istio-injection=enabled` to enable automatic injection for new pods. Existing pods need to be recreated for injection.

Two settings affect this behavior.

- At pod level, `sidecar.istio.io/inject: false` can opt a pod out even when namespace injection is enabled.
- The `istio.io/rev` label selects a revision for control plane upgrades. If `istio-injection=enabled` is also present, it takes precedence and chooses the default revision. Check the labels when multiple control planes coexist.

### Manually Injecting Sidecars
`istioctl kube-inject` takes a Deployment manifest and returns YAML with a sidecar. It accepts custom injection and mesh configuration. Repeat the command with the matching CLI for each Istio release.

The `istio-sidecar-injector` ConfigMap in `istio-system` contains injection templates. The experimental `inject.istio.io/templates` annotation selects custom templates for individual pods.

## Sidecar Traffic Redirection

### Sidecar Traffic Redirection
In sidecar mode the pod network must redirect incoming and outgoing traffic to the sidecar transparently.

In a standard injection setup the **istio-init** container runs before the other containers. It installs routes and iptables rules inside the pod's network namespace to redirect traffic.

This init container needs the `NET_ADMIN` and `NET_RAW` capabilities. Allowing these capabilities can require elevated workload permissions.

The **Istio CNI plugin** can perform the same network setup in place of `istio-init`, avoiding the need to grant those capabilities to each workload.

### Ports Used by the Sidecar
Reserve the Envoy ports so that application listeners do not conflict with the proxy.

The main interception ports are

- **15006** for inbound traffic redirected by iptables
- **15001** for outbound application traffic before it goes to the destination.

```mermaid
flowchart LR
    In((Inbound)) -->|"① iptables"| IPT["iptables rules"]
    IPT -->|"②"| P1["Envoy :15006"]
    P1 -->|"③"| App["Application :8000"]

    App -.->|"① outbound request"| IPT2["iptables rules"]
    IPT2 -->|"②"| P2["Envoy :15001"]
    P2 -->|"③"| Out((Destination))
```
*In the inbound path (pink), iptables intercepts a request for port 8000 (1) and sends it to Envoy on 15006 (2). Envoy runs the filters and forwards it to the application on port 8000 (3). On the outbound path (purple), iptables intercepts the request (1), redirects it to 15001 (2) and Envoy sends it to the destination (3).*

Other reserved ports include the Envoy administration port (15000), ambient HBONE ports (15008 and 15009), telemetry (15020) and health checks (15021).

## Chapter Summary
You should now be able to

- define a service mesh
- describe sidecar interception
- explain the core features and architecture of Istio
- explain how a sidecar gets injected.

## Knowledge Check
Complete the optional, ungraded knowledge check independently on the course portal.
