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

Чарт перенесён из [helm-extra](https://github.com/karma-git/helm-extra). Опубликованные версии доступны в `oci://registry-1.docker.io/karmawow/extra`.
