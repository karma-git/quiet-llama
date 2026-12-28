# 05. Managing Traffic with Istio

## Chapter overview
East–west traffic travels between services inside the mesh. This chapter covers subsets, HTTP matching, rewrites, redirects, weighted routing, mirroring, header manipulation, TLS and TCP routing, DestinationRule and ServiceEntry.

The main goals are to

- explain routing in a VirtualService
- implement routing with subsets
- configure HTTP matching, rewrites and CORS policies
- implement weighted routing and mirroring
- modify request and response headers
- route TLS, HTTPS and TCP traffic
- define policies in a DestinationRule
- register external services with ServiceEntry.

## Traffic Management Resources

### VirtualService Resource
A **VirtualService** defines where to send traffic for a host. It can forward requests directly or select destinations according to HTTP attributes such as paths, headers or methods.

Destinations can be separate Kubernetes Services or **subsets** of the same Service. Typical uses include A/B testing, canary rollouts and routing between versions.

### A separate Service for each version
Adding a Service such as `backend-v2.default.svc.cluster.local` can put version selection in the frontend. Changing versions may then require rebuilding and redeploying that application.

```mermaid
flowchart TB
    subgraph Cluster["Kubernetes cluster"]
        FE["frontend"]
        SVC1["Service v1\nbackend-v1"]
        SVC2["Service v2\nbackend-v2"]
        SVC1 --> P1["Pod v1"]
        SVC1 --> P1b["Pod v1"]
        SVC2 --> P2["Pod v2"]
        FE -.->|"backend-v1.default.svc.cluster.local\nRequires frontend changes"| SVC1
        FE -.->|"backend-v2.default.svc.cluster.local\n❌"| SVC2
    end
```

### Routing with subsets
A **subset** selects a group of endpoints, such as a particular Deployment of a service. Clients can keep using the same Service name. Labels distinguish versions.

The shared Service selects pods across Deployments using `app: backend`. Subsets `v1` and `v2` add a label such as `version: v1` or `version: v2` to select pods from a specific Deployment.

### Defining subsets in a DestinationRule
```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: backend-destinations
spec:
  host: backend.default.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
```
The VirtualService can then select a subset.
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: traffic-rules
spec:
  hosts:
    - "backend.default.svc.cluster.local"
  http:
    - route:
        - destination:
            host: backend.default.svc.cluster.local
            subset: v2
            port:
              number: 5000
```

## HTTP Traffic Matching

A VirtualService can inspect incoming request attributes to choose a route.
```yaml
http:
  - match:
      - uri:
          prefix: "/api/v1"
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
          port:
            number: 5000
```

Table 5.1 summarizes the available match attributes.

| Attribute | Meaning |
|---|---|
| `scheme` | Case-sensitive HTTP scheme such as http or https |
| `method` | Case-sensitive HTTP method such as GET, POST or DELETE |
| `authority` | Case-sensitive HTTP authority pseudo-header |
| `headers` | Match a header value. Use `{}` to check for presence |
| `withoutHeaders` | Inverse header condition |
| `port` | Host port |
| `sourceLabels` | Labels of the source workload |
| `gateways` | Gateways where the rule applies |
| `queryParams` | Query parameters |
| `sourceNamespace` | Namespace of the request source |

Choose the URI matching method according to the required precision.

- **prefix** accepts paths that start with the supplied text. For `/api/v1` this includes `/api/v1/helloworld` and excludes `/helloworld/api/v1`.
- **exact** requires the full path to match. A request to `/api/v1/helloworld` fails an exact match for `/api/v1`.
- **regex** accepts a regular expression. The `ignoreUriCase: true` option applies to case-insensitive exact and prefix URI matches.

### Fallback route
Without a matching route the request can receive HTTP 404. Add a final route without a `match` clause. Within one VirtualService, the first matching rule wins.
```yaml
http:
  - match:
      - uri:
          prefix: "/api/v1"
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
          port: { number: 5000 }
  - route:
      - destination:
          host: fallback.default.svc.cluster.local
          port: { number: 3000 }
