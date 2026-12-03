# 07. Observability in Istio

## Обзор главы
Логи, метрики, distributed tracing и инструменты для мониторинга и наблюдения за mesh.

К концу главы нужно уметь объяснять:

- Как собираются метрики в Istio
- Какие инструменты участвуют в сборе метрик
- Как кастомизировать метрики
- Как работает distributed tracing

## How Observability Data is Collected

Архитектура service mesh (весь трафик проходит через Envoy) хорошо подходит для сбора трейсов, логов и метрик. Прокси эмитят множество статистик — детальную информацию о входящих/исходящих соединениях/запросах, статистику circuit breaker, fault injection и т.д.

Istio использует **extension providers** для метрик, tracing и access logging. Провайдеры декларируются в секции `meshConfig` IstioOperator и конфигурируются/референсятся в ресурсе **Telemetry**.

- **Метрики**: дефолтный провайдер — **Prometheus** (open source система мониторинга). Визуализация — Grafana, Kiali.
- **Distributed tracing**: поддерживаемые бэкенды — Zipkin, Datadog, Skywalking, OpenTelemetry. Интеграция: установить tracing backend → добавить tracing provider в `meshConfig` → сконфигурировать через ресурс **Telemetry** (Telemetry API).

Istio **не устанавливает** бэкенды метрик/tracing сам — но в дистрибутиве есть sample-деплойменты Prometheus, Grafana, Jaeger, Kiali, Loki в `/samples/addons` (только для демо; для production — смотреть integrations в документации Istio).

## Metrics in Istio

### Proxy-level Metrics
По умолчанию Istio собирает небольшой набор proxy-level метрик (чтобы не перегружать backend и снизить overhead), но это конфигурируется.

Дефолтные collection keys (Table 7.1):

| Ключ | Описание | Пример статистики |
|---|---|---|
| `cluster_manager` | Статистика upstream-кластеров (эндпоинтов) | `envoy_cluster_manager_active_clusters` |
| `listener_manager` | Статистика discovery service листенеров | `envoy_listener_manager_lds_update_success` |
| `server` | Статистика самого Envoy (uptime, память, версия и т.д.) | `envoy_server_memory_allocated` |
| `cluster.xds-grpc` | Детальные метрики кластера с лейблом cluster_name | `envoy_cluster_circuit_breakers_default_cx_open{cluster_name="xds-grpc"}` |

### Customizing Proxy-level Metrics
Envoy решает, какие статистики включать/исключать через **inclusion/exclusion list** (можно указать только один список), с матчингом по prefix/suffix/exact/regex — конфигурируется в bootstrap-части конфигурации Envoy.

```
istioctl proxy-config bootstrap [pod_name]   # посмотреть bootstrap-конфиг прокси
```

Имя метрики кластера в Envoy: `cluster.[cluster_name].[statistics_name]`. Cluster name в Istio строится из направления трафика, порта, subset (если есть) и имени сервиса:
```
cluster.outbound|8000||backend.default.svc.cluster.local.upstream_cx_total
```

Настройка matcher — два варианта:

1. **Глобально в mesh config** (`proxyStatsMatcher` в IstioOperator):
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    defaultConfig:
      proxyStatsMatcher:
        inclusionRegexps:
          - ".*upstream_cx_.*"
```

2. **Per-proxy** через аннотацию `proxy.istio.io/config`:
```yaml
metadata:
  annotations:
    proxy.istio.io/config: |-
      proxyStatsMatcher:
        inclusionRegexps:
          - ".*upstream_cx_.*"
