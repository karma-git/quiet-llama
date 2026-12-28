# 10. Advanced Topics

## Chapter overview
This chapter covers Envoy's building blocks, mesh upgrades, virtual machine workloads, multi-cluster and multi-mesh deployments, and Wasm plugins.

The main goals are to

- describe the main components of Envoy
- upgrade Istio with a canary rollout
- integrate VM workloads into Istio
- explain multi-cluster deployments
- describe Wasm plugins.

## Envoy Basics

Envoy has four basic building blocks.

1. **Listeners**
2. **Routes**
3. **Clusters**
4. **Endpoints**

A request reaches a listener, follows a route, goes to a cluster (a logical group of endpoints), then reaches a specific endpoint at its destination address.

### Listeners
A listener is a named address where Envoy accepts connections, such as an IP and port or a Unix domain socket path. It can have multiple **filter chains** for tasks like TLS, authentication and rate limiting. Envoy distinguishes listener, network and HTTP filters.

Connection metadata helps select the right filter chain. In permissive mode, for example, listener filters identify the traffic and select the TLS or plaintext chain.

For HTTP, the **HTTP Connection Manager (HCM)** is a network filter that converts bytes into HTTP messages. It handles routing, statistics and access logs. The typical HCM chain ends with the **router filter**, which sends the request to the upstream cluster chosen by the route.

### Routes
Envoy routes implement the behavior described in a VirtualService. They can match hostnames (domains), paths and headers, split requests by weight or issue redirects.

A forwarding route refers to an upstream cluster. Istio builds cluster names from direction, port, optional subset and hostname.
```
outbound|9090|v1|mysvc.default.svc.cluster.local
```

### Clusters and Endpoints
A **cluster** is a logical set of upstream hosts, similar to a Kubernetes Service. Its configuration includes load balancing, health checks, circuit breakers and outlier detection. Many settings come from a DestinationRule.

An **endpoint** is an individual upstream host in the cluster. It has an address and port and often corresponds to a Kubernetes pod.

## Upgrading the Mesh

A **canary upgrade** lets two control plane versions coexist. Move a small set of workloads to the new revision, monitor them and then migrate the rest. Retire the earlier control plane once its proxies have moved.

Canary upgrades use **revisions**. Assign a revision during installation.
```
istioctl install --set revision=istio-1-25-0
istioctl tag list   # Inspect revision tags
```

Check compatibility before installing the new version.
```
istioctl x precheck   # Look for potential upgrade issues
istioctl install --set revision=istio-1-26-3   # Install a new revision
```
Gateways may upgrade in place. To run two versions side by side, create a second gateway Deployment with `istio.io/rev=istio-1-26-3`. A shared Service can select both versions and distribute traffic between them.

The example now has two control planes in `istio-system`, with pods named `istiod-istio-1-25-0-...` and `istiod-istio-1-26-3-...`.

To enroll new pods in the new revision, set `istio.io/rev` on the namespace. Remove the `istio-injection` label first because it takes precedence.

### Upgrading with Revision Tags
A **revision tag** gives a stable name to a revision. It lets operators move namespaces together without relabeling each one.
```
istioctl tag set prod-stable --revision istio-1-25-0
istioctl tag set prod-canary --revision istio-1-26-3
istioctl tag list
```
Label the namespace `istio.io/rev=prod-stable`. Once the canary is verified, point the tag to the new revision.
```
istioctl tag set prod-stable --revision istio-1-26-3 --overwrite
```
Recreate the intended workloads with a controlled `kubectl rollout restart deployment` in the target namespace. Verify proxy versions with `istioctl proxy-status` before retiring the earlier control plane.
```
istioctl uninstall --revision istio-1-25-0
```

### Minimizing Risks During Upgrade — Compatibility Versions
The `compatibilityVersion` setting can temporarily preserve some older behavior during an upgrade. For example, Istio 1.26 can retain selected defaults from 1.25 until the workloads are ready.

`istioctl x precheck --from-version <version>` reports changes that may affect the features in use.

## Workloads on Virtual Machines

Istio can connect workloads on virtual machines to a Kubernetes-based mesh. Compliance constraints, specialized dependencies or the cost of changing an architecture can prevent immediate migration to Kubernetes.

A mesh workload needs a sidecar that authenticates to the control plane and an identity based on a service account. For a VM, the setup has three parts.

