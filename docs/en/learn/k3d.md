# Lab 1 · Istio on k3d

This lab adapts the [public Istio k3d guide](https://istio.io/latest/docs/setup/platform-setup/k3d/). A [Helmfile](../../../notes/istio/labs/1-istio-k3d/helmfile.yaml) installs Istio, [Headlamp](https://github.com/kubernetes-sigs/headlamp) and an HTTP gateway. Run all commands on a machine you control.

The [Helm Extra chart](../users/helm-extra.md) renders [namespaces](../../../notes/istio/labs/1-istio-k3d/values/bare-objects.yaml) and the [Gateway and HTTPRoute](../../../notes/istio/labs/1-istio-k3d/values/gateway.yaml) through `extraDeploy`. The lab pins the older `0.1.1` release from Docker Hub. The `istio` GatewayClass lets istiod provision the gateway Deployment and LoadBalancer Service. Serving Headlamp at the root path avoids API proxy prefix errors with static assets.

[Headlamp values](../../../notes/istio/labs/1-istio-k3d/values/headlamp.yaml) enable `config.unsafeUseServiceAccountToken`. Every visitor uses the pod's service account, which has cluster-admin access in this setup. Keep the ports on loopback and use a disposable, single-user environment. See [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

## Prerequisites

Install Docker, [k3d](https://k3d.io/), kubectl, Helm, [Helmfile](https://helmfile.readthedocs.io/) and the [helm-diff plugin](https://github.com/databus23/helm-diff). From the repository root, enter the lab directory.

```sh
cd notes/istio/labs/1-istio-k3d
```

## 1. Create a cluster

Check `k3d cluster list` first. Use a fresh environment where `k3s-default` is unused. k3d runs k3s in Docker. Disable the bundled Traefik ingress so Istio can take the ports.

```sh
k3d cluster create --api-port 127.0.0.1:6550 -p '127.0.0.1:9080:80@loadbalancer' -p '127.0.0.1:9443:443@loadbalancer' --agents 2 --k3s-arg '--disable=traefik@server:*'
k3d cluster list
kubectl config get-contexts
kubectl config use-context k3d-k3s-default
```

## 2. Install Istio, Headlamp and the gateway

Verify the context is `k3d-k3s-default` before applying anything.

```sh
kubectl config current-context
helmfile apply
kubectl get pod -n headlamp
kubectl get gateway,svc -n istio-ingress
```

The prepare hook installs missing Gateway API CRDs before the releases. The `needs` dependencies order the releases as follows.

1. `bare-objects` creates `istio-system`, `headlamp` and `istio-ingress`.
2. `istio-base` installs into `istio-system`.
3. `istiod` finds the CRDs and creates the `istio` GatewayClass.
4. `headlamp` installs the UI in `headlamp`.
5. `dashboard-gateway` creates an HTTP listener on port 80 and an HTTPRoute to `headlamp:80`.

## 3. Open and troubleshoot the UI

Open <http://127.0.0.1:9080/>. The gateway serves Headlamp without a separate proxy, port-forward or login prompt.

If the page is unreachable, run `helm list -A` and `kubectl get pods -A | grep svclb`. Removing a release from Helmfile leaves the old release in the cluster. Its LoadBalancer pods can occupy host ports 80 or 443 and leave the new gateway pods Pending. Identify stale releases before changing network settings.

## 4. Remove the disposable lab

Only proceed after confirming that the context and the cluster belong to this lab.

```sh
kubectl config current-context
helmfile destroy
k3d cluster delete k3s-default
```
