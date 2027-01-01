# 08. Security

## Chapter overview
This chapter covers workload identities (SPIFFE), authentication, authorization policies and mutual TLS in Istio.

The main goals are to

- explain certificate management in cloud-native environments
- implement mutual TLS (mTLS) between services
- automate certificate management with Istio
- authenticate and authorize requests
- configure mTLS modes and policies.

## Managing Secure Communications

Dynamic workloads make it difficult to issue, renew and revoke certificates by hand. Short-lived instances and autoscaling increase the need for automated certificate management.

With **mTLS**, both sides present and verify certificates. Authenticating both client and server requires a way to manage identity, trust and rotation.

Istio automates certificate management and mTLS configuration. Workload identities support mutual authentication and consistent access rules through resources such as `AuthorizationPolicy`.

## Identity in Istio

Istio represents workload identities with **X.509 certificates**. These identities support mTLS and principal-based authorization rules.

The certificate authority (CA) in istiod, historically called **Citadel**, issues workload certificates. The default installation can generate a self-signed root. Production deployments can supply their own CA or integrate a certificate manager. The trusted root anchors verification within the mesh and across participating clusters.

**SPIFFE** (Secure Production Identity Framework for Everyone) describes how to represent workload identity in a **SPIFFE Verifiable Identity Document (SVID)**. Istio uses the **Subject Alternative Name (SAN)** extension of an X.509 certificate.

A **SPIFFE ID** identifies a workload using a URI.
```
spiffe://<trust domain>/<path>
```
In Istio, the namespace and service account form the path.
```
spiffe://cluster.local/ns/default/sa/backend
```
A **trust domain** names a trust boundary. It defaults to `cluster.local` in Istio and can represent an organization, environment or department. Configure it through the mesh settings.

During the mTLS handshake Envoy verifies the peer certificate. It can extract the SPIFFE ID from the SAN and use that identity during authorization.

## Delivering Certificates to Workloads

Three components participate in certificate delivery.

- **Citadel**, the CA in istiod, signs workload certificates.
- **istio-agent** (pilot-agent) runs in the sidecar container and serves credentials through **SDS** (Secret Discovery Service).
- **Envoy** connects to the local agent for its credentials.

