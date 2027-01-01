# Helm Extra

The `extra` Helm chart renders Kubernetes manifests from `extraDeploy`. Each list item can be a YAML object or a string containing a Helm template. Use values files from a trusted source.

Save this example as `my-values.yaml` in the repository root.

```yaml
extraDeploy:
  - apiVersion: v1
    kind: ConfigMap
    metadata:
      name: '{{ .Release.Name }}-settings'
    data:
      mode: demo
```

Render the chart and check for a ConfigMap named `example-settings`. Confirm the Kubernetes context before installing.

```sh
helm template example ./charts/extra -f my-values.yaml
kubectl config current-context
helm upgrade --install example ./charts/extra -f my-values.yaml
```

Starting with `0.1.2` the chart is published to GitHub Container Registry. To install the same release from the registry, run the following command.

```sh
helm upgrade --install example oci://ghcr.io/karma-git/charts/extra --version 0.1.2 -f my-values.yaml
```

Version `0.1.1` remains available at `oci://registry-1.docker.io/karmawow/extra`.

[Develop and test the chart](../../docs/developers/helm-extra.md)
