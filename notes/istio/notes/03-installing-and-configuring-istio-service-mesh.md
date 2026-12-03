# 03. Installing and Configuring Istio Service Mesh

## Обзор главы
Разбираются способы установки Istio, профили конфигурации и IstioOperator API для кастомизации mesh, компонентов и Kubernetes-настроек.

К концу главы нужно уметь:

- Ориентироваться в опциях и профилях установки Istio service mesh
- Устанавливать Istio через Istio CLI, Kubernetes CLI и Helm
- Настраивать mesh, компоненты и Kubernetes через IstioOperator API

## Installation Options and Profiles

### Installation Options
Три способа установки Istio:

1. **Istio CLI** — команда `istioctl install`
2. **Kubernetes CLI** — деплой манифеста, сгенерированного `istioctl manifest generate`
3. **Helm** — через Helm-чарты Istio

В центре всех трёх — **IstioOperator API**, описывающий конфигурацию установки. Helm-чарты для CRD и control plane упакованы вместе с Istio CLI, поэтому опции одинаковы независимо от метода.

> ВАЖНО: не путать IstioOperator API с in-cluster Operator — отдельным Kubernetes-деплойментом с контроллером, слушающим IstioOperator CRD. Идея Operator'а была снять с пользователей mesh заботу об управлении разными версиями Istio CLI. **In-cluster Operator deprecated в 1.23 и удалён в 1.24.**

### Istio Configuration Profiles
Istio включает встроенные конфигурационные профили (директория `manifests/profiles`):

| Профиль | Описание |
|---|---|
| `ambient` | Для ambient mode. Включает istiod и ztunnel |
| `default` | istiod + istio-ingressgateway с дефолтными настройками. Рекомендован для production и primary-кластеров (multi-mesh) |
| `demo` | istiod + istio-ingressgateway + istio-egressgateway. Включает повышенный tracing и access logging |
| `empty` | Как default, но без компонентов — база для кастомных конфигураций |
| `minimal` | Как default, без istio-ingressgateway |
| `openshift` | Для OpenShift, включает Istio CNI |
| `preview` | Как default + экспериментальные preview-фичи |
| `remote` | (бывший "external") для удалённого кластера, управляемого внешним control plane |

Обычно берётся один встроенный профиль и кастомизируется под нужды.

### Option 1: Installing with Istio CLI
Самый простой метод с наиболее полной валидацией и диагностикой, широкими возможностями кастомизации.

```
istioctl install
istioctl install -f my-operator-resource.yaml   # -f/--filename поддерживает overlay нескольких файлов слева направо
istioctl install --set profile=demo             # переопределение конкретного значения
```
Минус — нужно управлять несколькими версиями Istio CLI при апгрейдах; часть настроек зависит от окружения Kubernetes.

### Option 2: Installing with Kubernetes CLI
```
istioctl manifest generate --set profile=minimal > minimal-profile.yaml
kubectl apply -f minimal-profile.yaml --prune --all
```
Тоже использует IstioOperator API. Минус — нет полной валидации конфигурации, отчёты об ошибках хуже, чем у `istioctl install`.

### Option 3: Installing with Helm
Istio публикует несколько Helm-чартов:

- **Base chart** (`istio/base`) — cluster-wide CRD, ставится первым
- **CNI chart** (`istio/cni`) — опционально, для istio-cni, ставится до istiod chart
- **Istiod chart** (`istio/istiod`) — control plane
- **Gateway chart** (`istio/gateway`) — можно ставить многократно для создания ingress/egress
- **Ztunnel chart** (`istio/ztunnel`) — компонент Ztunnel для ambient mode

Порядок установки: base → CNI (если используется) → istiod → (опционально) gateway. Istiod chart не включает установку gateway.

> Примечание: Istio сегодня реализует Kubernetes Gateway API с on-demand provisioning гейтвеев, что делает статичную установку гейтвеев менее актуальной.

Кастомизация значений:
```
helm show values istio/istiod
helm install istiod istio/istiod -n istio-system --values values.yaml
```

## Istio Operator API

Istio Operator API — базовый API и спецификация, управляющая всеми аспектами установки и конфигурации компонентов Istio. Делится на три секции:

1. **Global mesh configuration** (`meshConfig`)
2. **Components configuration** (`components`)
3. **Pass-through configuration to Helm templates** (`values`)

