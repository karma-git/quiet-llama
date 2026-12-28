# Freefall для Vicinae

Расширение [Vicinae](https://vicinae.com) версии 0.31+ для управления [Freefall](https://github.com/walidboulanouar/freefall) в Linux с Wayland и COSMIC. [Навык для агентов](freefall.md) устанавливается отдельно и может использовать тот же Brain через [параметр `--vicinae`](linux.md).

## Установка и первая проверка

В `~/.local/bin` или `PATH` нужны Python CLI `freefall` для Brain и диагностики, клиент `freefall-linux` для рабочего стола и `freefall-talk` для голосового режима. Доступность Drive зависит от сборки клиента.

```sh
cd vicinae/freefall
npm ci
npx vici build
vicinae cmd ls | grep freefall
```

Сборка устанавливает расширение в `~/.local/share/vicinae/extensions/freefall`. Если каталог расширений появился впервые и команд нет, один раз перезапустите демон командой `systemctl --user restart vicinae` и повторите проверку.

## Команды

| Команда | Что делает |
| --- | --- |
| **Freefall: Run Task** | Форма с задачей, режимом, статусом Brain и агента, шириной кадра (`--max-width`) и лимитом времени (`--seconds`). |
| **Freefall: Control Center** | Управление Brain, остановка агента, диагностика `freefall doctor`, переключение голоса, история, логи и воспроизведение трасс JSONL через `freefall replay`. |
| **Freefall: Stop Agent** | Вызывает `freefall-linux stop` и показывает уведомление. Проверьте состояние задачи. |
| **Freefall: Voice Talk** | Закрывает лаунчер и запускает `freefall-talk --toggle` в фоне. Использует микрофон. |

Откройте **Control Center** и проверьте диагностику до запуска задачи. **Drive** управляет мышью и клавиатурой, **Background** работает через AT-SPI с указанным `--private` окном, **Guide** подсказывает шаги. **Dry-run** обходится без ввода, но может передать кадры модели. Уточните область захвата и получателей до подтверждения.

## Где искать логи

Расширение читает `~/.config/freefall/env`. Переменные `FREEFALL_PROVIDER`, `FREEFALL_DECIDER`, `FREEFALL_STT`, `FREEFALL_WAYLAND_CAPTURE` и `FREEFALL_PORT` определяют параметры сеанса. Локальный Brain обычно доступен на `127.0.0.1:18765`. Клиент использует `~/.config/freefall/owner-token` с правами `0600`.

При захвате экрана лаунчер закрывается, клиент работает отдельно и по завершении отправляет уведомление. Для Dry-run и действия **Run & View Live Output** в Guide доступен живой вывод.

История последних 30 запусков хранится в `~/.freefall/vicinae-runs.json` с правами `0600`, логи — в `/tmp/freefall-vicinae-runs/`, журнал Brain — в `/tmp/freefall-drive-brain-18765.log` для стандартного порта. Логи могут содержать текст задач. Удалите приватные данные перед публикацией фрагментов.

[Сборка и тестирование](../developers/vicinae.md)