The Istio agent starts Envoy and acts as an SDS server. The [Istio certificate lifecycle](https://istio.io/latest/docs/concepts/security/#identity-and-certificate-management) starts locally.

1. The agent generates a private key and sends a certificate signing request (CSR) to istiod.
2. It delivers the signed certificate and locally generated key to Envoy over SDS.
3. It rotates credentials before the certificate expires.

**SDS** belongs to the xDS APIs for dynamic Envoy configuration. The agent provides a Unix domain socket for credential updates. Envoy picks up a rotated certificate without a workload restart.

```mermaid
sequenceDiagram
    participant Citadel as Citadel (istiod)
    participant Agent as istio-agent (pilot-agent)
    participant Envoy as Envoy proxy
    Agent->>Citadel: CSR (Certificate Signing Request)
    Citadel-->>Agent: Signed certificate
    Agent->>Envoy: Certificate and local private key via SDS (Unix domain socket)
    Note over Envoy: Rotation updates credentials without a restart
```

## Authentication and Authorization

**Authentication** verifies the identity of a principal, such as a user or service. Examples include verifying user credentials at sign-in or validating a workload certificate in a handshake.

**Authorization** determines whether that principal may perform a given action on a resource.

Istio uses three main resources for these decisions.
| Resource | Purpose |
|---|---|
| `PeerAuthentication` | Service-to-service authentication inside the mesh |
| `RequestAuthentication` | End-user authentication through JWT validation by Envoy |
| `AuthorizationPolicy` | Rules for allowing or denying requests |

The two authentication resources make workload and end-user identities available to `AuthorizationPolicy`. A single policy can use both kinds of principal.

## Mutual TLS (mTLS)

Istio normally configures **automatic mTLS** between capable mesh workloads. Envoy proxies receive certificates, perform the handshake, verify peer certificates and extract SPIFFE identities.

**Permissive mode** accepts both plaintext and mTLS on inbound connections by default. This allows gradual onboarding of workloads that do not yet have mesh certificates.

**`PeerAuthentication`** controls **inbound** mTLS at the sidecar. A **DestinationRule** can override **outbound** TLS behavior, including TLS origination and mutual authentication.

### Sidecar mTLS modes in PeerAuthentication

- **PERMISSIVE** accepts both plaintext and mTLS.
- **STRICT** requires mTLS.
- **DISABLE** turns off mTLS for the selected traffic.
- **UNSET** inherits from a parent scope.

Settings can apply to the mesh, a namespace, a workload or a port. A more specific setting takes precedence.

```yaml
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: prod
spec:
  selector:
    matchLabels:
      app: backend
  mtls:
    mode: STRICT
  portLevelMtls:
    9000:
      mode: DISABLE
```
This policy selects workloads labeled `app: backend` in `prod`. It requires mTLS except on port 9000. The `portLevelMtls` key refers to the workload's port, which may differ from the Kubernetes Service port.

## User Authentication in Istio

**JWT** validation can identify end users. `RequestAuthentication` describes accepted issuers, audiences and the keys used to validate signatures. Envoy normally looks for the bearer token in the `Authorization` header. Use an authorization rule when a token must be present.

```yaml
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: jwt
spec:
  selector:
    matchLabels:
      app: backend
  jwtRules:
    - issuer: "testing@secure.istio.io"
      jwksUri: "https://raw.githubusercontent.com/istio/istio/release-1.20/security/tools/jwt/samples/jwks.json"
      forwardOriginalToken: true
      outputClaimToHeaders:
        - header: x-foo
          claim: foo
        - header: x-sub
          claim: sub
```
Set `forwardOriginalToken: true` to keep the original token in the forwarded request. The default behavior removes it. `outputClaimToHeaders` copies selected claims into headers.

### Selecting a custom token header or query parameter
```yaml
jwtRules:
  - issuer: "testing@secure.istio.io"
    jwksUri: "..."
    forwardOriginalToken: true
    fromParams:
      - "jwt_token"
    fromHeaders:
      - name: x-jwt
        prefix: "Bearer "
```

## Authorization Policies

`AuthorizationPolicy` supports **CUSTOM**, **DENY**, **ALLOW** (the default action) and **AUDIT**. AUDIT marks traffic for auditing when an appropriate logging plugin is configured.

Evaluation proceeds in the following order.

1. Evaluate applicable CUSTOM policies. Stop if the external authorizer denies the request.
2. Deny the request if any DENY policy matches.
3. Allow the request if there are no applicable ALLOW policies.
4. Allow the request if an ALLOW policy matches.
5. Otherwise deny it.

`CUSTOM` delegates to an external authorization provider, such as Open Policy Agent (OPA), configured in the mesh.

Policies can cover workloads, namespaces or the mesh. An applicable namespace DENY policy takes effect before an ALLOW rule on a workload.

### Structure of a rule

- **`from`** selects request sources. When omitted, any source matches. Fields include `principals` for workload identities, `requestPrincipals` for users (`<issuer>/<subject>`), `namespaces`, `ipBlocks` and `remoteIpBlocks`. Negative variants include `notNamespaces`, `notPrincipals`, `notRequestPrincipals` and `notIpBlocks`.
- **`to`** describes operations with `hosts`, `ports`, `methods`, `paths` and negative variants.
- **`when`** adds conditions on headers, addresses, identities, audience and claims using `values` or `notValues`.

Entries in `from` are alternatives, as are entries in `to`. A matching source, a matching operation and all `when` conditions must hold together. See the [rule reference](https://istio.io/latest/docs/reference/config/security/authorization-policy/#Rule).

### Example ALLOW policy
```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: prod-policy
  namespace: prod
spec:
  action: ALLOW
  rules:
    - from:
        - source:
            principals: ["cluster.local/ns/prod/sa/frontend"]
        - source:
            namespaces: ["test"]
      to:
        - operation:
            methods: ["GET"]
            paths: ["/api*"]
        - operation:
            methods: ["POST"]
            paths: ["/data"]
      when:
        - key: request.auth.claims[iss]
          values: ["https://prodissuer.mycompany.com"]
```
Without a workload selector this policy covers all workloads in `prod`. A selector-free policy in the root namespace, typically `istio-system`, can apply mesh-wide.

The allowed source is the `cluster.local/ns/prod/sa/frontend` identity or a workload in `test`. The operation must be GET on `/api*` or POST on `/data`. The JWT issuer must be `https://prodissuer.mycompany.com`. With this as the only applicable ALLOW policy in `prod`, other requests fail.

### Two approaches to policy design

- **Allow nothing by default**. Begin with an ALLOW policy with no rules and explicitly permit the operations that are needed.
- **Allow all with DENY policies**. Start permissively and add explicit DENY rules for forbidden operations.

## Lab Exercise
**Lab 8. Using PeerAuthentication and AuthorizationPolicy** is a PDF exercise on the course portal.

## Chapter Summary
You should now be able to

- describe certificate management challenges and Istio's approach
- implement mutual authentication between services
- use `PeerAuthentication`, `RequestAuthentication` and `AuthorizationPolicy`
- explain how Istio represents SPIFFE identities.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