```
Для суффикса/префикса — поля `inclusionSuffixes`/`inclusionPrefixes`.

### Service-Level and Control Plane Metrics
Istio добавляет service-level метрики (latency, traffic, errors, saturation). Пример: `istio_requests_total` — метрика типа **COUNTER** с множеством лейблов (`destination_app`, `response_code`, `source_app`, `connection_security_policy` и т.д.).

Три типа метрик:

- **COUNTER** — монотонно растущее значение (число запросов)
- **GAUGE** — может расти и убывать (память, CPU, disk space)
- **HISTOGRAM** — распределение значений по диапазонам (например `istio_request_duration_milliseconds`, суммируется через перцентили)

Метрики и лейблы стандартизированы по mesh — можно сравнивать сервисы и переиспользовать дашборды.

Control plane тоже эмитит метрики (мониторинг самого Istio): `pilot_total_xds_rejects` (отклонённые XDS-ответы от pilot), `pilot_services` (число известных pilot сервисов), `pilot_xds_push_time` и др. Grafana add-on включает Istio Control Plane Dashboard.

### Customizing Service-Level Metrics (ресурс Telemetry)
**Telemetry** resource включает/выключает генерацию метрик и кастомизирует их измерения (dimensions). Применяется на уровне: mesh, namespace, или отдельный workload.

```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: metrics
  namespace: istio-system
spec:
  metrics:
    - providers:
        - name: prometheus
      overrides:
        - match:
            metric: REQUEST_COUNT
          tagOverrides:
            destination_port:
              value: "string(destination.port)"
            request_host:
              value: "request.host"
```
Деплой в `istio-system` → применяется mesh-wide.

### Создание override

1. Выбрать метрику (`match.metric`) или использовать `customMetric` (без валидации Istio)
2. Задать `mode`: `SERVER`, `CLIENT`, или `CLIENT_AND_SERVER` (по умолчанию `CLIENT`) — контролирует, для inbound/outbound/обоих модифицируется метрика
3. Задать `tagOverrides` — ключ = имя лейбла, значение = CEL-выражение (доступны все атрибуты Envoy). `operation` (по умолчанию `UPSERT`) — добавить/обновить или `REMOVE`

Пример удаления лейблов:
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: remove-labels
spec:
  metrics:
    - providers:
        - name: prometheus
      overrides:
        - match:
            metric: REQUEST_COUNT
          tagOverrides:
            response_code:
              operation: REMOVE
            request_protocol:
              operation: REMOVE
```
> На namespace/mesh/workload может быть только **один** Telemetry resource — все изменения метрик нужно объединять в одном ресурсе.

### Upstream and Downstream Peers
В значениях/выражениях можно использовать стандартные атрибуты Envoy peer metadata (имя пода, namespace, лейблы, workload name, версия Istio) с префиксом `upstream_peer` (outbound) или `downstream_peer` (inbound).

При вызове Pod A → Pod B: с точки зрения прокси Pod A — upstream-метаданные относятся к Pod B; с точки зрения прокси Pod B — наоборот. Атрибут `reporter` показывает, какой прокси репортит метрику: `source` (Pod A) или `destination` (Pod B).

### Envoy's Administrative UI
Каждый Envoy-прокси предоставляет админ UI со статистикой:
```
istioctl dashboard proxy [pod-name].[pod-namespace]
```
Статистика доступна на эндпоинтах `/stats` и `/stats/prometheus`.

## Distributed Tracing

Позволяет отследить запрос от входа в mesh через несколько микросервисов до финального назначения — понимание задержек (latency).

Основано на возможностях tracing Envoy. При инициации запроса Envoy генерирует уникальный ID и передаёт его через заголовок `x-request-id` между сервисами. Поддерживаемые бэкенды: Zipkin, Jaeger, Lightstep, OpenCensus Agent.

### Propagation заголовков
Чтобы связать спаны разных прокси в единый трейс, каждое приложение должно собирать заголовки входящего запроса и прикреплять их к исходящим запросам (получающий прокси поймёт, что это часть существующего трейса).

Все приложения должны прокидывать `x-request-id`. Zipkin/Jaeger/OpenCensus Agent/Stackdriver используют формат B3 multi-header:

- `x-b3-traceid`
- `x-b3-spanid`
- `x-b3-parentspanid`
- `x-b3-sampled`
- `x-b3-flags`

