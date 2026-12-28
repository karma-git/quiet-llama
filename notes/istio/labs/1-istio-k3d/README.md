# Lab 1 — Istio на k3d

Практическое воспроизведение гайда
[istio.io/latest/docs/setup/platform-setup/k3d](https://istio.io/latest/docs/setup/platform-setup/k3d/),
переложенное на `helmfile` вместо серии ручных `helm install`/`kubectl create`.

Голые k8s-объекты без собственного чарта (`Namespace`, `ServiceAccount`,
`ClusterRoleBinding`, а также `Gateway`/`HTTPRoute` из Kubernetes Gateway API)
разворачиваются через `extraDeploy` чарта
[Helm Extra](../../../../charts/extra/README.md)
(`oci://registry-1.docker.io/karmawow/extra`) — см.
[values/bare-objects.yaml](values/bare-objects.yaml) и
[values/gateway.yaml](values/gateway.yaml).

Вместо чарта `kubernetes-dashboard/kubernetes-dashboard` (его репозиторий
`https://kubernetes.github.io/dashboard/` на момент написания не отдаёт
`index.yaml` — 404) используется UI [Headlamp](https://github.com/kubernetes-sigs/headlamp)
(`headlamp/headlamp`).

UI экспонируется наружу не через `kubectl proxy`/`port-forward`, а через сам
Istio ingress — Gateway API-ресурс `Gateway` с `gatewayClassName: istio`
заставляет istiod самостоятельно поднять Deployment+Service шлюза (отдельный
`helm install istio/gateway`, как в оригинальном гайде, для этого больше не
нужен). Раньше при попытке достучаться до Headlamp через `kubectl proxy`
получался 404 на ассетах/API — это была проблема base path у прокси
API-сервера под сервис-путём; при выдаче с корня через Gateway её нет.

Логин с вставкой токена тоже убран: `config.unsafeUseServiceAccountToken: true`
(см. [values/headlamp.yaml](values/headlamp.yaml)) авторизует любого зашедшего
в UI как ServiceAccount самого пода Headlamp, которому чарт по умолчанию сам
биндит `cluster-admin`. Это осознанно **unsafe** и годится только для
одноразового локального k3d — отдельный `ServiceAccount admin-user` из
`bare-objects` больше не нужен и убран.

Для портов примера используем [привязку к loopback](https://docs.docker.com/engine/network/port-publishing/). Выполняйте команды на изолированной машине с одним пользователем.

## Требования

- Docker
- [k3d](https://k3d.io/)
- kubectl и Helm
- [helmfile](https://helmfile.readthedocs.io/) (+ `helm-diff` plugin: `helm plugin install https://github.com/databus23/helm-diff`)

Из корня репозитория перейдите в каталог лабы. Проверьте через `k3d cluster list`, что имя `k3s-default` свободно.

```sh
cd notes/istio/labs/1-istio-k3d
```

## 1. Создать кластер

k3d — это обвязка над k3s в докере, а не helm-чарт, поэтому кластер создаётся
отдельно от `helmfile apply`. Порт `9080:80@loadbalancer` тут не просто для
галочки — именно на него будет отвечать Istio Gateway из шага 2:

```bash
k3d cluster create --api-port 127.0.0.1:6550 -p '127.0.0.1:9080:80@loadbalancer' -p '127.0.0.1:9443:443@loadbalancer' --agents 2 --k3s-arg '--disable=traefik@server:*'
k3d cluster list
kubectl config get-contexts
kubectl config use-context k3d-k3s-default
```

## 2. Раскатать Istio + Headlamp + Gateway

```bash
helmfile apply
```

Перед первым релизом глобальный `prepare`-хук ставит CRD Kubernetes Gateway
API (`kubectl kustomize ... | kubectl apply -f -`, идемпотентно) — это не
Helm-объект, поэтому вне `releases:`. Дальше по цепочке `needs`:

1. `bare-objects` — namespace `istio-system`/`headlamp`/`istio-ingress`
2. `istio-base` (namespace `istio-system`)
3. `istiod` — увидев CRD Gateway API, сам создаёт `GatewayClass istio`
4. `headlamp` (namespace `headlamp`, чарт `headlamp/headlamp`, без логина —
   см. [values/headlamp.yaml](values/headlamp.yaml))
5. `dashboard-gateway` — `Gateway` (`gatewayClassName: istio`, порт 80) +
   `HTTPRoute` на сервис `headlamp:80`; istiod по факту создания `Gateway`
   сам поднимает Deployment+Service (LoadBalancer)

Проверить под и авто-созданный шлюз:

```bash
kubectl get pod -n headlamp
kubectl get gateway,svc -n istio-ingress
```

## 3. Доступ к UI

Напрямую через loadbalancer-порт k3d, без `kubectl proxy`/`port-forward` и
без токена — открыть <http://127.0.0.1:9080/>, UI сразу без экрана логина.

## 4. Уборка

Перед удалением проверьте, что `kubectl config current-context` показывает `k3d-k3s-default` и кластер создан для этой лабы.

```bash
helmfile destroy
k3d cluster delete k3s-default
```

> `helmfile apply` синкает только релизы, оставшиеся в `helmfile.yaml` —
> релиз, убранный из файла (как в своё время `istio-ingressgateway` при
> переходе на Gateway API, или дашборд под неверным именем при переходе на
> Headlamp), сам собой не удаляется и продолжает висеть в кластере. Это
> особенно больно для LoadBalancer-сервисов: их `svclb-*` DaemonSet-поды
> занимают hostPort 80/443 на всех нодах, из-за чего у *нового* сервиса
> (например, у Gateway API `gateway-istio`) свои `svclb-*` поды не могут
> зашедулиться (`Pending`) и наружу ничего не отвечает. Если после
> `helmfile apply` `localhost:9080` не отвечает — сначала проверить
> `helm list -A` на лишние релизы и `kubectl get pods -A | grep svclb` на
> `Pending`, и только потом искать проблему в сети/WSL.
