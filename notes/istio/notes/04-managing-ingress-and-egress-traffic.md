# 04. Managing Ingress and Egress Traffic

## Обзор главы
North-South трафик — трафик, проходящий через gateways. Разбираются ingress/egress gateways, ресурс Gateway, VirtualService, TLS termination и Kubernetes Gateway API.

К концу главы нужно уметь:

- Описывать назначение и функциональность ingress/egress gateways
- Настраивать Istio ingress gateway
- Экспонировать Kubernetes Service через gateway
- Включать TLS termination на gateway
- Объяснять Kubernetes Gateway API и его использование в Istio

## Ingress and Egress Gateways

Вопрос "как завести трафик внутрь mesh?" — в Kubernetes решается через Ingress resource + ingress controller. Экономичнее использовать одну точку входа (ingress gateway) для экспозиции нескольких внутренних приложений, чем каждый Service отдельно (хотя бывают редкие сценарии с несколькими ingress gateway).

### Inbound Traffic
**Ingress resource** экспонирует множественные endpoint'ы внешним клиентам (`http://hello.com`, `https://helloworld.com`) и маршрутизирует их к приложениям в кластере — единая точка входа, балансировка, контроль доступа. Сам ресурс не балансирует и не маршрутизирует трафик — это делает **ingress controller**, ресурс лишь конфигурирует контроллер. Контроллер обычно "экспонируется" через Kubernetes Service типа LoadBalancer (внешний IP).

### Outbound Traffic
**Egress gateway** — функционально то же самое, но для исходящего трафика: весь трафик, покидающий кластер, маршрутизируется через egress gateway.

## Gateways in Istio

В Istio и ingress, и egress controller — это инстансы Envoy proxy, конфигурируются одинаково (ingress/egress эквивалентны по реализации).

Istio поддерживает настройку gateway тремя способами:

- Kubernetes Ingress Resource
- Kubernetes Gateway API (**рекомендуемый метод на будущее**)
- Собственный ресурс Istio `Gateway`

> Istio's Gateway resource продолжает поддерживаться, но Ingress resource считается legacy.

Ресурс **Gateway** конфигурирует Envoy (порты, хосты, протоколы), поддерживает HTTP/HTTPS с simple или mutual TLS:
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: Gateway
metadata:
  name: my-gateway
spec:
  selector:
    istio: ingressgateway
  servers:
    - port:
        number: 80
        name: http
        protocol: HTTP
      hosts:
        - "example.com"
```
`selector` указывает лейблы ingress-контроллера.

### VirtualService
В отличие от Kubernetes Ingress Resource, Istio Gateway **не указывает, куда маршрутизировать трафик** — для этого нужен ресурс **VirtualService**. Чтобы Istio связал VirtualService с Gateway, нужно:

1. Указать имя Gateway в поле `gateways` VirtualService
2. Совпадение hostname в Gateway и VirtualService

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: traffic-rules
spec:
  hosts:
    - "example.com"
  gateways:
    - my-gateway
  http:
    - route:
        - destination:
            port:
              number: 5000
            host: my-service.default.svc.cluster.local
```
Комбинация двух ресурсов маршрутизирует HTTP-трафик на `example.com:80` → `my-service.default.svc.cluster.local:5000`.

```mermaid
flowchart LR
    Client((Внешний клиент)) -->|example.com:80| GW["Gateway\n(Envoy ingress)"]
    GW -.->|hostname match| VS["VirtualService\ntraffic-rules"]
    VS -->|route| Svc["my-service.default.svc.cluster.local:5000"]
```

## TLS Termination at the Gateway

Ключевая задача ingress gateway — шифровать трафик с внешними клиентами (TLS/HTTPS). Gateway resource поддерживает TLS для нескольких хостов — нужно указать приватные ключи и сертификат.

При TLS handshake сервер (ingress gateway) предъявляет сертификат, выданный для конкретного hostname(ов), подписанный доверенным CA (certificate authority). Приватные ключи и сертификат обычно хранятся в **Kubernetes Secret**, на который ссылается конфигурация Gateway:

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: Gateway
metadata:
  name: my-gateway
spec:
  selector:
    istio: ingressgateway
  servers:
    - port:
        number: 443
        name: https
        protocol: HTTPS
      tls:
        mode: SIMPLE
        credentialName: gateway-tls
      hosts:
        - "example.com"
```

### The `tls` Settings
Поле `mode` определяет режим применения TLS. Шесть режимов TLS (детали были в свёрнутом аккордеоне, не разворачивались):

- **SIMPLE** — обычный TLS (сервер предъявляет сертификат)
- **MUTUAL** — mTLS с явно заданными сертификатами
- **ISTIO_MUTUAL** — mTLS через встроенный Istio PKI/certificate management (подробнее — в главе про Security)
- **OPTIONAL_MUTUAL** — mTLS опционален
- **PASSTHROUGH** — TLS не терминируется на gateway, проксируется как есть
- **AUTO_PASSTHROUGH** — автоматический passthrough в зависимости от SNI

## Using the Gateway API

**Kubernetes Gateway API** — ролевая модель (role-oriented), generic/expressive/extensible дизайн. Достиг GA, версия 1.3.0 (на август 2025). Поддержка в Istio стабильна и для north-south (ingress), и для east-west (service mesh) сценариев. **В будущем Gateway API станет дефолтным API для traffic management в Istio.**

Ключевое отличие от Istio Gateway resource: при использовании Istio's Gateway мы конфигурируем уже развёрнутый инстанс gateway. С Gateway API ресурс `Gateway` **сам разворачивает и конфигурирует** gateway — при создании/обновлении автоматически провижинится Kubernetes Deployment и Service с тем же именем.

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: Gateway
metadata:
  name: my-gateway
spec:
  gatewayClassName: istio
  listeners:
    - name: default
      hostname: "example.com"
      port: 80
      protocol: HTTP
```
Термин `listeners` вместо `servers` (но по смыслу аналогичен Istio Gateway).

Для маршрутизации — специфичный для протокола ресурс: **HTTPRoute** для HTTP (также есть `TCPRoute`, `GRPCRoute` для других протоколов):
```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: HTTPRoute
metadata:
  name: my-service
  namespace: default
spec:
  parentRefs:
    - name: my-gateway
      namespace: default
  hostnames: ["example.com"]
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /hello
      backendRefs:
        - name: my-service
          port: 5000
```
`parentRefs` "прикрепляет" HTTPRoute к gateway (аналог `gateways` в VirtualService), `backendRefs` — куда маршрутизировать.

```mermaid
flowchart LR
    Client((Клиент)) -->|example.com:80| GW["Gateway API\nGateway resource\n(деплоит сам себя)"]
    GW -.->|parentRefs| HR["HTTPRoute\nmy-service"]
    HR -->|backendRefs, path /hello| Svc["my-service:5000"]
```

## Lab Exercises

- **LAB 4. Part 1. Configuring the Ingress Gateway** — PDF-задание на портале
- **LAB 4. Part 2. Gateways with the Kubernetes Gateway API** — PDF-задание на портале

## Chapter Summary
После главы нужно уметь:

- Описывать назначение и функциональность ingress/egress gateways
- Настраивать Istio ingress gateway через Istio Gateway resource и Kubernetes Gateway API
- Объяснять совместную работу VirtualService и Gateway для экспозиции сервисов
- Объяснять разные режимы TLS

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
