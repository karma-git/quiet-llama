# 08. Security

## Обзор главы
Концепции безопасности в Istio: identity (SPIFFE), разница между аутентификацией и авторизацией, настройка authorization policies, mTLS.

К концу главы нужно уметь:

- Описывать управление сертификатами в cloud native окружениях
- Реализовывать mutual TLS (mTLS) для безопасной коммуникации сервисов
- Автоматизировать управление сертификатами через Istio
- Использовать Istio для аутентификации и авторизации
- Настраивать режимы и политики mTLS

## Managing Secure Communications

Управление сертификатами в cloud native окружениях сложно из-за динамичности и распределённости: жизненный цикл сертификатов (выпуск, продление, отзыв) усложняется с ростом числа сервисов. Ручные процессы не подходят для эфемерных, автоскейлящихся сервисов — нужна автоматизация.

**mTLS** (в отличие от обычного TLS, где сертификат предъявляет только сервер) — обе стороны (клиент и сервер) предъявляют и проверяют сертификаты друг друга. Более безопасно, но сложнее в реализации/поддержке.

Istio автоматизирует управление сертификатами и mTLS-конфигурацию, даёт унифицированный способ применения security policy между сервисами mesh (через `AuthorizationPolicy` и др.). Основа mTLS и любых access control policy — уникальные идентичности (identities), присваиваемые workload'ам.

## Identity in Istio

Istio выдаёт workload'ам identity в виде **X.509 сертификатов**. Идентичности используются для mTLS и для enforcement access control policy через `AuthorizationPolicy`.

**Citadel** (компонент control plane Istio) выступает как Certificate Authority (CA), выпускает сертификаты workload'ам. По умолчанию Istio CA генерирует self-signed root-сертификат/ключевую пару для подписи всех workload-сертификатов. Для production — свои сертификаты, интеграция с cert-manager. Root CA сертификат — trust anchor для всей коммуникации внутри mesh и между кластерами (multi-cluster).

Istio реализует спецификацию **SPIFFE** (Secure Production Identity Framework for Everyone) — как и где кодировать identity workload'а внутри **SVID** (SPIFFE Verifiable Identity Document). В Istio SVID — это X.509 сертификат, identity кодируется в поле **SAN** (Subject Alternate Name).

**SPIFFE ID** — уникальная строка идентификации workload'а:
```
spiffe://<trust domain>/<path>
```
Istio использует namespace и service account workload'а как path:
```
spiffe://cluster.local/ns/default/sa/backend
```
**Trust domain** — строка, идентифицирующая корень доверия системы (по умолчанию в Istio — `cluster.local`); может представлять организацию, окружение, департамент. Настраивается при установке в mesh config.

При коммуникации сервисов через mTLS происходит обмен сертификатами; Envoy умеет верифицировать сертификат и извлекать SPIFFE ID из SAN — этот ID даёт сервису identity, используемую далее для access control.

## Delivering Certificates to Workloads

Три компонента доставки сертификатов:

- **Citadel** — выпускает сертификаты, часть control plane (istiod)
- **istio-agent** (он же pilot-agent) — работает в sidecar-контейнере, получает сертификаты от Citadel, отдаёт их Envoy через **SDS** (Secret Discovery Service)
- **Envoy proxy** — sidecar-прокси, подключается к istio-agent, получает сертификаты через SDS

Istio Agent (бинарник `pilot-agent`) запускает Envoy proxy и выступает SDS-сервером:

