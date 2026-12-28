# 10. Advanced Topics

## Обзор главы
Продвинутые темы: строительные блоки Envoy, апгрейд mesh, workload'ы на VM, multi-cluster/multi-mesh деплойменты, WasmPlugins.

К концу главы нужно уметь:

- Описывать базовые строительные блоки Envoy
- Апгрейдить Istio через canary upgrades
- Интегрировать workload'ы на VM в Istio
- Объяснять multi-cluster деплойменты
- Объяснять WasmPlugins

## Envoy Basics

Четыре базовых строительных блока Envoy:

1. **Listeners**
2. **Routes**
3. **Clusters**
4. **Endpoints**

Запрос приходит на listener → проходит через routing rules (routes) → отправляется в cluster (логическая группа эндпоинтов) → попадает на endpoint (реальный IP назначения).

### Listeners
Именованные сетевые локации (IP+порт или Unix Domain Socket путь), на которых Envoy слушает соединения. Каждый listener может иметь один или несколько **filter chains** (коллекция фильтров — TLS-фильтр, аутентификация, rate limit и т.д.). Различают listener filters, network filters, HTTP filters.

Несколько filter chain выбираются по входящим пакетам (аналог if-else) — например, реализация permissive mode: на основе метаданных listener filter пакеты направляются в TLS-специфичную или plaintext-специфичную filter chain.

Для HTTP-трафика ключевой фильтр — **HTTP Connection Manager (HCM)**, network filter, транслирующий сырые байты в HTTP-сообщения. Здесь Envoy делает роутинг, собирает статистику, пишет access log. Внутри HCM конфигурируются HTTP filters; последний фильтр в списке обязан быть **router filter** — маршрутизирует трафик в upstream cluster согласно секции routes.

### Routes
Функционально аналогичны routing-конфигурации VirtualService: матчинг по hostname (в Envoy — "domains"), HTTP-атрибутам (paths, headers), weighted routing, redirect и т.д. Любая routing-конфигурация Istio реализуется в секции routes конфигурации Envoy.

Каждое определение route имеет целевой cluster. Имя cluster в Envoy строится по паттерну: направление трафика + порт + опциональный subset + hostname:
```
outbound|9090|v1|mysvc.default.svc.cluster.local
```

### Clusters and Endpoints
**Cluster** — логическая группа хостов, принимающих трафик (аналог Kubernetes Service). В cluster настраиваются load-balancing алгоритмы, health checks, circuit breakers, outlier detection — всё, что обычно конфигурируется в DestinationRule, транслируется в конфигурацию Envoy cluster.

**Endpoint** — отдельный upstream-хост внутри cluster (аналог отдельного Pod), с адресом (логический/физический + порт).

## Upgrading the Mesh

Рекомендуемый способ апгрейда Istio — **canary upgrade**, а не in-place upgrade. Сначала разворачивается canary-деплоймент нового control plane, апгрейдится небольшое число workload'ов, мониторится на предмет проблем. Если всё ок — апгрейдятся остальные workload'ы, старый control plane удаляется.

В центре canary upgrade — фича **revisions**. При установке важно задать revision label:
```
istioctl install --set revision=istio-1-25-0
istioctl tag list   # список ревизий control plane
```

Перед установкой новой версии:
```
istioctl x precheck   # проверка потенциальных проблем перед апгрейдом
istioctl install --set revision=istio-1-26-3   # установка новой ревизии
```
Ingress/egress gateway по умолчанию апгрейдятся in-place. Для контролируемого деплоя гейтвеев side-by-side — копия деплоймента gateway с лейблом `istio.io/rev=istio-1-26-3`; оба пода будут выбраны одним Kubernetes Service и балансировать трафик между собой.

После установки новой ревизии в `istio-system` будут работать два control plane одновременно (`istiod-istio-1-25-0-...` и `istiod-istio-1-26-3-...`).

Для перевода новых деплойментов на новую версию — лейбл `istio.io/rev` на namespace (re-labeling). **Важно**: если используется `istio.io/rev`, нужно убрать лейбл `istio-injection` — иначе он имеет приоритет.

