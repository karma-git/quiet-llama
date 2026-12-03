# 05. Managing Traffic with Istio

## Обзор главы
East-West трафик — трафик между сервисами внутри mesh. Разбираются ресурсы для маршрутизации трафика: subset'ы, HTTP matching, rewrite/redirect, weight-based routing, mirroring, заголовки, TLS/TCP matching, DestinationRule, ServiceEntry.

К концу главы нужно уметь:

- Объяснять роль VirtualService в маршрутизации трафика
- Реализовывать маршрутизацию через subset'ы
- Настраивать HTTP traffic matching, rewrites, CORS policies
- Реализовывать weight-based routing и traffic mirroring
- Манипулировать заголовками запроса/ответа
- Маршрутизировать TLS/HTTPS и TCP трафик
- Определять политики через DestinationRule
- Управлять внешними сервисами через ServiceEntry

## Traffic Management Resources

### VirtualService Resource
**VirtualService** — ресурс, где настраиваются правила маршрутизации трафика: к какому destination направлять трафик для конкретного host. Можно маршрутизировать напрямую или матчить по HTTP-атрибутам (пути, заголовки, методы) и направлять по результату матчинга.

Направлять можно к отдельным Kubernetes Services или к **subsets** (логическим срезам) одного Service — типичный сценарий: A/B тестирование, canary rollout, роутинг между версиями сервиса.

### Проблема версионирования через отдельные Service
Наивный подход — создать `backend-v2.default.svc.cluster.local` как отдельный Service — требует хардкодить логику выбора версии на фронтенде (пересборка/редеплой кода).

```mermaid
flowchart TB
    subgraph Cluster["Kubernetes cluster"]
        FE["frontend"]
        SVC1["Service v1\nbackend-v1"]
        SVC2["Service v2\nbackend-v2"]
        SVC1 --> P1["Pod v1"]
        SVC1 --> P1b["Pod v1"]
        SVC2 --> P2["Pod v2"]
        FE -.->|"backend-v1.default.svc.cluster.local\n❌ требует правок фронтенда"| SVC1
        FE -.->|"backend-v2.default.svc.cluster.local\n❌"| SVC2
    end
```

### Subsets — решение
**Subset** представляет отдельный Kubernetes Deployment одного и того же сервиса. FQDN Service остаётся общим (`backend.svc.cluster.local`), а различие — в лейблах селектора.

Версионно-независимый Service использует общий лейбл (`app: backend`), объединяющий поды из всех Deployment'ов. Subset'ы (`v1`, `v2`) добавляют дополнительный лейбл (`version: v1`/`v2`), который в сочетании с общим лейблом Service уникально таргетирует поды конкретного Deployment'а.

### DestinationRule — где определяются subsets
```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: backend-destinations
spec:
  host: backend.default.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
```
Маршрутизация на subset в VirtualService:
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: traffic-rules
spec:
  hosts:
    - "backend.default.svc.cluster.local"
  http:
    - route:
        - destination:
            host: backend.default.svc.cluster.local
            subset: v2
            port:
              number: 5000
```

## HTTP Traffic Matching

VirtualService позволяет матчить входящие запросы по атрибутам и направлять согласно результату:
```yaml
http:
  - match:
      - uri:
          prefix: "/api/v1"
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
          port:
            number: 5000
```

Атрибуты для матчинга (Table 5.1):

| Атрибут | Описание |
|---|---|
| `scheme` | Case-sensitive матч HTTP-схемы (http/https) |
| `method` | Case-sensitive матч HTTP-метода (GET, POST, DELETE...) |
| `authority` | Case-sensitive матч HTTP authority pseudo-header |
| `headers` | Матч по значению заголовка. Пустое значение `{}` — проверка наличия заголовка |
| `withoutHeaders` | Инверсия `headers` |
| `port` | Матч по порту хоста |
| `sourceLabels` | Матч по лейблам source workload |
| `gateways` | Матч по именам gateway, где применяются правила |
| `queryParams` | Матч по query-параметрам |
| `sourceNamespace` | Матч по namespace источника запроса |

Способы матчинга URI:

- **prefix** — совпадение по префиксу (`/api/v1` матчит `/api/v1/helloworld`, но не `/helloworld/api/v1`)
- **exact** — точное совпадение (`/api/v1` НЕ матчит `/api/v1/helloworld`)
- **regex** — регулярное выражение, самый гибкий вариант; также `ignoreUriCase: true` для case-insensitive матчинга по URI

### Fallback (else-ветка)
Без fallback-маршрута несовпавший запрос получает HTTP 404. Fallback — второй `route` без `match`, добавленный ниже по списку (правила внутри одного VirtualService обрабатываются по порядку сверху вниз):
```yaml
http:
  - match:
      - uri:
          prefix: "/api/v1"
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
          port: { number: 5000 }
  - route:
      - destination:
          host: fallback.default.svc.cluster.local
          port: { number: 3000 }
