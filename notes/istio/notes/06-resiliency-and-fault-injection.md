# 06. Resiliency and Fault Injection

## Обзор главы
Возможности resiliency и fault injection в Istio для тестирования отказоустойчивости сервисов.

К концу главы нужно уметь:

- Настраивать request timeouts и retries
- Реализовывать circuit breakers и outlier detection
- Применять fault injection (aborts и delays) для тестирования

## Strategies and Goals for Resiliency

**Resiliency** — способность сервисов восстанавливаться после сбоев и продолжать функционировать. Цель — вернуть сервисы в полностью рабочее состояние после сбоя.

Важная часть resiliency — тестирование и мониторинг: тестировать сервисы на разные условия отказа, чтобы уметь их детектировать и восстанавливаться. Istio поддерживает инъекцию faults и delays в вызовы сервисов для тестирования устойчивости.

Одна из стратегий resiliency, уже упомянутая ранее, — **load balancing** (распределение нагрузки трафика между несколькими хостами).

## Request Timeouts and Retries

### Request Timeouts
Timeout — время ожидания Envoy proxy ответа от сервиса. По умолчанию в Istio **timeout'ы отключены**. Настраиваются в поле `timeout` VirtualService:
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: backend
spec:
  hosts:
    - backend.default.svc.cluster.local
  http:
    - route:
        - destination:
            host: backend.default.svc.cluster.local
      timeout: 2s
```
Превышение таймаута → HTTP 504 Gateway Timeout. Таймаут можно переопределить на уровне отдельного запроса заголовком `x-envoy-upstream-rq-timeout-ms`.

### Retries
Дефолтная политика ретраев в Istio: **2 попытки** (интервал ≥25ms) при HTTP 503, для всех сервисов mesh. После 2 неудач — ошибка возвращается вызывающему.

```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
    retries:
      attempts: 5
      perTryTimeout: 1s
```

### Retry Configurations with Conditions
Можно указать конкретные статус-коды для ретрая через `retryOn` (через запятую для нескольких):
```yaml
retries:
  attempts: 5
  perTryTimeout: 1s
  retryOn: "409"
  # или "409, 503, 500"
```
> Kubernetes Gateway API тоже поддерживает timeouts и retries в HTTPRoute. На август 2025 timeouts в HTTPRoute — GA (standard channel), retries — экспериментальны. Со временем Istio перейдёт на Gateway API как основной механизм traffic management.

## Circuit Breaker and Outlier Detection

Circuit breaker и outlier detection настраиваются для destination host в ресурсе **DestinationRule**, через `connectionPool` (объём соединений к хосту) и `outlierDetection` (вывод нездоровых хостов из пула балансировки).

### Circuit Breakers (`connectionPool`)
Настройки connection pool конфигурируют circuit breaker в Envoy. Паттерн circuit breaker — fail fast при достижении лимитов, вместо перегрузки хоста продолжающимися подключениями.

Настройки разделены на TCP (применяются и к HTTP, и к TCP-соединениям) и HTTP. При превышении любого порога — вызывающий получает **HTTP 503**.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
metadata:
  name: backend
spec:
  host: backend.default.svc.cluster.local
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 5
        connectTimeout: 5s
        maxConnectionDuration: 15s
      http:
        http1MaxPendingRequests: 10
        http2MaxRequests: 5
        maxRequestsPerConnection: 2
```
`tcp.*` — макс. число соединений, таймаут соединения, макс. длительность соединения (все опциональны, есть дефолты).
`http.*` — применяется к HTTP1.1, HTTP2, gRPC: макс. активных запросов, запросов в очереди, запросов на соединение и т.д.

**Важно**: после срабатывания circuit breaker хост **остаётся** в пуле балансировки (не удаляется) — за это отвечает outlier detection.

### Outlier Detection
Работает вместе с circuit breaker — детектирует failing-хосты и **выводит их** из пула балансировки. Две группы настроек:

1. Порог последовательных ошибок для вывода (ejection)
2. Настройки самого ejection (длительность, максимальный процент выводимых хостов)

```yaml
    outlierDetection:
      consecutive5xxErrors: 10
      interval: 5s
      baseEjectionTime: 10s
      maxEjectionPercent: 20
```

- `consecutive5xxErrors: 10` — порог: 10 последовательных 5xx (например, от сработавшего circuit breaker)
- `baseEjectionTime: 10s` — на сколько выводится хост
- `interval: 5s` — с какой периодичностью анализируются failing-хосты/метрики
- `maxEjectionPercent: 20` — не более 20% нездоровых хостов выводится одновременно (например, из 100 подов при массовом отказе будет выведено не более 20)

## Fault Injection

Механизм тестирования устойчивости — два типа сбоев, оба настраиваются в **VirtualService**, поле `fault` на уровне route:

- **Aborts** — имитация отказов апстрим-сервисов (HTTP error codes или TCP connection failures)
- **Delays** — имитация задержек сети или перегруженных сервисов

### delay
```yaml
http:
  - fault:
      delay:
        percentage:
          value: 50
        fixedDelay: 8s
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
8-секундная задержка для 50% запросов к backend.

### abort (httpStatus)
```yaml
http:
  - fault:
      abort:
        percentage:
          value: 10
        httpStatus: 404
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
10% запросов получат HTTP 404.

### abort (grpcStatus)
```yaml
http:
  - fault:
      abort:
        percentage:
          value: 1
        grpcStatus: "PERMISSION_DENIED"
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
1% запросов получат gRPC-статус `PERMISSION_DENIED`. `httpStatus` — integer, `grpcStatus` — строка (полный список gRPC статус-кодов — на GitHub).

## Lab Exercise
**Lab 6. Configuring a Circuit Breaker** — PDF-задание на портале.

## Chapter Summary
После главы нужно уметь:

- Настраивать request timeouts и retries
- Реализовывать circuit breakers и outlier detection
- Применять fault injection (aborts и delays) для тестирования

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
