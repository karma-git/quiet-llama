# Nexus Usage

Open **Usage** in the sidebar for machine-wide token history. Enable **Show thread stats** to see usage for the current thread in its header. Both surfaces follow the active BB theme and work with Nexus disabled.

```sh
bb plugin install git:https://github.com/karma-git/quiet-llama.git@main --plugin nexus-usage
```

- **Machine history.** The Usage page reads Token Monitor’s local SQLite archive on the BB server. It shows daily totals and usage by tool over the last seven days, refreshes once a minute while open, and displays **No data** for missing days. The reader depends on the internal archive format used by [Token Monitor](https://github.com/Javis603/token-monitor).
- **Thread stats.** The header shows the provider, model, context usage, and tokens when available from BB. Additional token counts and estimated costs appear when the provider session ID from BB matches a session in the local tokscale report. Cost estimates use API list prices.
- **Account quotas.** Quotas come from Account Pooler for Codex and from `tokscale usage` for other supported providers. Users viewing a thread can see the labels of accounts for that provider on the BB server.
- **Optional tools.** The plugin checks `TOKSCALE_BIN`, then the binary bundled with Token Monitor.app on Apple Silicon, then `tokscale` on the server’s PATH. BB’s own thread metrics remain available when the archive or external tools are missing.

For local development, run `npm ci`, `npm run check`, and `npm run build` in this directory.
