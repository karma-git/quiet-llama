# Windows

Use `py -3 scripts/freefall_skill.py detect` in the skill directory if Python 3.9+ is available. A preview MSI can bundle a runtime without installing the `py` launcher. Use native PowerShell commands in that case.

```powershell
Get-Command freefall-windows.exe, freefall-brain.cmd, freefall -ErrorAction SilentlyContinue
freefall-windows.exe --help
```

Use the intended local Brain. If startup is authorized, `freefall-brain.cmd` starts the MSI's server in its own terminal. Check the endpoint, usually `127.0.0.1:8765`. For an isolated demo start a dedicated Brain with `--provider fake:demo --decider local` and check the reported provider before using `freefall-windows.exe --fake --text hi`. Stop only the server you started.

After authorization for the named window, an example guide request is `py -3 scripts/freefall_skill.py run --mode guide --private notepad --text 'Explain how to find text'` or `freefall-windows.exe --mode guide --private notepad --text 'Explain how to find text'`. Background also requires `--private` and the helper's `--allow-input`. Use an executable name, not a Linux PID or a document title. Check the selected instance if several are open. Respect refusals for terminal or host windows.

The preview CLI refuses Drive. For other modes check the live [MCP tools](mcp.md) and their connected client. Stop with Esc twice where supported, Ctrl+C in the client's own console or `freefall_stop` for a connected MCP task. Avoid sharing error output with private window titles.

[Windows client](https://github.com/walidboulanouar/freefall/blob/main/clients/windows/README.md)
