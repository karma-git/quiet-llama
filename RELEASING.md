# Релизы Quiet Llama

Код и CI трёх компонентов находятся в монорепозитории. Версии независимы; префиксы тегов не дают релизу одного компонента запустить публикацию другого.

| Компонент | Тег нового релиза | Первый релиз в монорепозитории |
| --- | --- | --- |
| `headlamp/node-overview` | `headlamp-node-overview-vX.Y.Z` | [v0.2.1](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-node-overview-v0.2.1) |
| `headlamp/traefik` | `headlamp-traefik-plugin-vX.Y.Z` | [v0.1.1](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-traefik-plugin-v0.1.1) |
| `charts/extra` | `helm-extra-vX.Y.Z` | [0.1.2](https://github.com/karma-git/quiet-llama/tree/helm-extra-v0.1.2/charts/extra) |

## Headlamp

1. Поднять версию через `npm version X.Y.Z --no-git-tag-version` из `headlamp/traefik`. Для Node Overview выполнить ту же команду из `headlamp/node-overview` с `-w headlamp-node-overview`. Внести `package.json` и lockfile в PR.
2. После слияния опубликовать [GitHub Release](https://github.com/karma-git/quiet-llama/releases) с соответствующим тегом на проверенном коммите. Workflow соберёт и прикрепит `.tar.gz`; SHA-256 будет в логе шага упаковки.
3. Отдельным PR обновить `artifacthub-pkg.yml`: версию, дату, URL и SHA-256 архива. При первом релизе также обновить ссылки на скачивание в README плагина. Не менять URL уже опубликованного архива на несуществующий.

В Artifact Hub URL существующих регистраций должны вести в каталоги `headlamp/node-overview` и `headlamp/traefik` ветки `main`. Сохраните их `repositoryID` и проверьте, что обе карточки индексируются, а архивы скачиваются и устанавливаются через Headlamp.

## Helm Extra

Обновить версию в `charts/extra/Chart.yaml` и поставить соответствующий тег. Workflow публикует в `oci://ghcr.io/karma-git/charts/extra` через `GITHUB_TOKEN`, без отдельного секрета. В настройках пакета GHCR он должен быть публичным, а репозиторию `quiet-llama` нужен доступ на запись в разделе Manage Actions access. После публикации проверить `helm pull` без логина. Docker Hub остаётся только для версий до `0.1.2`.

## История релизов

Последние версии из отдельных репозиториев — Node Overview 0.2.0, Traefik 0.1.0 и Helm Extra 0.1.1. В таблице выше приведены первые релизы из монорепозитория. При изменении настроек публикации проверьте скачивание обоих плагинов и чарта.
