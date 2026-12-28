# 04. Managing Ingress and Egress Traffic

## Chapter overview
North–south traffic crosses the mesh boundary through gateways. This chapter covers ingress and egress gateways, Gateway and VirtualService resources, TLS termination and the Kubernetes Gateway API.

The main goals are to

- explain what ingress and egress gateways do
- configure an Istio ingress gateway
- expose a Kubernetes Service through a gateway
- enable TLS termination at the gateway
- describe how Istio uses the Kubernetes Gateway API.

## Ingress and Egress Gateways

How do external requests reach the mesh? Kubernetes supports Ingress resources paired with an ingress controller. A shared ingress gateway can expose several applications at lower cost than a separate external Service for each application. Some deployments use multiple gateways.

### Inbound Traffic
An **Ingress resource** defines endpoints such as `http://hello.com` and `https://helloworld.com` and the backends that should receive their traffic. The **ingress controller** implements routing, load balancing and access controls. A LoadBalancer Service typically provides an external address for the controller.

### Outbound Traffic
An **egress gateway** serves a similar purpose for outbound traffic. It provides a common route for connections leaving the cluster when traffic is configured to pass through it.

## Gateways in Istio

Istio ingress and egress gateways are Envoy instances. They use the same underlying configuration model.

The three configuration options are

- Kubernetes Ingress Resource
- Kubernetes Gateway API, the forward-looking choice in these notes
- Istio's own `Gateway` resource.

> Istio continues to support its Gateway resource. These notes treat Ingress as the older option.

The Istio **Gateway** resource configures ports, hosts and protocols on Envoy. It supports HTTP and HTTPS with server or mutual TLS.
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: Gateway
metadata:
  name: my-gateway
spec:
  selector:
    istio: ingressgateway
  servers:
    - port:
        number: 80
        name: http
        protocol: HTTP
      hosts:
        - "example.com"
```
The `selector` matches labels on the ingress gateway workload.

### VirtualService
The Istio Gateway defines listeners. A **VirtualService** defines destinations. Two settings connect these resources.

1. Include the Gateway name in the `gateways` field of the VirtualService.
2. Use compatible hostnames in the Gateway and VirtualService.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: traffic-rules
spec:
  hosts:
    - "example.com"
  gateways:
    - my-gateway
  http:
    - route:
        - destination:
            port:
              number: 5000
            host: my-service.default.svc.cluster.local
```
Together the resources route HTTP traffic from `example.com:80` to `my-service.default.svc.cluster.local:5000`.

```mermaid
flowchart LR
    Client((External client)) -->|example.com:80| GW["Gateway\n(Envoy ingress)"]
    GW -.->|hostname match| VS["VirtualService\ntraffic-rules"]
    VS -->|route| Svc["my-service.default.svc.cluster.local:5000"]
```

## TLS Termination at the Gateway

An ingress gateway can handle TLS for external clients and serve multiple hostnames. Each certificate needs its corresponding private key.

During the handshake, the gateway presents a certificate that covers the requested hostname and chains to a trusted certificate authority (CA). A **Kubernetes Secret** typically holds the key and certificate. The Gateway configuration references that Secret.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: Gateway
metadata:
  name: my-gateway
spec:
  selector:
    istio: ingressgateway
  servers:
    - port:
        number: 443
        name: https
        protocol: HTTPS
      tls:
        mode: SIMPLE
        credentialName: gateway-tls
      hosts:
        - "example.com"
```

### The `tls` Settings
The `mode` field describes how the listener handles TLS. The chapter lists six options.

- **SIMPLE** uses standard TLS with a server certificate.
- **MUTUAL** requires client certificates and explicitly configured credentials.
- **ISTIO_MUTUAL** uses Istio's certificate management for mTLS. Chapter 8 covers this in detail.
- **OPTIONAL_MUTUAL** allows clients to supply a certificate.
- **PASSTHROUGH** forwards the TLS connection without terminating it at the gateway.
- **AUTO_PASSTHROUGH** determines forwarding from SNI.

## Using the Gateway API

The **Kubernetes Gateway API** models different operator roles and provides extensible resources. The notes refer to version 1.3.0 as of August 2025. Istio supports ingress and service mesh scenarios. The course presents the Gateway API as the future default for traffic management.

An Istio Gateway configures an existing gateway workload. With the Kubernetes Gateway API and the Istio controller, creating a `Gateway` can also provision a Kubernetes Deployment and Service. The controller reconciles them when configuration changes.

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: Gateway
metadata:
  name: my-gateway
spec:
  gatewayClassName: istio
  listeners:
    - name: default
      hostname: "example.com"
      port: 80
      protocol: HTTP
```
The Gateway API calls its endpoints `listeners`. They play a similar role to `servers` in the Istio Gateway.

Protocol-specific resources describe routing. **HTTPRoute** handles HTTP. Other examples include `TCPRoute` and `GRPCRoute`.
```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: HTTPRoute
metadata:
  name: my-service
  namespace: default
spec:
  parentRefs:
    - name: my-gateway
      namespace: default
  hostnames: ["example.com"]
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /hello
      backendRefs:
        - name: my-service
          port: 5000
```
The `parentRefs` field attaches the HTTPRoute to its gateway, much like `gateways` on a VirtualService. The `backendRefs` field identifies the destinations.

```mermaid
flowchart LR
    Client((Client)) -->|example.com:80| GW["Gateway API\nGateway resource\n(controller provisions gateway)"]
    GW -.->|parentRefs| HR["HTTPRoute\nmy-service"]
    HR -->|backendRefs, path /hello| Svc["my-service:5000"]
```

## Lab Exercises

- **Lab 4, Part 1. Configuring the Ingress Gateway** is available as a PDF on the course portal.
- **Lab 4, Part 2. Gateways with the Kubernetes Gateway API** is available there as well.

## Chapter Summary
You should now be able to

- describe the roles of ingress and egress gateways
- configure ingress with the Istio Gateway and the Kubernetes Gateway API
- explain how a VirtualService and Gateway expose a service together
- describe the different TLS modes.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