1. [Создаёт приватный ключ локально](https://istio.io/latest/docs/concepts/security/#identity-and-certificate-management) и передаёт в istiod запрос на подпись сертификата (CSR)
2. Делает подписанные сертификаты и ключи доступными для Envoy через SDS
3. Ротирует сертификаты до истечения срока действия

**SDS** — один из xDS API (динамическая конфигурация Envoy). Istio Agent запускает Envoy, передавая Unix Domain Socket для стриминга сертификатов. Преимущество SDS — не требует рестарта workload'а при ротации сертификата: новый сертификат подхватывается Envoy сразу.

```mermaid
sequenceDiagram
    participant Citadel as Citadel (istiod)
    participant Agent as istio-agent (pilot-agent)
    participant Envoy as Envoy proxy
    Agent->>Citadel: CSR (Certificate Signing Request)
    Citadel-->>Agent: подписанный сертификат
    Agent->>Envoy: сертификат и локальный ключ через SDS (Unix Domain Socket)
    Note over Envoy: при ротации — новый сертификат подхватывается без рестарта
```

## Authentication and Authorization

**Authentication** — проверка идентичности принципала (пользователь или сервис). Пример: логин по паролю на сайте → аутентифицированный принципал. Для сервиса — наличие identity (X.509-сертификат в Istio) делает его аутентифицированным принципалом. Authentication не говорит, ЧТО принципал может делать.

**Authorization** — определение, разрешено ли принципалу выполнить действие над ресурсом (проверка прав уже аутентифицированного принципала).

Ресурсы Istio для authN/authZ:
| Ресурс | Назначение |
|---|---|
| `PeerAuthentication` | Service-to-service аутентификация внутри mesh |
| `RequestAuthentication` | Аутентификация пользователей, валидация JWT прокси Envoy |
| `AuthorizationPolicy` | Правила авторизации — разрешить/запретить запрос |

`PeerAuthentication` и `RequestAuthentication` извлекают информацию о принципале (сервис или конечный пользователь) и делают её доступной для `AuthorizationPolicy` — можно комбинировать user- и service-принципалы в одной политике.

## Mutual TLS (mTLS)

**mTLS включён по умолчанию** для всех сервисов Istio mesh. Envoy-прокси получают сертификаты, выполняют mTLS handshake, верифицируют сертификаты, извлекают SPIFFE ID.

Для онбординга сервисов без sidecar/сертификата — **permissive mTLS mode** (тоже дефолтная настройка): сервисы в mesh принимают и plaintext, и mTLS трафик.

**`PeerAuthentication`** конфигурирует mTLS для **входящего** трафика (перехватываемого sidecar-прокси). Для **исходящего** трафика — `DestinationRule` (из главы про traffic management) — форвардить как есть или инициировать TLS/mTLS.

### Режимы mTLS (`PeerAuthentication`)

- **PERMISSIVE** — принимает и plaintext, и mTLS
- **STRICT** — только mTLS
- **DISABLE** — mTLS отключён
- **UNSET** — наследуется от родительской области (mesh/namespace/workload)

Настройка на уровнях: mesh, namespace, workload, port. Самая специфичная конфигурация имеет приоритет (workload > namespace).

```yaml
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: prod
spec:
  selector:
    matchLabels:
      app: backend
  mtls:
    mode: STRICT
  portLevelMtls:
    9000:
      mode: DISABLE
```
Настройка применяется к workload'ам с лейблом `app: backend` в namespace `prod`, mTLS = STRICT, но для порта 9000 (порт контейнера/workload, НЕ Kubernetes Service) — mTLS отключён (`portLevelMtls`).

## User Authentication in Istio

Аутентификация конечных пользователей через **JWT**. `RequestAuthentication` определяет список JWT для валидации и правила проверки. По умолчанию Istio ищет токен в заголовке `Authorization`, валидирует issuer, audience, JWKs URI (для проверки подписи).

```yaml
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: jwt
spec:
  selector:
    matchLabels:
      app: backend
  jwtRules:
    - issuer: "testing@secure.istio.io"
      jwksUri: "https://raw.githubusercontent.com/istio/istio/release-1.20/security/tools/jwt/samples/jwks.json"
      forwardOriginalToken: true
      outputClaimToHeaders:
        - header: x-foo
          claim: foo
        - header: x-sub
          claim: sub
```
`forwardOriginalToken: true` — по умолчанию токен вырезается из запроса, нужно явно указать форвардинг оригинального токена. `outputClaimToHeaders` — claims из JWT выводятся в заголовки.

### Кастомный заголовок/query-параметр для токена
```yaml
jwtRules:
  - issuer: "testing@secure.istio.io"
    jwksUri: "..."
    forwardOriginalToken: true
    fromParams:
      - "jwt_token"
    fromHeaders:
      - name: x-jwt
        prefix: "Bearer "
```

## Authorization Policies

Действия `AuthorizationPolicy`: **CUSTOM**, **DENY**, **ALLOW** (действие по умолчанию), **AUDIT** (только логирует, не блокирует).

Порядок вычисления при нескольких политиках:

1. Если есть CUSTOM-политики — вычислить их, разрешить/запретить
2. Если есть подходящие DENY-политики — запретить
3. Если нет ALLOW-политик — разрешить
4. Если есть подходящие ALLOW-политики — разрешить
5. Иначе — запретить

`CUSTOM` используется с внешним authorization provider (например, Open Policy Agent/OPA), настраивается в mesh config.

Политики могут быть на разных уровнях (workload, namespace, mesh) — более специфичный DENY на namespace-уровне заблокирует запрос вне зависимости от ALLOW на workload-уровне (DENY даже не будет "перебит" — эта DENY-политика проверяется раньше).

### Структура правила

- **`from`** — источники запроса. Если не указано — разрешён любой источник. `principals` — SPIFFE ID(ы) из сертификата; `requestPrincipals` — идентичность конечного пользователя (`<issuer>/<subject>`); также `namespaces`, `ipBlocks`, `remoteIpBlocks` и их негативные варианты (`notNamespaces`, `notPrincipals`, `notRequestPrincipals`, `notIpBlocks`)
- **`to`** — операции запроса: `hosts`, `ports`, `methods`, `paths` (и их негативные варианты)
- **`when`** — доп. условия: заголовки, remote/source IP, auth-принципалы и audience, claims и т.д. (`values`/`notValues`)

Внутри `from` и `to` элементы списка — альтернативы (ИЛИ). Должны совпасть источник, операция и все условия `when` (И). См. [описание Rule](https://istio.io/latest/docs/reference/config/security/authorization-policy/#Rule).

### Пример ALLOW-политики
```yaml
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: prod-policy
  namespace: prod
spec:
  action: ALLOW
  rules:
    - from:
        - source:
            principals: ["cluster.local/ns/prod/sa/frontend"]
        - source:
            namespaces: ["test"]
      to:
        - operation:
            methods: ["GET"]
            paths: ["/api*"]
        - operation:
            methods: ["POST"]
            paths: ["/data"]
      when:
        - key: request.auth.claims[iss]
          values: ["https://prodissuer.mycompany.com"]
```
Без явного workload selector политика применяется ко всем workload'ам namespace `prod`. Для применения ко всему mesh — деплой в `istio-system`.

Разрешает запросы от workload'а с service account `cluster.local/ns/prod/sa/frontend` ИЛИ от любого workload'а в namespace `test`, только методы GET на `/api*` или POST на `/data`, при условии что issuer JWT — `https://prodissuer.mycompany.com`. Всё остальное для `prod` — запрещено.

### Два подхода к дизайну политик

- **"Allow-nothing" policy** — запретить всё в namespace по умолчанию (базовая ALLOW-политика без правил = deny all), затем явно разрешать нужное
- **"Allow-all" + DENY policies** — начать с разрешения всего, затем писать явные DENY-правила для запрещённого

## Lab Exercise
**Lab 8. Using PeerAuthentication and AuthorizationPolicy** — PDF-задание на портале.

## Chapter Summary
После главы нужно уметь:

- Описывать управление сертификатами и то, как Istio решает эти проблемы
- Реализовывать mTLS для безопасной коммуникации сервисов
- Использовать `PeerAuthentication`, `RequestAuthentication`, `AuthorizationPolicy` для контроля authN/authZ
- Понимать, как Istio использует SPIFFE

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