1. Run a sidecar alongside the application outside Kubernetes.
2. Allow the sidecar to authenticate and connect to the control plane.
3. Assign the VM workload a service account identity.

The course covers **single-network** and **multi-network** deployments. An **east–west gateway** can bridge VM and cluster traffic for configuration and certificate requests. Workloads on a shared network can communicate directly by IP. Separate networks use a gateway for workload traffic as well.

### WorkloadGroup and WorkloadEntry

- **`WorkloadGroup`** groups VM workloads in a role similar to a Deployment. A `template` describes WorkloadEntry settings such as ports, labels and service account. A `probe` defines health checks.
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: WorkloadGroup
metadata:
  name: backend-vm
  namespace: backend-vm
spec:
  metadata:
    labels:
      app: backend
  template:
    serviceAccount: default
  probe:
    timeoutSeconds: 5
    httpGet:
      path: /healthz
      port: 9000
```

- **`WorkloadEntry`** represents a single instance, much like a pod. Create it for a VM that can reach the control plane. With automatic registration, described as experimental in the August 2025 notes, the control plane creates an entry when a VM registers with the group.

```yaml
apiVersion: networking.istio.io/v1beta1
kind: WorkloadEntry
metadata:
  name: backend-svc
  namespace: backend-vm
spec:
  serviceAccount: default
  address: 2.2.2.2
  labels:
    app: backend
```
A Kubernetes Service or an Istio ServiceEntry can select WorkloadEntry labels to give the VM a hostname such as `my-vm.default.svc.cluster.local`. Automatic registration fills the `address` field with the VM's IP.

### VM onboarding scripts
The Istio distribution includes these files in `samples/multicluster`.

- `gen-eastwest-gateway.sh` generates east–west gateway configuration.
- `expose-istiod.yaml` defines a Gateway and VirtualService for reaching istiod through that gateway.
- `expose-services.yaml` exposes cluster services when VMs and the cluster use different networks.

`istioctl x workload entry configure` prepares files for the VM. Protect the generated credentials.

- `cluster.env` — namespace, network CIDR, service account
- `istio-token` is a Kubernetes token used when requesting a certificate from the CA.
- `mesh.yaml` configures the proxy and health checking.
- `root-cert.pem` contains the trusted root certificate.
- `hosts` supplies an entry for the VM's `/etc/hosts` so it can resolve the control plane.

## Multi-Cluster and Multi-Mesh Deployments

Three decisions shape the deployment.

1. **One network or several**. This affects reachability in the same way as for VM workloads.
2. **Shared or independent control planes**. A shared design places the control plane in a primary cluster and connects remote clusters to it.
3. **One mesh or several**. One mesh can span many clusters. **Mesh federation** connects separately administered meshes.

Choose based on isolation, performance and availability requirements.

### Considerations Around Multi-Clusters

- **How does discovery work?** The control plane needs access to each participating Kubernetes API server. Remote secrets provide credentials and certificates for this purpose. `istioctl create-remote-secret` generates the Secret for the receiving cluster.
- **How do workloads communicate?** Use direct IP connectivity in a single network or east–west gateways across networks.
- **How do clusters establish trust?** For mTLS the workload identities need a common trust anchor. Options include intermediate CAs signed by a common root or an external CA integrated through cert-manager and istio-csr.

### Primary and Remote Clusters
A **primary cluster** runs an Istio control plane. **Remote clusters** connect to a primary for control plane services. Primary clusters watch the Kubernetes APIs of the remote clusters for service discovery.

```mermaid
flowchart LR
    subgraph Network["Network"]
        subgraph A["PRIMARY Cluster A"]
            CP["Control plane (istiod)"]
            PodsA["Pods"]
        end
        subgraph B["REMOTE Cluster B"]
            PodsB["Pods"]
        end
        PodsA <-->|pod-to-pod| PodsB
        CP -->|"discovery via API server"| B
    end
