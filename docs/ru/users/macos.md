# Freefall на macOS

Если сеансом управляет приложение, начните с [подключения MCP](mcp.md). Для Background, Guide и частного режима проверьте выбранное окно и текущий режим приложения. Оставьте окно видимым. Сервер без подключённого клиента может предлагать только Dry-run.

`detect` проверяет стандартные каталоги Applications и PATH. Приложение в строке меню и Python CLI устанавливаются отдельно. Если доступно только приложение, а MCP не подключён, воспользуйтесь интерфейсом приложения. Наличие CLI в пакете приложения не гарантируется.

| Помощник | Python CLI из PATH |
| --- | --- |
| `python3 scripts/freefall_skill.py doctor` | `freefall doctor` |
| `python3 scripts/freefall_skill.py run --text 'Describe the active window'` | `freefall run --dry-run --text 'Describe the active window'` |
| `python3 scripts/freefall_skill.py run --mode drive --allow-input --text 'Open a blank editor and stop'` | `freefall run --live --text 'Open a blank editor and stop'` |

Последняя команда включает настоящий ввод с интерактивным подтверждением. CLI не ограничивает захват одним приложением. Для такой задачи используйте приложение. Разрешения «Запись экрана» и «Универсальный доступ» пользователь выдаёт процессу, который захватывает экран или управляет вводом.

Остановите задачу кнопкой Stop, двойным Esc при его поддержке или Ctrl+C в терминале этой задачи.

[Приложение и CLI Freefall](https://github.com/walidboulanouar/freefall#readme)
