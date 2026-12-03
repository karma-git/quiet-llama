# 09. Ambient Mode

## Обзор главы
Ambient mode — архитектурная альтернатива sidecar-модели, не требующая sidecar'ов. Разделяет L4 и L7 policy между двумя новыми компонентами: **ztunnel** и **waypoint proxy**.

К концу главы нужно уметь:

- Описывать архитектуру ambient mode
- Объяснять traffic flows в ambient mode
- Реализовывать traffic management в ambient mode
- Использовать waypoint proxy для L7 traffic management

## What is Ambient Mode?

Ambient mode — более лёгкий способ развёртывания и работы service mesh по сравнению с sidecar-моделью:

- **ztunnel** (per-node компонент) — mTLS, identity, L4 traffic management
- **waypoint proxy** (инстанс Envoy) — L7 traffic management

Позволяет внедрять service mesh инкрементально, с меньшим риском. Меньше компонентов (нет sidecar на каждое приложение) → меньше потребление инфраструктурных ресурсов, выше производительность.

## How is Ambient Mode Different?

В sidecar-модели Envoy перехватывает весь трафик пода, init-контейнер настраивает iptables/routing при старте. В ambient mode перехват трафика делается иначе — через **CNI plugin (istio-cni)**, работающий на каждой node.

Процесс `istio-cni` для подов, входящих в ambient mode:

1. Заходит в network namespace пода, настраивает правила редиректа — весь трафик пода прозрачно перенаправляется на ztunnel node'а
2. Сообщает ztunnel'у о необходимости открыть локальный proxy listening port внутри network namespace пода, передаёт low-level Linux file descriptor этого namespace
3. Ztunnel поднимает инстанс прокси и listen port, выделенные для пода — под добавлен в ambient mode

Редирект происходит внутри пода и его network namespace (аналогично sidecar-подходу) — правила в network namespace хоста не меняются, поэтому подходит любая реализация CNI.

## Ztunnel Proxy

**Ztunnel** — прокси на Rust, отвечает за mTLS, аутентификацию, L4 авторизацию и телеметрию в ambient mode. Маршрутизирует трафик к подам и от подов, входящих в ambient mesh.

Развёрнут как **DaemonSet** (по инстансу на каждой node), отвечает за трафик своей node. Ztunnel'ы разных node соединены через защищённый туннельный протокол **HBONE** (HTTP-Based Overlay Network Environment) — туннелирование сырого TCP поверх HTTP через HTTP CONNECT, порт **15008**, mTLS с mesh workload-сертификатами (SPIFFE identities).

При старте ztunnel подключается к control plane Istio и получает конфигурацию: все поды на своей node + информация о подах на других node (namespace, IP, workload name, service account, L4 authorization policies) — это нужно для enforcement L4-правил.

## Waypoint Proxy

Ztunnel отвечает только за L4-трафик и авторизацию. Для L7 traffic management и authorization policies — опциональный компонент **waypoint proxy** (инстанс Envoy, обрабатывает L7). Не обязателен, если приложения не используют L7-фичи или authorization policy.

Нужен waypoint для: routing/matching по атрибутам запроса, fault injection, authorization policy на основе HTTP-концепций.

Waypoint развёртывается через **Kubernetes Gateway resources** — Istio CLI имеет subcommand'ы генерации/применения/листинга waypoint'ов. Waypoint — это Gateway со специальным gatewayClassName `istio-waypoint`.

По умолчанию waypoint обрабатывает трафик только для сервисов своего namespace. Чтобы waypoint обрабатывал трафик для конкретных workload'ов — лейбл `istio.io/waypoint-for=workload` на Gateway.

Waypoint не используется, пока явно не назначен: на namespace (или сервис) вешается лейбл `istio.io/use-waypoint` со значением имени waypoint'а. При назначении — запросы к сервисам в этом namespace (или к конкретному сервису) маршрутизируются через waypoint для L7-обработки и policy enforcement перед доставкой к destination workload.

> Ambient mode не вводит новых ресурсов для конфигурации трафика/безопасности — используются те же CRD (VirtualService, DestinationRule, AuthorizationPolicy и т.д.), что и в sidecar mode.

## Traffic Flows

### Ztunnel Traffic Flow (без waypoint)
Простейший сценарий — по одному ztunnel на каждой node, без waypoint. Трафик от пода на Node A к поду на Node B перехватывается ztunnel'ом и туннелируется через общий HBONE-туннель между ztunnel'ами node'ов.

```mermaid
flowchart LR
    subgraph NodeA["Node A"]
        A["Pod A"] --> ZA["ztunnel"]
    end
    subgraph NodeB["Node B"]
        ZB["ztunnel"] --> B["Pod B"]
    end
    ZA -->|"HBONE\n(mTLS, SPIFFE identity)"| ZB
```
mTLS используется для шифрования, SPIFFE identities — для идентификации workload'ов с обеих сторон (как и в sidecar mode). Между подами на одной node трафик так же проходит через ztunnel — для enforcement L4 policy и сбора телеметрии.

### Waypoint Traffic Flow (с waypoint)
Когда нужна L7-обработка: ztunnel сначала туннелирует трафик через HBONE к **waypoint proxy** (может быть развёрнут на любой node кластера). Waypoint применяет L7-политики и отправляет трафик через второй HBONE-туннель к ztunnel на node назначения.

```mermaid
flowchart TB
    WP["Waypoint proxy\n(L7 policy enforcement)"]
    subgraph NodeA["Node A"]
        A["Pod A"] --> ZA["ztunnel"]
    end
    subgraph NodeB["Node B"]
        ZB["ztunnel"] --> B["Pod B"]
    end
    ZA -->|HBONE| WP
    WP -->|HBONE| ZB
```

### Status and Migration
Ambient mode достиг **General Availability (GA) в Istio 1.24** (анонс 6 ноября 2024). На момент написания курса Istio на версии 1.26.

Сайт Ambient Mesh предоставляет ресурсы по изучению ambient mode, включая **ambient migration tool** — инструмент для анализа работающего кластера и помощи в миграции с sidecar на ambient mode. Статья "Migrating to ambient mesh from Istio in sidecar mode" — пошаговое руководство.

## Lab Exercise
**Lab 9. Installing and Using Ambient Mode** — PDF-задание на портале.

## Chapter Summary
После главы нужно уметь:

- Описывать архитектуру ambient mode и её отличия от sidecar mode
- Объяснять роль ztunnel и waypoint proxy
- Понимать использование istio-cni и концепцию in-pod redirection

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
