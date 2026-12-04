# Helm Extra

Helm-чарт `extra` разворачивает Kubernetes-манифесты из `extraDeploy`. Можно передавать YAML-объекты и строки с Helm-шаблонами.

Пример файла `my-values.yaml`:

```yaml
extraDeploy:
  - apiVersion: v1
    kind: ConfigMap
    metadata:
      name: '{{ .Release.Name }}-settings'
    data:
      mode: demo
```

Проверить манифесты и установить чарт из корня репозитория:

```sh
helm template example ./charts/extra -f my-values.yaml
helm upgrade --install example ./charts/extra -f my-values.yaml
```

Начиная с `0.1.2`, чарт публикуется в GitHub Container Registry:

```sh
helm upgrade --install example oci://ghcr.io/karma-git/charts/extra --version 0.1.2 -f my-values.yaml
```

Старые версии из [helm-extra](https://github.com/karma-git/helm-extra) остаются в `oci://registry-1.docker.io/karmawow/extra`.
