# Testing Helm Extra

[extra-list.yaml](../../../charts/extra/templates/extra-list.yaml) iterates over `extraDeploy`. For each item [the renderer](../../../charts/extra/templates/_tplvalues.tpl) converts objects to YAML, preserves strings and evaluates Helm expressions with `tpl` when present. Treat the values as trusted template code.

## Check both input types without a cluster

Save this as `test-values.yaml` in a temporary directory. Set `VALUES` to its path.

```yaml
extraDeploy:
  - apiVersion: v1
    kind: ConfigMap
    metadata:
      name: '{{ .Release.Name }}-object'
  - |
    apiVersion: v1
    kind: ConfigMap
    metadata:
      name: {{ .Release.Name }}-string
```

```sh
helm lint ./charts/extra
helm template demo ./charts/extra -f "$VALUES"
helm package ./charts/extra --destination "$(mktemp -d)"
```

Expect separate documents for `demo-object` and `demo-string`. Check that empty `extraDeploy` produces no resources. [CI](../../../.github/workflows/helm-extra.yml) lints and packages the chart. The [release workflow](../../../.github/workflows/helm-extra-release.yml) also checks the tag against [Chart.yaml](../../../charts/extra/Chart.yaml).

[Install the chart](../users/helm-extra.md) · [Release guide](releases.md)