### Upgrading with Revision Tags
**Revision tags** — идентификаторы, указывающие на ревизии, позволяют не перелейблить namespace'ы вручную:
```
istioctl tag set prod-stable --revision istio-1-25-0
istioctl tag set prod-canary --revision istio-1-26-3
istioctl tag list
```
Namespace лейблится `istio.io/rev=prod-stable`. После проверки canary — один командой переключить тег на новую ревизию:
```
istioctl tag set prod-stable --revision istio-1-26-3 --overwrite
```
Миграция существующих деплойментов — `kubectl rollout restart deployment`, проверка версии — `istioctl proxy-status`. Удаление старого control plane:
```
istioctl uninstall --revision istio-1-25-0
```

### Minimizing Risks During Upgrade — Compatibility Versions
Позволяет новой версии Istio вести себя как более старая (временная мера снижения риска, поведенческие изменения новой версии отключаются) — поле `compatibilityVersion` при установке. Пример: установить Istio 1.26, но настроить поведение как у 1.25.

`istioctl x precheck --from-version <версия>` — определяет, есть ли поведенческие изменения для используемых фич начиная с указанной версии.

## Workloads on Virtual Machines

Istio поддерживает подключение VM-workload'ов к mesh в Kubernetes-кластере. Рекомендуемый подход — модернизировать legacy workload'ы под Kubernetes, но иногда невозможно (compliance, сложность переархитектуры, уникальные зависимости VM).

In-mesh workload имеет sidecar, аутентифицирующийся и подключающийся к control plane; identity — на основе service account. Для VM workload требуется:

