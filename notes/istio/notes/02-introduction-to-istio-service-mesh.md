# 02. Introduction to Istio Service Mesh

## Обзор главы
Глава вводит понятие service mesh, объясняет паттерн sidecar, архитектуру и ключевые возможности Istio, а также механизм инъекции и перенаправления трафика в sidecar.

К концу главы нужно уметь:

- Определять и описывать концепцию service mesh
- Описывать компоненты service mesh
- Объяснять возможности и функции Istio service mesh

## What is a Service Mesh?

**Service mesh** — выделенный инфраструктурный слой, обеспечивающий межсервисное взаимодействие микросервисов. Раньше логика сетевого взаимодействия была частью самого приложения (библиотеки вроде Hystrix для circuit breaking, Eureka/Ribbon для service discovery и load balancing).

Проблемы библиотечного подхода:

- Пересборка приложений при каждом изменении библиотеки
- Конфигурация специфична для приложения
- Выбор библиотеки зависит от языка программирования приложения
- Сложно и подвержено ошибкам единообразно применять сетевую логику на флоте приложений

Идея service mesh — вынести сетевую логику из приложения в отдельный слой, реализованный как "mesh" сетевых прокси, развёрнутых рядом с каждым приложением. Это разделяет ответственность: сетевые вопросы — домен операторов, логика приложения — домен разработчиков.

### The Sidecar

Паттерн развёртывания прокси (по одному рядом с каждым инстансом приложения) — **sidecar pattern**. Весь трафик к приложению и от него перехватывается и обрабатывается sidecar'ом. Приложение не знает о существовании sidecar'а и не зависит от языка программирования.

```mermaid
flowchart LR
    subgraph Pod
        direction TB
        Sidecar["Sidecar"]
        App["Application"]
        Sidecar -->|to app| App
        App -->|from app| Sidecar
    end
    In(( )) -->|Inbound traffic| Sidecar
    Sidecar -->|Outbound traffic| Out(( ))

    style In fill:#e6007e,stroke:#e6007e
    style Out fill:#6f2da8,stroke:#6f2da8
```
*Figure 2.1: Sidecar pattern — inbound (розовый) и outbound (фиолетовый) трафик проходит через sidecar до/после приложения.*

### The Data Plane
Совокупность sidecar'ов называется **data plane** service mesh'а. Каждый sidecar настраивается и обрабатывает трафик согласно конфигурации, которую ему поставляет **control plane**. Control plane выполняет две задачи:

1. Транслирует конфигурацию операторов в формат, понятный sidecar'ам
2. Пушит конфигурацию в sidecar'ы

## Istio Service Mesh

Istio — open source реализация service mesh, изначально разработанная инженерами Lyft, Google и IBM. Сегодня Istio — часть CNCF landscape, один из ведущих service mesh.

### Istio Service Mesh Features
Data plane Istio построен из **Envoy proxy** (изначально разработан в Lyft) — open source, высокопроизводительный proxy для cloud native приложений. Envoy расширяем через Wasm или C++ фильтры, которые можно встраивать в обработку запросов для сбора метрик (latency, failure rates и т.д.).

**Istio ambient mesh** (изначальный вклад Google и Solo.io) убирает необходимость в sidecar — рассматривается в отдельной главе курса.

Control plane (istiod) + флот Envoy-прокси (data plane) обеспечивают категории функциональности (детали были свёрнуты в аккордеоне на странице):

- Traffic Management
- Observability
- Security
- Extensibility

### Istio Service Mesh Architecture
Control plane Istio состоит из бинарника **istiod**, который обеспечивает:

- Service discovery (автоматическое обнаружение всех сервисов в Kubernetes-кластере)
- Конфигурацию data plane
- Управление workload-сертификатами

Оператор использует Istio CRD (Custom Resource Definitions) для конфигурации разных аспектов mesh — применяет YAML-конфигурацию к control plane, control plane валидирует её, транслирует в конфигурацию для прокси (Envoy config) и пушит в data plane.

## Validating the Configuration and Injecting Sidecars

### Automatically Injecting Sidecars
Для валидации конфигурации и автоматической инъекции sidecar-прокси в Kubernetes Deployments Istio использует два admission webhook:

