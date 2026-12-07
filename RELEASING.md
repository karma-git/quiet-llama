# Релизы Quiet Llama

Код и CI компонентов находятся в монорепозитории. Версии независимы; префиксы тегов не дают релизу одного компонента запустить публикацию другого.

| Компонент | Тег нового релиза | Последний релиз в старом репозитории |
| --- | --- | --- |
| `headlamp/node-overview` | `headlamp-node-overview-vX.Y.Z` | [v0.2.0](https://github.com/karma-git/headlamp-node-overview/releases/tag/v0.2.0) |
| `headlamp/traefik` | `headlamp-traefik-plugin-vX.Y.Z` | [v0.1.0](https://github.com/karma-git/headlamp-traefik-plugin/releases/tag/v0.1.0) |
| `charts/extra` | `helm-extra-vX.Y.Z` | [0.1.1](https://github.com/karma-git/helm-extra/releases/tag/0.1.1) |

## BB

У каждого плагина свой package.json и lockfile. Обновите версию в каталоге компонента через `npm version X.Y.Z --no-git-tag-version`. После слияния PR можно поставить независимый тег `nexus/vX.Y.Z` или `nexus-usage/vX.Y.Z` на проверенный коммит. Для установки из Git укажите имя в `--plugin` и полный тег после `@` либо ветку `main`. Индекс пакетов находится в `.bb/plugins.json`.

## Headlamp

1. Поднять версию через `npm version X.Y.Z --no-git-tag-version` из `headlamp/traefik`. Для Node Overview выполнить ту же команду из `headlamp/node-overview` с `-w headlamp-node-overview`. Внести `package.json` и lockfile в PR.
2. После слияния опубликовать [GitHub Release](https://github.com/karma-git/quiet-llama/releases) с соответствующим тегом на проверенном коммите. Workflow соберёт и прикрепит `.tar.gz`; SHA-256 будет в логе шага упаковки.
3. Отдельным PR обновить `artifacthub-pkg.yml`: версию, дату, URL и SHA-256 архива. При первом релизе также обновить ссылки на скачивание в README плагина. Не менять URL уже опубликованного архива на несуществующий.

Для переключения Artifact Hub владелец должен изменить URL **существующих** регистраций на каталоги `headlamp/node-overview` и `headlamp/traefik` ветки `main`, сохранив их `repositoryID`. Проверить, что обе карточки индексируются, а архивы скачиваются и устанавливаются через Headlamp. До переключения старые регистрации и архивы остаются доступны.

## Helm Extra

Обновить версию в `charts/extra/Chart.yaml` и поставить соответствующий тег. Workflow публикует в `oci://ghcr.io/karma-git/charts/extra` через `GITHUB_TOKEN`, без отдельного секрета. В настройках пакета GHCR он должен быть публичным, а репозиторию `quiet-llama` нужен доступ на запись в разделе Manage Actions access. После публикации проверить `helm pull` без логина. Docker Hub остаётся только для версий до `0.1.2`.

## Закрытие миграции

Не архивировать старые репозитории до проверки обоих каталогов Headlamp и установки новой версии чарта из OCI. В старых репозиториях остаются оригинальная история, теги и архивы; если нужна история в монорепе, переносить её отдельно от релизов. Открытые Dependabot PR в обоих старых репозиториях Headlamp не сливать автоматически: переоценить обновления в монорепе и закрыть старые PR после переключения.
