# Quiet Llama

Notes, labs, plugins for BB and Headlamp, and Helm charts for Kubernetes.

![Node Overview: карта подов, группировка нод по зонам и фильтр ns:payments](headlamp/node-overview/demo.gif)

Node Overview в standalone-режиме на демонстрационных данных. [Попробовать на своём кластере](headlamp/node-overview/README.md#standalone-app).

[Общая документация](https://karma-git.github.io/quiet-llama/) · [Локальная сборка](site/README.md)

- [BB Nexus](bb/nexus/README.md) — a palette editor and a project-based agent dashboard.
- [BB Nexus Usage](bb/nexus-usage/README.md) — token history and thread stats for any BB theme.
- [Istio](notes/istio/README.md) — конспект и [лаба на k3d](notes/istio/labs/1-istio-k3d/README.md).
- [Headlamp Node Overview](headlamp/node-overview/README.md) — карта нод и подов, метрики ресурсов и фильтры.
- [Headlamp Traefik](headlamp/traefik/README.md) — обзор трафика и маршрутов Traefik.
- [Helm Extra](charts/extra/README.md) — чарт для Kubernetes-манифестов из `extraDeploy`.

У каждого плагина свои зависимости и команды сборки. Изменения в компоненты вносятся здесь; порядок публикации и переключения со старых репозиториев описан в [инструкции по релизам](RELEASING.md).
