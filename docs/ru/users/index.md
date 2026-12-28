# Руководство пользователя

Выберите задачу. В каждом руководстве перечислены свои зависимости. Компоненты можно устанавливать по отдельности.

## Kubernetes

| Задача | С чего начать |
| --- | --- |
| Выбрать плагин для Headlamp и проверить права | [Headlamp](headlamp.md) |
| Найти поды без requests или перегруженную ноду | [Node Overview](node-overview.md) |
| Найти IngressRoute по URL или проверить ошибки 5xx | [Traefik](traefik.md) |
| Развернуть несколько манифестов из файла values | [Helm Extra](../../../charts/extra/README.md) |
| Поднять одноразовый кластер и открыть Headlamp через Istio | [Лабораторная работа](../../../notes/istio/labs/1-istio-k3d/README.md) |

## Управление рабочим столом

[Расширение Freefall для Vicinae](vicinae.md) запускает задачи из лаунчера Linux. [Навык Freefall](freefall.md) подключает агента к установленному Freefall. Можно использовать один локальный Brain для обоих инструментов или установить только один из них.

Для первой проверки выполните `detect` по инструкции к навыку. При настоящем запуске Dry-run возможна передача экрана. Чтобы остановить клиент Linux из Vicinae, выберите **Freefall: Stop Agent** и проверьте состояние запуска в **Control Center**.

[Linux](linux.md) · [macOS](macos.md) · [Windows](windows.md) · [MCP](mcp.md)

[Руководство разработчика](../developers/index.md) · [Изучаем Istio](../learn/index.md)
