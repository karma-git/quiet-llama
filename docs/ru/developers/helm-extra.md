# Проверка Helm Extra

Шаблон [extra-list.yaml](../../../charts/extra/templates/extra-list.yaml) перебирает элементы `extraDeploy`. Для каждого элемента [функция рендеринга](../../../charts/extra/templates/_tplvalues.tpl) преобразует объект в YAML или оставляет строку как есть. Если в значении есть выражения Helm, она вычисляет их через `tpl`. Берите values из доверенного источника.

## Проверка обоих типов данных без кластера

Сохраните пример во временном каталоге как `test-values.yaml`. В переменной `VALUES` укажите путь к этому файлу.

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

Ожидаются два отдельных документа для `demo-object` и `demo-string`. Убедитесь, что для пустого `extraDeploy` ресурсы не создаются. [CI](../../../.github/workflows/helm-extra.yml) проверяет и упаковывает чарт. [Публикация](../../../.github/workflows/helm-extra-release.yml) также сверяет тег с версией в [Chart.yaml](../../../charts/extra/Chart.yaml).

[Установка чарта](../../../charts/extra/README.md) · [Релизы](../../../RELEASING.md)
