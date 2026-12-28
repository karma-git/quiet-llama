# Learn Istio

These are personal notes and an independent lab. Start with the concepts or go straight to a local deployment.

| Goal | Reading path |
| --- | --- |
| Understand the mesh | [Architecture and sidecars](02-introduction-to-istio-service-mesh.md) → [Installation](03-installing-and-configuring-istio-service-mesh.md) → [Ambient mode](09-ambient-mode.md) |
| Route a request | [Ingress and egress](04-managing-ingress-and-egress-traffic.md) → [Service traffic](05-managing-traffic-with-istio.md) → [Resilience](06-resiliency-and-fault-injection.md) |
| Operate the mesh | [Observability](07-observability-in-istio.md) → [Security](08-security.md) → [Advanced topics](10-advanced-topics.md) → [Troubleshooting](11-troubleshooting.md) |

[Read all 11 chapters](istio.md) · [Run the k3d lab](k3d.md)

The examples reflect the versions used when the notes were written. Check your Istio version and gateway CRDs before applying an example. Use a disposable cluster without production credentials.