```
> If Istio merges routes from several VirtualServices for a host, avoid relying on the relative order of rules from different resources.

## HTTP Rewrites and Redirects

### rewrite (uri)
Rewrite the URI before forwarding the request.
```yaml
http:
  - match:
      - uri:
          prefix: "/v2/payments"
    rewrite:
      uri: /payments
    route:
      - destination:
          host: payments.default.svc.cluster.local
          subset: v2
```

### uriRegexRewrite
Capture groups support more complex rewrites.
```yaml
http:
  - match:
      - uri:
          regex: /endpoint/(.*)
    rewrite:
      uriRegexRewrite:
        match: /endpoint/(.*)
        rewrite: /\1
    route:
      - destination:
          host: some-service.default.svc.cluster.local
          port: { number: 5000 }
```

### redirect (HTTP 301)
```yaml
http:
  - match:
      - uri:
          exact: /api/login
    redirect:
      uri: /login
      authority: login.prod.svc.cluster.local
```
Other redirect options include `port`, `derivePort`, `scheme` and `redirectCode`. Use `FROM_PROTOCOL_DEFAULT` for the protocol's usual port (80 or 443) or `FROM_REQUEST_PORT` for the incoming request port. The default redirect code is 301.

### CORS Policy (`corsPolicy`)
The route's `corsPolicy` determines the CORS response headers.

| Field | CORS header |
|---|---|
| `allowOrigins` (prefix/exact/regex) | `Access-Control-Allow-Origin` |
| `allowMethods` | `Access-Control-Allow-Methods` |
| `allowHeaders` | `Access-Control-Allow-Headers` |
| `exposeHeaders` | `Access-Control-Expose-Headers` |
| `maxAge` | `Access-Control-Max-Age` |
| `allowCredentials` | `Access-Control-Allow-Credentials` |

### Combining conditions with AND and OR

- **OR** uses separate entries under `match`, each with its own leading dash.
- **AND** puts both conditions in the same list entry.

```yaml
# OR between uri and headers
match:
  - uri: { prefix: "/api/v1" }
  - headers: { x-user: { exact: ricky } }

# AND between uri and headers
match:
  - uri: { prefix: "/api/v1" }
    headers: { x-user: { exact: ricky } }
```
Multiple match entries are alternatives. Istio evaluates the rules in order and uses the first match.

## Weight-based Routing

This example distributes traffic between destinations by weight without defining subsets.
```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
          weight: 90
      - destination:
          host: another-service.prod.svc.cluster.local
          weight: 10
```
Each share is `weight / sum of all weights`. Two destinations with weight 1 each receive about 50% of requests. This is useful for canary deployments.

### Traffic Mirroring
Mirroring sends a copy of a request to another service and discards the mirrored response. It can test a new version on live traffic. Ensure that the secondary service can safely process the copied requests, including any writes.
```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
          port: { number: 5000 }
    mirrors:
      - destination:
          host: new-service.default.svc.cluster.local
          port: { number: 8000 }
        percentage:
          value: 50
```
The mirrored service's Envoy logs show a hostname with the `-shadow` suffix, such as `backend.default.svc.cluster.local-shadow`.

## Manipulating Headers

Modify request and response headers for an entire HTTP route or for a specific destination.

- **set** replaces an existing value.
- **add** appends a value, resulting in a comma-separated list when the header already exists.
- **remove** deletes a header.

```yaml
http:
  - headers:
      request:
        set:
          service-name: "backend"
      response:
        set:
          from-service: "backend"
    match:
      - uri: { prefix: /v1 }
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
        headers:
          request:
            set:
              subset: v1
          response:
            add:
              from-service: "v1"
            remove:
              - user-agent
      - destination:
          host: backend.default.svc.cluster.local
          subset: v2
        headers:
          response:
            add:
              from-service: "v2"