- **Validating admission webhook** — валидирует конфигурацию Istio
- **Mutating admission webhook** — автоматически инжектит sidecar-прокси в Deployments

Инъекция управляется лейблами namespace (`istio-injection=enabled`) — при установке лейбла на namespace все новые поды автоматически получают sidecar.

Управление инъекцией:

- На уровне пода — аннотация `sidecar.istio.io/inject: false` предотвращает инъекцию, даже если namespace размечен
- Лейбл `istio.io/rev` — для управления control plane upgrade через revisions. Если одновременно установлены `istio-injection=enabled` и revision-лейбл, приоритет у `istio-injection`, используется дефолтная ревизия Istio (может быть нежелательно при нескольких control plane в процессе апгрейда)

### Manually Injecting Sidecars
Ручная инъекция — команда `istioctl kube-inject`: на вход Deployment YAML, на выход тот же YAML с добавленным sidecar. Можно указать специфичную конфигурацию инъекции и mesh-конфигурацию. Минус ручной инъекции — нужно перезапускать команду для каждого релиза Istio с соответствующим Istio CLI.

Для кастомизации шаблонов инъекции — ConfigMap `istio-sidecar-injector` в namespace `istio-system`, определяет шаблоны инъекции для подов. Есть экспериментальная возможность задавать под-специфичные кастомные шаблоны через аннотацию `inject.istio.io/templates`.

## Sidecar Traffic Redirection

### Sidecar Traffic Redirection
Для работы sidecar mode поды должны быть настроены так, чтобы весь входящий/исходящий трафик прозрачно перенаправлялся на sidecar-прокси.

При инъекции Istio также добавляет init-контейнер **istio-init**, который запускается до остальных контейнеров пода. Он настраивает сетевое перенаправление внутри пода — маршрутизирует весь трафик через sidecar с помощью iptables и routes.

Для работы init-контейнеру нужны capabilities `NET_ADMIN` и `NET_RAW` — требует повышенных Kubernetes RBAC прав у операторов, что может быть проблемой безопасности.

Альтернатива — **Istio CNI plugin**, заменяет `istio-init`, выполняет те же действия, но не требует повышенных RBAC прав у операторов, деплоящих workload'ы.

### Ports Used by the Sidecar
Несколько портов зарезервированы под Envoy proxy — приложения не должны их использовать во избежание конфликтов.

Два основных порта Envoy:

- **15006** — inbound порт: весь трафик, направленный в под, перенаправляется сюда правилами iptables
- **15001** — outbound порт: трафик, исходящий из приложения, перенаправляется сюда перед отправкой к месту назначения

```mermaid
flowchart LR
    In((Inbound)) -->|"① iptables"| IPT["iptables rules"]
    IPT -->|"②"| P1["Envoy :15006"]
    P1 -->|"③"| App["Application :8000"]

    App -.->|"① outbound request"| IPT2["iptables rules"]
    IPT2 -->|"②"| P2["Envoy :15001"]
    P2 -->|"③"| Out((Destination))
```
*Пример из курса: запрос к приложению на порту 8000 (розовые стрелки) перехватывается iptables (1), классифицируется как inbound, направляется на порт 15006 Envoy (2), Envoy обрабатывает через фильтры и отдаёт на порт 8000 приложения (3). Обратный путь (фиолетовые стрелки) — исходящий запрос перехватывается iptables (1), классифицируется как outbound, направляется на порт 15001 (2), Envoy отправляет запрос к месту назначения (3).*

Другие зарезервированные порты: Envoy admin port (15000), HBONE-порты для ambient mode (15008, 15009), telemetry port (15020), health check port (15021) и другие.

## Chapter Summary
После главы вы должны уметь:

- Определять и описывать концепцию service mesh
- Описывать sidecar-паттерн перехвата трафика
- Обсуждать ключевые возможности и архитектуру Istio
- Объяснять процесс инъекции sidecar-прокси

## Knowledge Check
В конце главы — необязательный (не оцениваемый) квиз для самопроверки. Пройти интерактивно на портале самостоятельно.
