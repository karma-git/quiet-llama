# Choosing a Headlamp plugin

[Headlamp](https://headlamp.dev/) shows Kubernetes objects using the permissions of your current identity. Check the context before troubleshooting an empty view.

| Plugin | First useful check | If data is missing |
| --- | --- | --- |
| [Node Overview](../../../headlamp/node-overview/README.md) | Search for `ns:payments is:noreq` to find pods missing CPU or memory requests. | Check read access to nodes and pods. Usage also needs metrics-server. |
| [Traefik](../../../headlamp/traefik/README.md) | Open **Configuration** and search for a concrete request path. | Check the namespace and `traefik.io` CRDs. Overview needs the pod proxy, API and metrics port. |

In Headlamp Desktop open **Plugin Catalog**, install the relevant plugin, and open a cluster. For a shared Headlamp deployment, use the `pluginsManager` values in each guide.

## Check read access

Run with the same identity and cluster that Headlamp uses. Substitute your Traefik namespace.

```sh
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list ingressroutes.traefik.io --all-namespaces
kubectl auth can-i get pods --subresource=proxy -n traefik
```

A missing permission explains an empty view. Ask the cluster owner for the specific access the plugin needs.

[Develop the plugins](../developers/headlamp.md)