Значения, которые можно задать в `components` или `meshConfig`, следует задавать именно там, а не в `values`.

Дополнительные top-level поля: `profile`, `hub`, `tag`, `namespace`, `revision` и др.

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
metadata:
  name: myoperator
spec:
  profile: demo
  tag: 1.21.1
  hub: docker.io/istio
  components: ...
  meshConfig: ...
  values: ...
```

### Section 1: Global Mesh Configuration (`meshConfig`)
Управляет конфигурацией всего mesh — дефолтная конфигурация Envoy-прокси и другие настройки прокси:

- Connection timeouts, TCP keepalive
- Порты, на которых Envoy слушает inbound/outbound трафик
- Набор HTTP-заголовков для добавления/изменения
- Docker-образ прокси
- Runtime-конфигурация Envoy
- Дополнительные env-переменные прокси
- Настройки tracing

Кастомизация отдельных инстансов прокси — через аннотацию пода `proxy.istio.io/config`. Также настраиваются access log, outbound traffic policy, mTLS/TLS, extension providers, discovery selectors.

```yaml
spec:
  profile: default
  meshConfig:
    accessLogFile: /dev/stdout
    outboundTrafficPolicy:
      mode: REGISTRY_ONLY
    trustDomain: solo.io
    defaultConfig:
      meshId: solo-mesh
      drainDuration: 20s
```

### Section 2: Components Configuration (`components`)
Определяет состояние компонентов Istio. Типы:

- **BaseComponentSpec** (`base`) — рендерит CRD в результирующий YAML. Включён по умолчанию, кроме remote-профиля
- **ComponentSpec** — конфигурация `pilot`, `cni`, `ztunnel`, `istiodRemote`. Общие поля: namespace, hub/tag образа, настройки Kubernetes-ресурсов
- **GatewaySpec** — поля `ingressGateways`/`egressGateways` (массивы). Доп. поля к ComponentSpec: `name` гейтвея, `labels` для Kubernetes Service гейтвея

> Kubernetes Gateway API (следующая глава) становится предпочтительным способом провижининга гейтвеев.

Пример — несколько ingress-гейтвеев:
```yaml
spec:
  profile: demo
  components:
    egressGateways:
      - name: istio-egressgateway
        enabled: false
    ingressGateways:
      - name: istio-ingressgateway
        enabled: false
      - name: app-gateway
        enabled: true
        namespace: my-app
        label:
          appgateway: my-app
      - name: internal-gateway
        enabled: true
        namespace: internal
        label:
          gatewayType: internal
```
При использовании `empty` профиля (без компонентов по умолчанию) не нужно явно отключать гейтвеи, но нужно явно включить `pilot` и `base` — они отключены по умолчанию в `empty`.

Кастомизация Kubernetes-настроек компонента — через поле `k8s` (replica count, аннотации Pod/Service, image pull policy, tolerations, env-переменные и т.д.), использует определения Kubernetes API:
```yaml
ingressGateways:
  - name: app-gateway
    enabled: true
    namespace: my-app
    k8s:
      replicaCount: 2
      env:
        - name: MY_VARIABLE
          value: "somevalue"
  - name: internal-gateway
    k8s:
      service:
        ports:
          - name: http-internal
            port: 5000
            targetPort: 5000
```
Порты 15021, 80, 443, 15443 присутствуют по умолчанию при любой ingress-инсталляции (health checks, webhooks).

### Section 3: Pass-through Configuration (`values`)
Поле `values` позволяет пробрасывать значения напрямую в Helm API, аналогично values-файлу Helm-чартов — можно настраивать компоненты или глобальные mesh-настройки. Рекомендуется использовать IstioOperator API вместо этого поля.

## Lab Exercise
**LAB 3. Installing and Customizing Istio Installation** — практическое задание в виде PDF на портале (подготовка kind-кластера, сертификаты, установка control plane и ingress gateway). Выполняется самостоятельно на платформе.

## Chapter Summary
После главы нужно уметь:

- Описывать опции установки Istio (Istio CLI, Kubernetes CLI, Helm)
- Устанавливать, конфигурировать и кастомизировать Istio и Kubernetes-настройки через Istio Operator API
- Подготовить kind-кластер, создать сертификаты, установить control plane и ingress gateway по отдельности

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
