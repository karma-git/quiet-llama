# Quiet Llama

Плагины Headlamp и Vicinae, чарт Helm, навыки для агентов и практикум по Istio.

**[GitHub Wiki](https://github.com/karma-git/quiet-llama/wiki)** · [Markdown](docs/README.md)

| English | Русский |
| --- | --- |
| [User guide](https://github.com/karma-git/quiet-llama/wiki/EN-Users) | [Пользователям](https://github.com/karma-git/quiet-llama/wiki/RU-Users) |
| [Developer guide](https://github.com/karma-git/quiet-llama/wiki/EN-Developers) | [Разработчикам](https://github.com/karma-git/quiet-llama/wiki/RU-Developers) |
| [Learn Istio](https://github.com/karma-git/quiet-llama/wiki/EN-Learn) | [Изучаем Istio](https://github.com/karma-git/quiet-llama/wiki/RU-Learn) |

![Node Overview: карта подов, группировка нод по зонам и фильтр ns:payments](headlamp/node-overview/demo.gif)

Node Overview в standalone-режиме на демонстрационных данных. [Попробовать на своём кластере](headlamp/node-overview/README.md#standalone-app).

- [Istio](notes/istio/README.md) — конспект и [лаба на k3d](notes/istio/labs/1-istio-k3d/README.md).
- [Headlamp Node Overview](headlamp/node-overview/README.md) — карта нод и подов, метрики ресурсов и фильтры.
- [Headlamp Traefik](headlamp/traefik/README.md) — обзор трафика и маршрутов Traefik.
- [Helm Extra](charts/extra/README.md) — чарт для Kubernetes-манифестов из `extraDeploy`.
- [Vicinae Freefall](vicinae/freefall/README.md) — расширение Vicinae для управления Freefall на Linux Wayland/COSMIC.
- [Freefall Agent Skill](skills/freefall/SKILL.md) — управление рабочим столом через CLI или MCP из Codex, Claude Code и других агентов.

У каждого плагина свои зависимости и команды сборки. Изменения в компоненты вносятся здесь; порядок публикации и переключения со старых репозиториев описан в [инструкции по релизам](RELEASING.md).

## Freefall для агентов

Навык использует уже установленный [Freefall](https://github.com/walidboulanouar/freefall) или подключённые инструменты MCP. Он подходит для Codex и Claude Code, в том числе внутри Orca. Поддержка режимов зависит от клиента. Подробности для [Linux и Vicinae](skills/freefall/references/linux.md), [macOS](skills/freefall/references/macos.md), [Windows](skills/freefall/references/windows.md) и [MCP](skills/freefall/references/mcp.md).

Из корня этой копии репозитория установи навык для своего пользователя через [Skills CLI](https://github.com/vercel-labs/skills) с Node.js 22.20 или новее.

```sh
npx skills@1.12.2 add . --skill freefall --global --agent codex claude-code
```

Для установки с GitHub замени `.` на `karma-git/quiet-llama@<ref>`, где `<ref>` обозначает ветку, тег или коммит с каталогом `skills/freefall`. Без Node.js можно скопировать этот каталог целиком в `~/.agents/skills/freefall` и подключить его к `~/.claude/skills/freefall` симлинком.

В новом чате попробуй «Через Freefall проверь, какие клиенты установлены. Экран не захватывай». Для проверки из репозитория достаточно Python 3.9+ без дополнительных библиотек.

```sh
python3 skills/freefall/scripts/freefall_skill.py detect
python3 -B -m unittest discover -s tests/skills -p 'test_freefall.py'
```
