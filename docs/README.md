# Quiet Llama · Documentation

Read the [GitHub Wiki](https://github.com/karma-git/quiet-llama/wiki) or follow these source links in a checkout.

Откройте [GitHub Wiki](https://github.com/karma-git/quiet-llama/wiki) или читайте исходные материалы прямо в репозитории.

| English | Русский |
| --- | --- |
| [User guide](en/users/index.md) | [Пользователям](ru/users/index.md) |
| [Developer guide](en/developers/index.md) | [Разработчикам](ru/developers/index.md) |
| [Learn Istio](en/learn/index.md) | [Изучаем Istio](ru/learn/index.md) |
| [Edit and publish the Wiki](en/developers/wiki.md) | [Как обновлять Wiki](ru/developers/wiki.md) |

## Local checks · Локальная проверка

Python 3.10+ · Bash · Git

```sh
python3 -B -m unittest discover -s docs -p 'test_*.py'
bash docs/test_publish.sh
python3 -B docs/wiki.py --output "$(mktemp -d)"
```

[Catalog · Каталог](catalog.py) · [GitHub Actions](../.github/workflows/wiki.yml)
