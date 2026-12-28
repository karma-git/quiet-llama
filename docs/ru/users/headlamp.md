# Как выбрать плагин Headlamp

[Headlamp](https://headlamp.dev/) показывает объекты Kubernetes с правами текущего пользователя. Если экран пуст, сначала проверьте контекст.

| Плагин | Что попробовать | Что проверить, если нет данных |
| --- | --- | --- |
| [Node Overview](node-overview.md) | По запросу `ns:payments is:noreq` найти поды без requests на CPU или память. | Права чтения нод и подов. Для фактического потребления нужен metrics-server. |
| [Traefik](traefik.md) | В **Configuration** найти маршрут по конкретному пути запроса. | Пространство имён и CRD группы `traefik.io`. Для Overview нужны прокси подов, API и порт метрик. |

В Headlamp Desktop откройте **Plugin Catalog**, установите нужный плагин и выберите кластер. Для общего экземпляра Headlamp используйте настройки `pluginsManager` из руководства по плагину.

## Проверка прав на чтение

Выполните команды в том же кластере и от имени того же пользователя, что и Headlamp. Укажите своё пространство имён Traefik.

```sh
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list ingressroutes.traefik.io --all-namespaces
kubectl auth can-i get pods --subresource=proxy -n traefik
```

Если для просмотра данных не хватает прав, запросите у администратора только нужные плагину разрешения.

[Разработка плагинов](../developers/headlamp.md)