Другие бэкенды (Datadog, Lightstep) требуют других заголовков (иногда обрабатывается клиентскими библиотеками автоматически).

### Customizing Distributed Tracing
Настройка extension provider через IstioOperator (при установке с нуля):
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    enableTracing: true
    defaultConfig:
      tracing: {}
    extensionProviders:
      - name: localtrace
        zipkin:
          service: zipkin.istio-system.svc.cluster.local
          port: 9411
```
Для существующей установки — редактировать ConfigMap `istio` (namespace `istio-system`), секция `extensionProviders`.

Настройка через Telemetry resource — sampling rate, custom tags:
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: mesh-default
  namespace: istio-system
spec:
  tracing:
    - providers:
        - name: localtrace
      customTags:
        sometag:
          literal:
            value: my-value
        header_value_tag:
          header:
            name: x-user
            defaultValue: unknown
        env_value_tag:
          environment:
            name: PYTHON_VERSION
      randomSamplingPercentage: 100
```
`randomSamplingPercentage: 100` — все запросы репортятся в tracing backend. Теги: литерал, значение из заголовка (с дефолтом), значение из переменной окружения (если не задана — тег не добавляется). Направление трафика для tracing-конфигурации — `CLIENT`, `SERVER` или `CLIENT_AND_SERVER`.

## Logs

Самый простой вид телеметрии — **Envoy access logging**. Логи пишутся в stdout контейнера `istio-proxy`, смотрятся через `kubectl logs`.

Пример строки лога (Bookinfo):
```
[2024-01-25T23:00:43.001Z] "GET / HTTP/1.1" 200 - via_upstream - "-" 0 1683 3 2 "-" "curl/8.2.1" "0781918d-2349-9de7-b154-28e03d4c2224" "productpage:9080" "10.244.0.15:9080" inbound|9080|| 127.0.0.6:50011 10.244.0.15:9080 10.244.0.18:39774 outbound_.9080_._.productpage.default.svc.cluster.local default
```
Формат конфигурируется через шаблон с плейсхолдерами (`%START_TIME%`, `%RESPONSE_CODE%`, `%DURATION%` и т.д.).

При дефолтном профиле установки access logging нужно **явно включить** через Telemetry:
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: mesh-default
  namespace: istio-system
spec:
  accessLogging:
    - providers:
        - name: envoy
```
Можно фильтровать логи через CEL-выражения:
```yaml
spec:
  accessLogging:
    - providers:
        - name: envoy
      filter:
        expression: "response.code >= 500"
```

### Logging Extension Providers

- `envoyFileAccessLog` — Envoy file access log
- `envoyHttpAls` — Envoy HTTP access logging service
- `envoyTcpAls` — Envoy TCP access logging service
- `envoyOtelAls` — Envoy OpenTelemetry access logging service

Конфигурируются в IstioOperator (`meshConfig.extensionProviders`) или через ConfigMap `istio`:
```yaml
meshConfig:
  extensionProviders:
    - name: envoyfilelog
      envoyFileAccessLog:
        path: /var/log/mylog.txt
        logFormat:
          text: "%RESPONSE_CODE%:path=%REQ(:path)%"
```
Референс провайдера в Telemetry с доп. настройками (например, фильтр только 404):
```yaml
apiVersion: telemetry.istio.io/v1alpha1
kind: Telemetry
metadata:
  name: namespace-default
  namespace: default
spec:
  accessLogging:
    - providers:
        - name: envoyfilelog
      filter:
        expression: "response.code = 404"
```

## Lab Exercise
**Lab 7. Observing Traffic in Prometheus, Grafana, Jaeger, and Kiali** — PDF-задание на портале.

## Chapter Summary
После главы нужно уметь:

- Объяснять, как собираются метрики в Istio, и какие инструменты в этом участвуют
- Кастомизировать метрики под свои нужды
- Понимать концепцию distributed tracing
- Использовать Telemetry resource для кастомизации метрик

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