```
> Если несколько VirtualService конфигурируют один и тот же host, Istio мержит правила, но порядок недетерминирован — на него нельзя полагаться.

## HTTP Rewrites and Redirects

### rewrite (uri)
Переписывает URI перед пересылкой запроса:
```yaml
http:
  - match:
      - uri:
          prefix: "/v2/payments"
    rewrite:
      uri: /payments
    route:
      - destination:
          host: payments.default.svc.cluster.local
          subset: v2
```

### uriRegexRewrite
Более сложный rewrite через regex capture groups:
```yaml
http:
  - match:
      - uri:
          regex: /endpoint/(.*)
    rewrite:
      uriRegexRewrite:
        match: /endpoint/(.*)
        rewrite: /\1
    route:
      - destination:
          host: some-service.default.svc.cluster.local
          port: { number: 5000 }
```

### redirect (HTTP 301)
```yaml
http:
  - match:
      - uri:
          exact: /api/login
    redirect:
      uri: /login
      authority: login.prod.svc.cluster.local
```
Дополнительные поля redirect: `port`/`derivePort` (`FROM_PROTOCOL_DEFAULT` — 80/443 по протоколу, `FROM_REQUEST_PORT` — порт запроса), `scheme` (переопределение http/https), `redirectCode` (по умолчанию 301).

### CORS Policy (`corsPolicy`)
Настраивается на уровне destination:

| Поле | CORS-заголовок |
|---|---|
| `allowOrigins` (prefix/exact/regex) | `Access-Control-Allow-Origin` |
| `allowMethods` | `Access-Control-Allow-Methods` |
| `allowHeaders` | `Access-Control-Allow-Headers` |
| `exposeHeaders` | `Access-Control-Expose-Headers` |
| `maxAge` | `Access-Control-Max-Age` |
| `allowCredentials` | `Access-Control-Allow-Credentials` |

### AND/OR семантика в match

- **OR** — два отдельных элемента списка под `match` (каждый начинается с `-`)
- **AND** — оба условия внутри одного элемента списка

```yaml
# OR: uri ИЛИ headers
match:
  - uri: { prefix: "/api/v1" }
  - headers: { x-user: { exact: ricky } }

# AND: uri И headers одновременно
match:
  - uri: { prefix: "/api/v1" }
    headers: { x-user: { exact: ricky } }
```
Несколько блоков `match` в списке всегда работают по OR-семантике; правила обрабатываются по порядку, срабатывает первое истинное.

## Weight-based Routing

Разделение трафика по весам между destination'ами (без subset'ов):
```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
          weight: 90
      - destination:
          host: another-service.prod.svc.cluster.local
          weight: 10
```
Istio вычисляет процент как `weight / сумма всех весов` (два destination с весом 1 каждый → по 50%). Используется для canary deployments.

### Traffic Mirroring
Дублирует входящий запрос и отправляет его в mirrored-сервис — тестирование на production-трафике без влияния на продакшн:
```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
          port: { number: 5000 }
    mirrors:
      - destination:
          host: new-service.default.svc.cluster.local
          port: { number: 8000 }
        percentage:
          value: 50
```
В логах Envoy у mirrored-сервиса hostname получает суффикс `-shadow` (например `backend.default.svc.cluster.local-shadow`).

## Manipulating Headers

Управление заголовками запроса/ответа на двух уровнях — глобально (VirtualService) и на уровне отдельного route/destination:

- **set** — перезаписывает значение заголовка, если он уже есть
- **add** — добавляет значение (comma-separated список, если заголовок уже существует)
- **remove** — удаляет заголовок

```yaml
http:
  - headers:
      request:
        set:
          service-name: "backend"
      response:
        set:
          from-service: "backend"
    match:
      - uri: { prefix: /v1 }
    route:
      - destination:
          host: backend.default.svc.cluster.local
          subset: v1
        headers:
          request:
            set:
              subset: v1
          response:
            add:
              from-service: "v1"
            remove:
              - user-agent
      - destination:
          host: backend.default.svc.cluster.local
          subset: v2
        headers:
          response:
            add:
              from-service: "v2"
