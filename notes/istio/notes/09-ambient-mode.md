# 09. Ambient Mode

## Chapter overview
Ambient mode runs a mesh without a sidecar in each pod. **ztunnel** and **waypoint proxies** divide the work of enforcing L4 and L7 policies.

The main goals are to

- describe ambient architecture
- explain its traffic flows
- manage traffic in ambient mode
- use a waypoint proxy for L7 processing.

## What is Ambient Mode?

Ambient mode separates two kinds of work.

- **ztunnel** runs per node and handles mTLS, workload identity and L4 traffic.
- A **waypoint proxy** runs Envoy to process L7 traffic.

This lets teams adopt the mesh incrementally. Sharing proxies can reduce infrastructure overhead. The actual savings depend on traffic and the number of waypoints.

## How is Ambient Mode Different?

In the sidecar design, Envoy intercepts traffic in the pod. An init container can configure the routes and iptables rules on startup. Ambient mode relies on the **Istio CNI plugin** on each node.

For a pod joining the ambient mesh, `istio-cni` and ztunnel cooperate.

1. The CNI agent enters the pod's network namespace and installs traffic redirection rules for the node's ztunnel.
2. It passes a Linux file descriptor for that namespace to ztunnel and requests a local listener inside it.
3. Ztunnel sets up a dedicated proxy instance and listener for the pod. The pod can now participate in the mesh.

Redirection happens in the pod's network namespace, leaving the host's network namespace rules alone. This helps the design coexist with different primary CNI implementations.

## Ztunnel Proxy

**Ztunnel** is a Rust proxy that handles mTLS, authentication, L4 authorization and telemetry for traffic to and from ambient workloads.

A **DaemonSet** places an instance on each participating node. Ztunnels communicate over **HBONE** (HTTP-Based Overlay Network Environment). HTTP CONNECT tunnels TCP traffic on port **15008**. The mTLS connection uses mesh workload certificates with SPIFFE identities.

On startup, ztunnel connects to the control plane for information about local and remote workloads, including namespaces, IPs, workload names, service accounts and L4 authorization policies. It uses this information to enforce policy.

## Waypoint Proxy

Ztunnel processes connections at L4. When a workload needs L7 traffic management or authorization, an optional **waypoint proxy** runs Envoy to inspect requests.

Examples include matching request attributes, injecting faults for testing and authorizing an HTTP method or path.

Create a waypoint through the **Kubernetes Gateway API** with `gatewayClassName: istio-waypoint`. The Istio CLI has commands to generate, apply and list waypoints.

A waypoint handles traffic addressed to services in its namespace by default. For direct workload traffic, set `istio.io/waypoint-for=workload` on the Gateway.

Assign the waypoint with the `istio.io/use-waypoint` label on a namespace or Service. Set the value to the waypoint name. Requests then pass through that waypoint for L7 processing and policy checks before reaching their destination.

> Ambient mode reuses existing traffic and security resources, including AuthorizationPolicy. Check the support matrix for the Istio version in use when moving rules from sidecars to waypoints.

## Traffic Flows

### Ztunnel traffic flow without a waypoint
With one ztunnel per node and no waypoint, the source node's ztunnel intercepts the request and carries it over HBONE to the destination node's ztunnel.

```mermaid
flowchart LR
    subgraph NodeA["Node A"]
        A["Pod A"] --> ZA["ztunnel"]
    end
    subgraph NodeB["Node B"]
        ZB["ztunnel"] --> B["Pod B"]
    end
    ZA -->|"HBONE\n(mTLS, SPIFFE identity)"| ZB
```
Mutual TLS protects traffic between proxies. SPIFFE identities identify the source and destination workloads. Even same-node traffic passes through ztunnel for L4 policy enforcement and telemetry.

### Traffic flow through a waypoint
For L7 processing, the source ztunnel first tunnels traffic over HBONE to a **waypoint proxy**, which may run on another node. The waypoint enforces L7 policies and forwards the traffic over a second HBONE connection to the destination ztunnel.

```mermaid
flowchart TB
    WP["Waypoint proxy\n(L7 policy enforcement)"]
    subgraph NodeA["Node A"]
        A["Pod A"] --> ZA["ztunnel"]
    end
    subgraph NodeB["Node B"]
        ZB["ztunnel"] --> B["Pod B"]
    end
    ZA -->|HBONE| WP
    WP -->|HBONE| ZB
```

### Status and Migration
Ambient mode reached **general availability in Istio 1.24**, announced on November 6, 2024. The course notes were written during the Istio 1.26 release cycle.

The Ambient Mesh site provides a migration tool to analyze a running cluster. The article “Migrating to ambient mesh from Istio in sidecar mode” walks through the transition.

## Lab Exercise
**Lab 9. Installing and Using Ambient Mode** is available as a PDF on the course portal.

## Chapter Summary
You should now be able to

- describe the differences between ambient and sidecar architectures
- explain the roles of ztunnel and waypoint proxies
- explain how istio-cni sets up in-pod redirection.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
