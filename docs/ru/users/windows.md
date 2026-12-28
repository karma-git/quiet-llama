# Freefall на Windows

Для Python 3.9+ используйте `py -3 scripts/freefall_skill.py detect`. В предварительной MSI-сборке может быть встроенный Python без системной команды `py`. Проверить доступные программы можно в PowerShell.

```powershell
Get-Command freefall-windows.exe, freefall-brain.cmd, freefall -ErrorAction SilentlyContinue
freefall-windows.exe --help
```

Выберите нужный локальный Brain. Для запуска сервера из MSI используйте отдельное окно с `freefall-brain.cmd`. Проверьте адрес, обычно `127.0.0.1:8765`. Для изолированной демонстрации запустите отдельный Brain с `--provider fake:demo --decider local`. Сверьте провайдера перед `freefall-windows.exe --fake --text hi`.

Для режима Guide после разрешения на конкретное окно подойдёт `py -3 scripts/freefall_skill.py run --mode guide --private notepad --text 'Explain how to find text'` или `freefall-windows.exe --mode guide --private notepad --text 'Explain how to find text'`. В Background обязательны `--private` и разрешение `--allow-input` у помощника. Используйте имя исполняемого файла. Если открыто несколько экземпляров, уточните выбранный. Учитывайте запрет на управление окном терминала или хост-приложения.

**Предварительный клиент Windows отклоняет Drive.** Доступность других режимов проверьте через [MCP](mcp.md) и подключённый клиент. Для остановки используйте двойной Esc при поддержке, Ctrl+C в консоли клиента или `freefall_stop` для задачи MCP. Скройте частные названия окон перед публикацией ошибок.

[Клиент Windows](https://github.com/walidboulanouar/freefall/blob/main/clients/windows/README.md)