1. Запустить sidecar вне Kubernetes, рядом с workload'ом
2. Дать sidecar'у аутентифицироваться и подключиться к control plane
3. Дать VM (workload'у) identity (service account)

Два deployment-модели связи с control plane: **single-network** и **multi-network**. Обе используют **East-West gateway** как мост между кластером и VM (весь control plane трафик, конфигурация, certificate signing). При одной сети — прямая IP-to-IP связность. При разных сетях — East-West gateway также используется для коммуникации между workload'ами кластера и VM.

### WorkloadGroup и WorkloadEntry

- **`WorkloadGroup`** — аналог Kubernetes Deployment: логическая группа VM workload'ов (порт, лейбл, service account). Состоит из `template` (шаблон для WorkloadEntry) и `probe` (health check)
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: WorkloadGroup
metadata:
  name: backend-vm
  namespace: backend-vm
spec:
  metadata:
    labels:
      app: backend
  template:
    serviceAccount: default
  probe:
    timeoutSeconds: 5
    httpGet:
      path: /healthz
      port: 9000
```

- **`WorkloadEntry`** — аналог Kubernetes Pod: инстанс workload'а на VM. Обычно создаётся после того, как VM-workload запущен и настроен на общение с control plane. Автоматическое создание WorkloadEntry (эксперим. фича на август 2025) — при регистрации VM в WorkloadGroup control plane автоматически провижинит WorkloadEntry.

```yaml
apiVersion: networking.istio.io/v1beta1
kind: WorkloadEntry
metadata:
  name: backend-svc
  namespace: backend-vm
spec:
  serviceAccount: default
  address: 2.2.2.2
  labels:
    app: backend
```
Через селекторы лейблов WorkloadEntry выбирается Kubernetes Service или Istio ServiceEntry — даёт hostname (например `my-vm.default.svc.cluster.local`) для общения с VM. При автоматической регистрации поле `address` заполняется IP VM автоматически.

### Скрипты для онбординга VM
Папка `samples/multicluster` в дистрибутиве Istio:

- `gen-eastwest-gateway.sh` — конфигурация East-West gateway
- `expose-istiod.yaml` — Gateway + VirtualService, экспонирует istiod через East-West gateway
- `expose-services.yaml` — экспонирует сервисы кластера через East-West gateway (при разных сетях VM и кластера)

Команда `istioctl x workload entry configure` генерирует файлы для VM:

- `cluster.env` — namespace, network CIDR, service account
- `istio-token` — Kubernetes token для обмена на сертификат от CA
- `mesh.yaml` — конфигурация прокси и health checking
- `root-cert.pem` — root-сертификат для аутентификации
- `hosts` — запись для `/etc/hosts` на VM (доступ к control plane по hostname)

## Multi-Cluster and Multi-Mesh Deployments

Три ключевых решения по deployment-модели:

1. **Single network или multiple networks** — та же дилемма, что и с VM workload'ами
2. **Shared (single) control plane или multiple control planes** — при shared: один primary-кластер с control plane, разделяемым другими (remote) кластерами
3. **Single mesh или multiple meshes** — single multi-cluster mesh — один mesh, охватывающий несколько кластеров; multi-mesh (**mesh federation**) — соединение отдельно управляемых meshes для совместной работы

Правильного ответа нет — зависит от требований изоляции, производительности, high availability.

### Considerations Around Multi-Clusters

- **Как обнаруживаются workload'ы между кластерами?** Control plane должен обнаруживать workload'ы во всех кластерах — API-серверы каждого кластера должны быть доступны control plane (через service account token + сертификаты remote-кластера). `istioctl create-remote-secret` устанавливает remote secrets из одного кластера в другой.
- **Как workload'ы общаются между собой?** Как и с VM: прямая IP-to-IP связность (single network) или через East-West gateway (multi-network).
- **Как установить доверие между кластерами?** Identity workload'ов должны создаваться из общего корня доверия (common root of trust) — для mTLS. При установке Istio на кластеры используются intermediate CA, выпущенные общим root CA, либо внешний CA (cert-manager + istio-csr).

### Primary and Remote Clusters
**Primary cluster** — где развёрнут control plane Istio (может быть один или несколько). **Remote clusters** — без собственного control plane, подключаются к control plane одного из primary. Primary-кластеры наблюдают и подключаются к API-серверам всех remote-кластеров, обеспечивая service discovery.

```mermaid
flowchart LR
    subgraph Network["Network"]
        subgraph A["PRIMARY Cluster A"]
            CP["Control plane (istiod)"]
            PodsA["Pods"]
        end
        subgraph B["REMOTE Cluster B"]
            PodsB["Pods"]
        end
        PodsA <-->|pod-to-pod| PodsB
        CP -->|"discovery via API server"| B
    end
```
При одной сети — прямая pod-to-pod связность; при разных сетях — коммуникация через East-West gateway.

Модели деплоя (по числу primary-кластеров):

- **Primary-remote (shared control plane)** — простейшая модель, наименее ресурсоёмкая, но НЕ highly available: отказ primary затрагивает весь mesh
- **Primary-primary** — каждый кластер со своим control plane, HA (отказ одного primary не затрагивает остальные), но требует больше ресурсов
- **External control plane** — control plane вне кластеров (managed), все кластеры — remote. Пример: managed Istio-сервисы облачных провайдеров

### Cluster Network Metadata
При multi-network настраиваются network-метаданные — топология и locality кластеров/workload'ов, использование East-West gateway.

| Поле | Описание | Пример |
|---|---|---|
| `meshID` | ID mesh (single vs multi-mesh/federated) | `meshID: mesh1` |
| `multiCluster.clusterName` | Имя кластера в топологии | `clusterName: clusterA` |
| `network` | Имя сети (если кластеры в разных сетях) | `network: networkA` |

Сетевая принадлежность кластера — лейбл `topology.istio.io/network` на config namespace (`istio-system`).

## Configuring Primary and Remote Clusters

Используются те же скрипты, что и для VM workload'ов (`samples/multicluster`).

### Deploying a Primary Cluster

1. Сохраните конфигурацию IstioOperator с `meshID`, `clusterName` и `network` в `primary.yaml`.
```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  values:
    global:
      meshID: mesh1
      multiCluster:
        clusterName: cluster1
      network: network1
```

2. При разных сетях: `kubectl label namespace istio-system topology.istio.io/network=network1`
3. Установка с `EXTERNAL_ISTIOD=true` (control plane этого primary может обслуживать remote-кластеры):
```
istioctl install --set values.pilot.env.EXTERNAL_ISTIOD=true -f primary.yaml
```

4. East-West gateway: `gen-eastwest-gateway.sh --mesh mesh1 --cluster cluster1 --network network1`
5. Экспонировать control plane через `expose-istiod.yaml` (+ `expose-services.yaml` при раздельных сетях)

### Configuring Remote Clusters

1. IstioOperator с профилем `remote`, указать `remotePilotAddress` (IP East-West gateway primary-кластера)
2. При разных сетях: `kubectl label namespace istio-system topology.istio.io/network=network2`
3. Задать имя control plane кластера: `kubectl annotate namespace istio-system topology.istio.io/controlPlaneClusters=cluster1`
4. `istioctl create-remote-secret --name=cluster2`, применить полученный Secret к primary (`cluster1`) — доступ primary к API серверу remote
5. East-West gateway: `gen-eastwest-gateway.sh --mesh mesh1 --cluster cluster2 --network network2`
6. Экспонировать control plane (`expose-istiod.yaml` [+ `expose-services.yaml`])

При нескольких primary-кластерах — remote secrets устанавливаются в оба кластера.

## WasmPlugins

**WasmPlugins** — расширение функциональности Envoy через WebAssembly. Плагины пишутся на любом языке, компилируются в портируемый бинарный формат, исполняются в VM (memory-safe sandbox, изолирующий плагин от хост-окружения).

Envoy имеет Wasm extension filter, динамически загружающий Wasm-расширение как часть network (L4) или HTTP (L7) filter chain.

Вопросы, которые решает ресурс `WasmPlugin`:

- Как получить бинарное представление плагина (.wasm файл)? — компиляция через SDK на основе WebAssembly for proxies spec
- Как сделать файл доступным для прокси? — публикация в OCI-совместимый registry (как Docker-образ)
- Какие workload'ы/прокси должны загрузить плагин?
- В каком порядке плагин идёт в execution chain?
- Как передать конфигурацию плагину?
- L4 (network) или L7 (HTTP) расширение?

Построение и публикация самих WasmPlugins — вне scope ресурса, делается отдельно.

### Пример WasmPlugin
```yaml
apiVersion: extensions.istio.io/v1alpha1
kind: WasmPlugin
metadata:
  name: my-plugin
spec:
  selector:
    matchLabels:
      app: backend
  url: oci://private-registry:5000/backend/wasmplugin:latest
  imagePullPolicy: IfNotPresent
  imagePullSecret: private-registry-pull-secret
  pluginConfig:
    some_value: configvalue1
    hello: world
  vmConfig:
    env:
      - name: POD_NAME
        valueFrom: HOST
  phase: AUTHN
```

- `selector` — применяется к workload'ам с лейблом; `match` — можно уточнить `CLIENT`/`SERVER`/`CLIENT_AND_SERVER` и порты (inbound/outbound/оба)
- `imagePullSecret` — нужен для приватного registry (не нужен для публичного)
- `pluginConfig` — конфигурация, доступная при старте плагина (key/value struct)
- `vmConfig.env` — переменные окружения, инжектируемые в VM при инициализации (на старте прокси)

### Порядок в filter chain
По умолчанию плагины — в конце цепочки, перед router filter. Управляется полями:

- `phase`: `AUTHN` (до Istio authentication filters), `AUTHZ` (после authentication, до authorization), `STATS` (после authorization, до Istio stats)
- `priority` — порядок среди плагинов одной фазы

`type` — тип расширения: по умолчанию `HTTP`, можно `NETWORK` (L4). L4-расширения тоже могут применяться к HTTP-трафику.

## Chapter Summary
После главы нужно уметь:

- Описывать базовые строительные блоки Envoy
- Объяснять процесс апгрейда Istio через canary upgrades и revision tags
- Интегрировать VM-workload'ы через East-West gateway и ресурсы WorkloadGroup/WorkloadEntry
- Объяснять multi-cluster деплойменты в Istio
- Описывать концепцию WasmPlugins и их использование для расширения Envoy

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
