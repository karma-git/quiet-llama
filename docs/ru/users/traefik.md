# Traefik для Headlamp

Плагин показывает трафик и конфигурацию [Traefik](https://traefik.io) с провайдером `kubernetes-crd` в [Headlamp](https://headlamp.dev/).

## Что посмотреть

- **Overview** показывает запросы в секунду, долю ответов 5xx, открытые соединения и перезагрузки конфигурации. В таблице сервисов видны состояние бэкенда, RPS, ошибки и задержка p95. Источники данных — `/metrics` и API каждого пода Traefik через прокси API-сервера Kubernetes. Для просмотра достаточно этих данных без отдельного Prometheus и port-forward.
- **Configuration** показывает правила `IngressRoute` с подсветкой `Host`, `Method` и `Path*`. Введите часть пути или точный путь вроде `/api/v1/users/42` для поиска по `Path`, `PathPrefix` и `PathRegexp`. По ссылкам можно перейти к объектам `IngressRoute`, `Middleware`, `TraefikService` и `Service`.
- **IngressRoutes**, **Middlewares** и **TraefikServices** содержат списки и карточки объектов во всех пространствах имён. Например, у middleware видно, какие маршруты его используют.
- **Instances** группирует поды с меткой `app.kubernetes.io/name=traefik` по `app.kubernetes.io/instance`. Если у части маршрутов аннотация `kubernetes.io/ingress.class` совпадает с именем экземпляра, показываются эти маршруты. В остальных случаях видны маршруты без аннотации.

## Требования

- Traefik v2.10+ или v3 с CRD `traefik.io`.
- Для Overview включите `metrics.prometheus` и обеспечьте доступность `api` на порту пода. Для конфигурации и списков достаточно CRD.
- Права `get` и `list` для `pods` в кластере или выбранном пространстве имён Traefik, `get` для `pods/proxy` в нём, `get` и `list` для `ingressroutes`, `middlewares` и `traefikservices` из `traefik.io`.

## Настройка

В **Settings → Plugins → headlamp-traefik-plugin** проверьте параметры. Порты по умолчанию соответствуют Helm-чарту Traefik.

| Параметр | По умолчанию | Назначение |
| --- | --- | --- |
| Traefik namespace | Все | Пустое значение ищет поды во всём кластере |
| Metrics port | `9100` | Порт метрик Prometheus в контейнере |
| API port | `8080` | Порт API Traefik с `/api/http/...` |

## Установка

В **Headlamp Desktop** откройте Plugin Catalog и найдите **Traefik**. При установке в кластере задайте [настройки Helm](https://headlamp.dev/docs/latest/installation/in-cluster/).

```yaml
pluginsManager:
  enabled: true
  configContent: |
    plugins:
      - name: headlamp-traefik-plugin
        source: https://artifacthub.io/packages/headlamp/headlamp-traefik-plugin/headlamp-traefik-plugin
```

Для ручной установки скачайте `headlamp-traefik-plugin-0.1.1.tar.gz` из [релиза](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-traefik-plugin-v0.1.1) и распакуйте в `~/.config/Headlamp/plugins` на Linux, `~/Library/Application Support/Headlamp/plugins` на macOS или `%APPDATA%\Headlamp\Config\plugins` на Windows.

Если Headlamp Desktop загружает сотни контекстов и плагин не запускается, попробуйте `headlamp --kubeconfig ~/.kube/small.yaml` с небольшим kubeconfig.

[Разработка](../developers/headlamp.md) · [Релизы](../../../RELEASING.md) · [Лицензия Apache-2.0](../../../headlamp/traefik/LICENSE)

Traefik — товарный знак Traefik Labs. Это независимый проект без официальной поддержки Traefik Labs.
