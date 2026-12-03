# 11. Troubleshooting

## Обзор главы
Istio CLI (`istioctl`) и Kubernetes CLI (`kubectl`) как первые инструменты диагностики Istio service mesh — типичный сценарий: применили Gateway/VirtualService, а конфигурация не работает как ожидалось или выдаёт ошибки.

К концу главы нужно уметь:

- Валидировать и верифицировать установки Istio
- Диагностировать проблемы установки
- Инспектировать конфигурацию и статус Envoy proxy

## Installation Issues

Перед установкой:
```
istioctl x precheck        # проверка соответствия кластера требованиям Istio (экспериментальная команда)
istioctl validate -f istio-operator.yaml   # валидация корректности Istio-ресурса (включая IstioOperator)
```
`validate` проверяет installation values, mesh config, tag, revision, hub, корректность имён ingress/egress gateway. Пример ошибки:
```
Error: 1 error occurred:
* IstioOperator//: failed to unmarshall mesh config: unknown field "wrongValue" in istio.mesh.v1alpha1.MeshConfig
```

Если установка зависает/таймаутит — проверить сообщение об ошибке + состояние Deployment/Pod в `istio-system` через `kubectl` (частые причины: нехватка CPU/памяти, проблемы Kubernetes-сети).

### Configuration Issues
Ошибки конфигурации (опечатки, некорректные отступы) — обычно самые простые. Istio неплохо отклоняет невалидные конфигурации.

Если ресурс применился, но ожидаемой функциональности нет — `istioctl analyze`:
```
istioctl analyze
```
Может запускаться против кластера или (best practice) против файлов конфигурации до применения. Обнаруживает: deprecated фичи, невалидные аннотации, конфликтующие mTLS policy, недостижимые правила VirtualService и т.д.

Пример — Gateway ссылается на несуществующий ingress gateway под:
```
Error [IST0101] (Gateway default/my-gateway) Referenced selector not found: "app=my-gateway-controller"
```

`istioctl validate` — работает только с YAML-файлами, валидирует Service, Deployment, IstioOperator (например, соответствие Kubernetes Service конвенциям именования портов Istio, наличие canonical version/name лейблов на Deployment).

## Control Plane Logs

Если ошибок при применении ресурса нет, но конфигурация не работает — сначала смотреть логи control plane (**istiod**): показывают, была ли конфигурация действительно запушена в data plane, и есть ли warning/error/info о push.

Пример: синтаксически валидный ServiceEntry с `resolution: STATIC`, но без эндпоинтов:
```json
Push Status: {
  "pilot_eds_no_instances": {
    "outbound|443||api.github.com": {}
  }
}
```

**ControlZ** — встроенный framework интроспекции istiod: состояние control plane, управление logging scopes.
```
istioctl dashboard controlz deployment/istiod.istio-system
```
Команда открывает port-forward к istiod и дашборд в браузере — memory usage, env-переменные, command line arguments, версия, процесс, изменение logging scopes (например, для получения больше логов по конкретному scope).

## Envoy Proxy Status and Configuration

Пять инструментов для глубокой диагностики конфигурации Envoy, сгенерированной Istio:

### `istioctl proxy-status`
Проверяет, синхронизирована ли и запушена ли Envoy-конфигурация (clusters, listeners, routes, endpoints) на data plane прокси:
```
istioctl ps
```
```
NAME                                  CLUSTER     CDS          LDS          EDS          RDS          ECDS     ISTIOD                 VERSION
curl-...default                       Kubernetes  SYNCED (0s)  SYNCED (0s)  SYNCED (0s)  SYNCED (0s)  IGNORED  istiod-...              1.26.3
istio-ingressgateway-...istio-system  Kubernetes  SYNCED (3s)  SYNCED (3s)  SYNCED (3s)  IGNORED      IGNORED  istiod-...              1.26.3
```
`RDS: IGNORED` для ingress gateway пода означает отсутствие Gateway-конфигурации для этого gateway. После применения Gateway resource статус сменится на `SYNCED`. Задержка push → статус `STALE`.

### `istioctl proxy-config`
Получение Envoy-конфигурации конкретного пода — listeners, clusters, routes или полная конфигурация, в табличном или YAML/JSON формате:
```
istioctl pc cluster deploy/httpbin.default
istioctl pc cluster deploy/httpbin.default --port 8000
istioctl pc cluster deploy/httpbin.default --port 8000 -o json
```
Вывод показывает имя DestinationRule (если применимо) или VirtualService (при выводе routes).

### `proxy-config log`
Проверка/установка уровня логирования компонентов Envoy в конкретном поде:
```
istioctl pc log deploy/httpbin.default
```
Изменение уровня логирования конкретного логгера — флаг `--level` в формате `logger:level`:
```
istioctl pc log deploy/httpbin.default --level http:debug
```
Несколько логгеров — через запятую.

### Capturing Network Traffic Using Debug Containers
Для диагностики трафика между workload'ом и sidecar — **ephemeral containers** Kubernetes:
```
kubectl debug -it $(kubectl get pod -l app=httpbin -ojsonpath='{.items[0].metadata.name}') --image=nicolaka/netshoot --target istio-proxy
```
Запускает эфемерный контейнер с образом `nicolaka/netshoot` (набор debug-утилит), таргетируя контейнер `istio-proxy`.

Захват трафика между istio-proxy и приложением — интерфейс `eth0`:
```
tcpdump -i eth0
```
Захват трафика между прокси и самим workload'ом — loopback интерфейс `lo`:
```
tcpdump -i lo
```

### The Envoy Proxy Dashboard
Дашборд конкретного Envoy-прокси:
```
istioctl dashboard proxy deploy/httpbin.default
```
Открывает в браузере: полная Envoy-конфигурация (как через `proxy-config`), список статистики, runtime-информация, изменение уровней логирования.

## Chapter Summary
После главы нужно уметь:

- Валидировать и верифицировать установки Istio
- Диагностировать проблемы установки и инспектировать конфигурацию Envoy
- Использовать дашборд ControlZ для получения информации о состоянии control plane Istio

## Knowledge Check
Необязательный квиз для самопроверки — пройти интерактивно на портале.
