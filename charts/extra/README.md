# Helm Extra

Helm-чарт `extra` разворачивает Kubernetes-манифесты из `extraDeploy`. Можно передавать YAML-объекты и строки с Helm-шаблонами. Используйте values из доверенных источников.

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

Из корня репозитория проверьте манифесты. Ожидается ConfigMap `example-settings`. Перед установкой проверьте выбранный контекст.

```sh
helm template example ./charts/extra -f my-values.yaml
kubectl config current-context
helm upgrade --install example ./charts/extra -f my-values.yaml
```

Начиная с `0.1.2`, чарт публикуется в GitHub Container Registry:

```sh
helm upgrade --install example oci://ghcr.io/karma-git/charts/extra --version 0.1.2 -f my-values.yaml
```

Версия `0.1.1` доступна в `oci://registry-1.docker.io/karmawow/extra`.
