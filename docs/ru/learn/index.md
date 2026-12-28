# Изучаем Istio

Здесь собраны личные конспекты и самостоятельная лабораторная работа. Можно начать с теории или сразу перейти к локальному развёртыванию.

| Задача | Порядок чтения |
| --- | --- |
| Разобраться в устройстве сети | [Архитектура и сайдкары](../../../notes/istio/notes/02-introduction-to-istio-service-mesh.md) → [Установка](../../../notes/istio/notes/03-installing-and-configuring-istio-service-mesh.md) → [Ambient](../../../notes/istio/notes/09-ambient-mode.md) |
| Проследить маршрут запроса | [Входящий и исходящий трафик](../../../notes/istio/notes/04-managing-ingress-and-egress-traffic.md) → [Трафик между сервисами](../../../notes/istio/notes/05-managing-traffic-with-istio.md) → [Отказоустойчивость](../../../notes/istio/notes/06-resiliency-and-fault-injection.md) |
| Обслуживать сеть | [Наблюдаемость](../../../notes/istio/notes/07-observability-in-istio.md) → [Безопасность](../../../notes/istio/notes/08-security.md) → [Продвинутые темы](../../../notes/istio/notes/10-advanced-topics.md) → [Поиск неисправностей](../../../notes/istio/notes/11-troubleshooting.md) |

[Все 11 глав](../../../notes/istio/README.md) · [Практика на k3d](../../../notes/istio/labs/1-istio-k3d/README.md)

Примеры отражают версии на момент написания конспекта. Перед применением сверьте версию Istio и установленные CRD шлюзов. Работайте в одноразовом кластере без доступа к производственному окружению.
