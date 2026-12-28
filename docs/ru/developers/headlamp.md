# Разработка плагинов Headlamp

Используйте Node.js 22, как в CI. Устанавливайте зависимости в каталоге плагина. Каждый блок ниже начинается в корне репозитория.

## Node Overview

[Node Overview](../users/node-overview.md) использует npm workspaces. Преобразование данных, расчёт расположения, фильтры и отрисовка на canvas находятся в [core](../../../headlamp/node-overview/packages/core). Этот код используют [плагин Headlamp](../../../headlamp/node-overview/packages/headlamp-node-overview) и [отдельное приложение](../../../headlamp/node-overview/packages/app). Примеры установки в кластере лежат в [deploy](../../../headlamp/node-overview/deploy).

```sh
cd headlamp/node-overview
npm ci
if [ ! -d packages/headlamp-node-overview/node_modules ]; then
  ln -s ../../node_modules packages/headlamp-node-overview/node_modules
fi
npm test
npm run plugin:tsc
npm run plugin:lint
npm run plugin:build
npm run build
```

Симлинк нужен, чтобы Headlamp CLI нашёл зависимости в корне workspace. Для разработки плагина используйте `npm run plugin:start`. Для отдельного приложения проверьте контекст и запустите в двух терминалах `kubectl proxy --port=8001` и `npm run dev`. Vite перенаправит `/api` и `/apis` на прокси.

## Traefik

У [плагина Traefik](../users/traefik.md) собственный lock-файл. Проверяйте сопоставление маршрутов отдельно от живых метрик. При изменении Overview проверьте пустой результат и отсутствие прав на прокси подов.

```sh
cd headlamp/traefik
npm ci
npm run tsc
npm run lint
npm test
npm run build
```

Команда `npm start` следит за изменениями при разработке с Headlamp Desktop. Если контекстов слишком много, запустите Headlamp с небольшим kubeconfig. См. [CI Node Overview](../../../.github/workflows/headlamp-node-overview.yml), [CI Traefik](../../../.github/workflows/headlamp-traefik-plugin.yml) и [порядок релизов](../../../RELEASING.md).