```
Pods on one network can communicate directly. Workloads on different networks communicate through east–west gateways.

Common deployment patterns differ in where control planes run.

- **Primary-remote** shares one control plane and consumes fewer resources. Losing the primary affects mesh-wide control plane availability.
- **Primary-primary** runs a control plane per cluster. It costs more resources but reduces dependence on any single primary.
- **External control plane** runs the control plane outside the workload clusters, which all act as remotes. Some managed Istio offerings use this pattern.

### Cluster Network Metadata
Multi-network deployments use metadata for cluster and workload topology, locality and gateway selection.

| Field | Description | Example |
|---|---|---|
| `meshID` | ID mesh (single vs multi-mesh/federated) | `meshID: mesh1` |
| `multiCluster.clusterName` | Cluster name in the topology | `clusterName: clusterA` |
| `network` | Network name for clusters on separate networks | `network: networkA` |

Label the configuration namespace (usually `istio-system`) with `topology.istio.io/network` to identify the cluster's network.

## Configuring Primary and Remote Clusters

These examples use the same `samples/multicluster` files as VM onboarding.

### Deploying a Primary Cluster

1. Save the IstioOperator configuration with `meshID`, `clusterName` and `network` in `primary.yaml`.
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  values:
    global:
      meshID: mesh1
      multiCluster:
        clusterName: cluster1
      network: network1
```

2. For separate networks run `kubectl label namespace istio-system topology.istio.io/network=network1` in the primary cluster.
3. Install with `EXTERNAL_ISTIOD=true` so the primary can serve remote clusters.
```
istioctl install --set values.pilot.env.EXTERNAL_ISTIOD=true -f primary.yaml
```

4. East-West gateway: `gen-eastwest-gateway.sh --mesh mesh1 --cluster cluster1 --network network1`
5. Expose istiod with `expose-istiod.yaml`. For separate networks add `expose-services.yaml`.

### Configuring Remote Clusters

1. Use the `remote` profile with `remotePilotAddress` set to the primary's east–west gateway IP.
2. For separate networks run `kubectl label namespace istio-system topology.istio.io/network=network2` in the remote cluster.
3. Identify the control plane cluster with `kubectl annotate namespace istio-system topology.istio.io/controlPlaneClusters=cluster1`.
4. Generate the Secret using `istioctl create-remote-secret --name=cluster2` in the remote context. Apply it in the primary cluster (`cluster1`) to enable remote API discovery.
5. East-West gateway: `gen-eastwest-gateway.sh --mesh mesh1 --cluster cluster2 --network network2`
6. Expose the required services through the gateway with the relevant sample manifests for your topology.

With multiple primary clusters, configure discovery credentials in both directions.

## WasmPlugins

**Wasm plugins** extend Envoy using WebAssembly. A supported language compiles to portable bytecode. A virtual machine runs the plugin in a sandbox with controlled access to the host environment.

Envoy's Wasm filter loads an extension dynamically in the network (L4) or HTTP (L7) filter chain.

To use a `WasmPlugin` resource, plan for the following questions.

- How will you build the `.wasm` binary? Use an SDK that implements the proxy WebAssembly specification.
- Where will the proxies fetch it? An OCI registry can host the artifact.
- Which workloads or proxies should load it?
- Where should it run in the filter chain?
- What configuration does it need?
- Does it process network (L4) or HTTP (L7) traffic?

Build and publish the binary separately from the configuration resource.

### WasmPlugin example
```yaml
apiVersion: extensions.istio.io/v1alpha1
kind: WasmPlugin
metadata:
  name: my-plugin
spec:
  selector:
    matchLabels:
      app: backend
  url: oci://private-registry:5000/backend/wasmplugin:latest
  imagePullPolicy: IfNotPresent
  imagePullSecret: private-registry-pull-secret
  pluginConfig:
    some_value: configvalue1
    hello: world
  vmConfig:
    env:
      - name: POD_NAME
        valueFrom: HOST
  phase: AUTHN
```

- `selector` chooses workloads by label. Use `match` to narrow by port and mode (`CLIENT`, `SERVER` or `CLIENT_AND_SERVER`).
- `imagePullSecret` supplies credentials for a private registry when required.
- `pluginConfig` carries configuration as a key/value structure at plugin startup.
- `vmConfig.env` supplies environment variables as the VM initializes.

### Filter chain order
Plugins normally run near the end of the chain before the router filter. Two fields adjust their order.

- `phase` selects `AUTHN` before Istio authentication, `AUTHZ` between authentication and authorization or `STATS` between authorization and Istio statistics.
- `priority` orders plugins within the same phase.

The default `type` is `HTTP`. Use `NETWORK` for L4 extensions. Network filters can also act on connections carrying HTTP.

## Chapter Summary
You should now be able to

- describe Envoy's main building blocks
- explain canary upgrades and revision tags
- connect VMs using east–west gateways, WorkloadGroup and WorkloadEntry
- explain multi-cluster deployments
- describe how Wasm plugins extend Envoy.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
