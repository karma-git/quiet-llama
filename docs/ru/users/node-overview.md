# Headlamp Node Overview

Карта нод и подов Kubernetes работает как плагин [Headlamp](https://headlamp.dev) и как отдельная страница через `kubectl proxy`. Каждая нода показана карточкой с полосами CPU и памяти. Квадраты внутри карточки обозначают поды. Плагин рисует их на общем canvas, чтобы карта оставалась отзывчивой на тысячах подов.

## Чтение карты

- Сгруппируйте ноды по зоне, типу инстанса, пулу или другой метке. Первыми в списке идут метки, которые действительно разделяют ноды на группы.
- Полосы сравнивают requests или limits с allocatable. Метка показывает фактическое потребление по metrics-server. Выше 85% полоса становится жёлтой, при превышении доступных ресурсов красной.
- Переключите цвет по пространству имён или состоянию пода (работает, не готов, ожидает, завершён, сбой, удаляется). Размеры квадратов можно выровнять или привязать к requests и limits по CPU или памяти.
- Введите `ns:payments is:noreq`, чтобы увидеть поды без requests на CPU или память. Условия объединяются через И. Остальные поды бледнеют. Доступны фильтры `ns:`, `node:`, `status:`, `owner:`, `is:noreq`, `is:nolimit` и поиск по тексту.
- Наведите указатель для просмотра requests, limits и потребления. Щелчок по поду или ноде открывает объект в Headlamp.

При расчёте requests учитываются обычные и вспомогательные контейнеры, пиковые требования init-контейнеров и накладные расходы пода.

## Права

Для нод и подов во всём кластере нужны `list` и `watch`. Для данных о потреблении установите [metrics-server](https://github.com/kubernetes-sigs/metrics-server) и разрешите `list` для `nodes` и `pods` в `metrics.k8s.io`. Если метрики недоступны, карта покажет `n/a`.

## Установка

В **Headlamp Desktop** откройте Plugin Catalog и найдите **Node Overview**. Для установки в кластере используйте [настройки Helm](https://headlamp.dev/docs/latest/installation/in-cluster/).

```yaml
pluginsManager:
  enabled: true
  configContent: |
    plugins:
      - name: headlamp-node-overview
        source: https://artifacthub.io/packages/headlamp/headlamp-node-overview/headlamp-node-overview
```

Можно доставить плагин в образе через init-контейнер. Примеры есть в [Dockerfile](../../../headlamp/node-overview/deploy/Dockerfile) и [headlamp-values.yaml](../../../headlamp/node-overview/deploy/headlamp-values.yaml).

Для ручной установки скачайте `headlamp-node-overview-0.2.1.tar.gz` из [релиза](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-node-overview-v0.2.1) и распакуйте в каталог плагинов.

| ОС | Каталог |
| --- | --- |
| Linux | `~/.config/Headlamp/plugins` |
| macOS | `~/Library/Application Support/Headlamp/plugins` |
| Windows | `%APPDATA%\Headlamp\Config\plugins` |

## Отдельное приложение

Из корня репозитория запустите приложение с локальным прокси Kubernetes. Проверьте текущий контекст перед запуском.

```sh
cd headlamp/node-overview
kubectl config current-context
npm ci
npm run serve
```

Откройте <http://127.0.0.1:8001/ui/>. Настройки и поиск сохраняются в URL после `#`. Ссылку можно добавить в закладки.

[Разработка и структура](../developers/headlamp.md) · [Релизы](../../../RELEASING.md) · [Лицензия Apache-2.0](../../../headlamp/node-overview/LICENSE)
