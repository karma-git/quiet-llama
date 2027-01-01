# Learn Istio

These are personal notes and an independent lab. Start with the concepts or go straight to a local deployment.

| Goal | Reading path |
| --- | --- |
| Understand the mesh | [Architecture and sidecars](../../notes/istio/notes/02-introduction-to-istio-service-mesh.md) → [Installation](../../notes/istio/notes/03-installing-and-configuring-istio-service-mesh.md) → [Ambient mode](../../notes/istio/notes/09-ambient-mode.md) |
| Route a request | [Ingress and egress](../../notes/istio/notes/04-managing-ingress-and-egress-traffic.md) → [Service traffic](../../notes/istio/notes/05-managing-traffic-with-istio.md) → [Resilience](../../notes/istio/notes/06-resiliency-and-fault-injection.md) |
| Operate the mesh | [Observability](../../notes/istio/notes/07-observability-in-istio.md) → [Security](../../notes/istio/notes/08-security.md) → [Advanced topics](../../notes/istio/notes/10-advanced-topics.md) → [Troubleshooting](../../notes/istio/notes/11-troubleshooting.md) |

[Read all 11 chapters](../../notes/istio/README.md) · [Run the k3d lab](../../notes/istio/labs/1-istio-k3d/README.md)

The examples reflect the versions used when the notes were written. Check your Istio version and gateway CRDs before applying an example. Use a disposable cluster without production credentials.