```

## TLS/HTTPS and TCP Traffic Matching

Помимо HTTP, Istio маршрутизирует TLS/HTTPS (`tls` поле) и TCP (`tcp` поле) трафик. Типичный сценарий — матч по порту + SNI host для нетерминированного TLS:
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: tls-traffic-rules
spec:
  hosts:
    - "*.backend.com"
  gateways:
    - my-gateway
  tls:
    - match:
        - port: 443
          sniHosts:
            - payments.backend.com
      route:
        - destination:
            host: payments.default.svc.cluster.local
```

Атрибуты матчинга TLS/HTTPS и TCP (Table 5.4):

| Атрибут | Описание |
|---|---|
| `sniHosts` | Список SNI для матча (не для TCP-правил). SNI host должен быть подмножеством host в VirtualService |
| `destinationSubnets` | Матч по IPv4/IPv6 адресам назначения |
| `port` | Матч по порту |
| `sourceLabels` | Матч по лейблам source workload |
| `gateways` | Матч по именам gateway |
| `sourceNamespace` | Матч по namespace источника |

## Destination Rules

**DestinationRule** определяет политики, применяемые к трафику **после** маршрутизации (в отличие от VirtualService, который решает, куда маршрутизировать). Настраивает: load balancing, connection pool size, outlier detection, circuit breaking и т.д.

Как и VirtualService, использует `host`, но также вводит **workload selector** (лейблы для выбора конкретного набора подов/VM) — селекторы не работают между namespace.

### Traffic Policies (`trafficPolicy`)
Управляет:

- Алгоритмами балансировки нагрузки
- Настройками connection pool
- Outlier detection
- TLS-настройками
- Tunneling settings

Настраивается глобально по host или с переопределением на уровне порта.

Четыре алгоритма балансировки (дефолт — **Least Request**):

- **Least Request** — выбор эндпоинта с наименьшим числом активных запросов
- **Random** — случайный выбор
- **Round Robin** — по кругу
- **Passthrough** — прямой проброс без балансировки

Для Least Request и Round Robin — опция `warmupDurationSecs`: новые эндпоинты держатся в "разогревочном" режиме, трафик на них увеличивается постепенно (использует slow start Envoy).

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
metadata:
  name: backend
spec:
  host: backend.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      simple: LEAST_REQUEST
      warmupDurationSecs: 5s
```

## External Services (ServiceEntry)

`outboundTrafficPolicy.mode` по умолчанию `ALLOW_ANY` — sidecar'ы могут обращаться к любым сервисам вне service registry Istio (вне mesh). При `REGISTRY_ONLY` — доступ к хостам без записи в registry блокируется.

**ServiceEntry** делает внешний сервис частью mesh — добавляет hostname в service registry, позволяет использовать его в DestinationRule, VirtualService и других CRD.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: ServiceEntry
metadata:
  name: github-api
spec:
  hosts:
    - api.github.com
  location: MESH_EXTERNAL
  resolution: DNS
  ports:
    - name: https
      number: 443
      protocol: TLS
```

- `location`: `MESH_EXTERNAL` (снаружи mesh, mTLS отключён — обычно нет sidecar) или `MESH_INTERNAL` (внутри mesh)
- `resolution`: `DNS` (без явных эндпоинтов) или `STATIC` (с явно заданными эндпоинтами)

Пример со статическими эндпоинтами (например, набор MongoDB инстансов) и CIDR-диапазоном адресов:
```yaml
apiVersion: networking.istio.io/v1beta1
kind: ServiceEntry
metadata:
  name: external-svc-db
spec:
  hosts:
    - mydb.somedomain   # не используется
  addresses:
    - 192.192.192.192/24   # VIP-диапазон
  ports:
    - number: 27018
      name: mongodb
      protocol: MONGO
  location: MESH_INTERNAL
  resolution: STATIC
  endpoints:
    - address: 2.2.2.2
    - address: 3.3.3.3
```

## Lab Exercise
**LAB 5. Matching and Routing Traffic Between Services** — PDF-задание на портале.

## Chapter Summary
После главы нужно уметь:

- Объяснять роль VirtualService в маршрутизации трафика Istio
- Реализовывать HTTP traffic matching, rewrites, weight-based routing, traffic mirroring
- Манипулировать заголовками запроса/ответа
- Определять политики через DestinationRule
- Управлять внешними сервисами через ServiceEntry

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