```

## TLS/HTTPS and TCP Traffic Matching

Istio also supports TLS and HTTPS routing through `tls` and raw TCP routing through `tcp`. For a TLS connection that passes through the gateway, a typical rule matches the port and SNI hostname.
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: tls-traffic-rules
spec:
  hosts:
    - "*.backend.com"
  gateways:
    - my-gateway
  tls:
    - match:
        - port: 443
          sniHosts:
            - payments.backend.com
      route:
        - destination:
            host: payments.default.svc.cluster.local
```

Table 5.4 lists match attributes for TLS, HTTPS and TCP.

| Attribute | Meaning |
|---|---|
| `sniHosts` | SNI names for TLS rules. They must fall within the hosts of the VirtualService |
| `destinationSubnets` | Destination IPv4 or IPv6 addresses and ranges |
| `port` | Destination port |
| `sourceLabels` | Source workload labels |
| `gateways` | Gateway names |
| `sourceNamespace` | Source namespace |

## Destination Rules

A VirtualService chooses the destination. A **DestinationRule** sets policies for traffic **after** that choice. These include load balancing, connection pools, outlier detection and circuit breaking.

A DestinationRule has a `host` and can use a **workload selector** to limit the scope to labeled pods or VMs. These selectors apply within their own namespace.

### Traffic Policies (`trafficPolicy`)
The policy can configure the following settings.

- Load-balancing algorithms
- Connection pools
- Outlier detection
- TLS settings
- Tunneling settings

A policy can cover the entire host and provide overrides for individual ports.

The four algorithms covered in these notes use **Least Request** as the default.

- **Least Request** favors endpoints with fewer active requests.
- **Random** chooses an endpoint at random.
- **Round Robin** cycles through endpoints.
- **Passthrough** forwards directly without balancing.

With Least Request and Round Robin, `warmupDurationSecs` lets a new endpoint receive a gradually increasing share of traffic through Envoy's slow start.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
metadata:
  name: backend
spec:
  host: backend.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      simple: LEAST_REQUEST
      warmupDurationSecs: 5s
```

## External Services (ServiceEntry)

With the default `outboundTrafficPolicy.mode` of `ALLOW_ANY`, sidecars can connect to services outside the Istio registry. With `REGISTRY_ONLY`, the proxy blocks unknown destinations. Additional network controls may be needed to enforce egress policy.

A **ServiceEntry** adds a hostname to the service registry so that DestinationRule, VirtualService and other resources can refer to an external service.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: ServiceEntry
metadata:
  name: github-api
spec:
  hosts:
    - api.github.com
  location: MESH_EXTERNAL
  resolution: DNS
  ports:
    - name: https
      number: 443
      protocol: TLS
```

- `location` distinguishes `MESH_EXTERNAL` (typically outside Istio mTLS) from `MESH_INTERNAL`.
- `resolution` selects discovery through `DNS` or explicit endpoints through `STATIC`.

This example uses a virtual address range and static endpoints, such as a group of MongoDB instances.
```yaml
apiVersion: networking.istio.io/v1beta1
kind: ServiceEntry
metadata:
  name: external-svc-db
spec:
  hosts:
    - mydb.somedomain   # unused in this example
  addresses:
    - 192.192.192.192/24   # VIP range
  ports:
    - number: 27018
      name: mongodb
      protocol: MONGO
  location: MESH_INTERNAL
  resolution: STATIC
  endpoints:
    - address: 2.2.2.2
    - address: 3.3.3.3
```

## Lab Exercise
**Lab 5. Matching and Routing Traffic Between Services** is a PDF exercise on the course portal.

## Chapter Summary
You should now be able to

- explain how a VirtualService selects a destination
- implement HTTP matching, rewrites, weighted routing and traffic mirroring
- modify request and response headers
- define policies with DestinationRule
- register external services with ServiceEntry.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
