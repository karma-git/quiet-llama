# Bitwarden Secrets Agent Skill

Use [Bitwarden Secrets Manager](https://bitwarden.com/products/secrets-manager/) (`bws`) from Codex, Claude Code, or other coding agents that understand `SKILL.md`, including agents running in Orca. The included `with-secrets` helper reads `BWS_ACCESS_TOKEN` from your OS keyring and injects scoped project secrets into child process RAM so tokens and secret values stay out of shell profiles, `.env` files, and agent transcripts.

## Architecture and security model

- **Personal vault isolation**: Bitwarden Secrets Manager operates inside an Organization with scoped Projects and Read-Only Machine Accounts. Machine Accounts cannot read your personal Bitwarden Password Manager logins, passkeys, or cards.
- **OS keyring storage**: `with-secrets` stores `BWS_ACCESS_TOKEN` per profile (`service=bws`, `account=<profile>`, default `agents`) in the native OS keyring — `secret-tool` (libsecret / GNOME Keyring / COSMIC Secret Service) on Linux and `/usr/bin/security` on macOS. Writes pipe the token over stdin (`secret-tool store` / `security -i`) so the token never appears in process arguments (`ps`).
- **State cache hardening**: On POSIX systems, `with-secrets` enforces `umask 0077` before calling `bws`, ensures `~/.config/bws` (or the parent of `BWS_CONFIG_FILE`) and its `state/` directory are mode `0700`, and tightens cached JWT state files to `0600` without following symlinks.
- **Value-blind child-process execution**: `with-secrets run` passes `BWS_ACCESS_TOKEN` to `bws run` only via subprocess environment and replaces itself with `os.execve`. `bws run` removes `BWS_ACCESS_TOKEN` from the child environment before spawning your command, and `with-secrets` quotes child arguments with `exec` + `shlex.join` so secrets stay in child process RAM without shell injection.

## Install

### 1. Install `bws`

On Linux and macOS, install the official `bws` CLI via Bitwarden's SHA-256-verifying installer (or use the manual SHA-256-verified release archives in the [Linux and macOS guide](../../skills/bws-secrets/references/platforms.md)):

```sh
curl -fsSL https://bws.bitwarden.com/install | sh
bws --version
```

### 2. Install the skill and `with-secrets`

With Node.js 22.20+ and the [Skills CLI](https://github.com/vercel-labs/skills), run the installer in a terminal. To pin an audited version, replace `main` with a commit SHA.

```sh
npx skills@1.12.2 add karma-git/quiet-llama@main --skill bws-secrets --global --agent codex claude-code
```

For a local checkout, replace `karma-git/quiet-llama@main` with `.` and run from the repository root. Without Node.js, copy the complete [skill directory](../../skills/bws-secrets) to `~/.agents/skills/bws-secrets` and link it at `~/.claude/skills/bws-secrets` for Claude Code. Then expose `with-secrets` on your `PATH`:

```sh
mkdir -p ~/.local/bin
ln -sf ~/.agents/skills/bws-secrets/scripts/with-secrets ~/.local/bin/with-secrets
```

## Onboard a machine

1. Create a scoped Project and a Read-Only Machine Account in Bitwarden Secrets Manager (see the [Bitwarden setup guide](../../skills/bws-secrets/references/bitwarden-setup.md)).
2. Store the Machine Account access token once per machine and verify connectivity:

```sh
with-secrets auth set
with-secrets auth status --verify
with-secrets projects
with-secrets keys --project my-app-dev
```

3. Optionally commit a `.bws-project` file (containing a single project UUID or exact name, no secrets) in a repository root, or wrap stdio MCP servers with `with-secrets run --project <uuid> -- <server-cmd>` (see [Linux and macOS setup](../../skills/bws-secrets/references/platforms.md)).

## Command reference

| Command | Purpose |
| --- | --- |
| `with-secrets auth set [--profile <name>]` | Prompt silently (or read stdin) and store `BWS_ACCESS_TOKEN` in the OS keyring without echoing it or exposing it in argv. |
| `with-secrets auth status [--profile <name>] [--verify] [--refresh] [--json]` | Check `bws`, OS keyring availability, token presence, and (with `--verify`) API connectivity and accessible projects. Alias: `with-secrets doctor`. |
| `with-secrets auth clear [--profile <name>]` | Remove the stored access token for `<profile>` from the OS keyring. |
| `with-secrets projects [--profile <name>] [--refresh] [--json]` | List accessible project UUIDs and names (never secret values). |
| `with-secrets keys [--profile <name>] [--project <id-or-name> \| --all-projects] [--refresh] [--json]` | List secret keys, IDs, project IDs, and whether a note exists (`[note]` / `hasNote`), discarding both `value` and `note` text. |
| `with-secrets inspect <key-or-uuid> [--profile <name>] [--project <id-or-name>] [--refresh] [--json]` | Display safe metadata and the non-secret `Note` field for a single secret without ever printing `value` or its length. |
| `with-secrets run [--profile <name>] [--project <id-or-name>] [--no-inherit-env] [--refresh] -- <command> [args...]` | Inject scoped project secrets directly into child process RAM; `--no-inherit-env` passes only `PATH` and injected secrets. |

- **Project resolution order**: `--project <uuid-or-name>` > `BWS_PROJECT` environment variable > nearest `.bws-project` file (walking upward to the Git root).
- **Profile selection**: `--profile <name>` > `WITH_SECRETS_PROFILE` > `agents`.
- **Cache refresh (`--refresh`)**: clears cached JWT files in `~/.config/bws/state/` before calling `bws` so Web Vault permission changes take effect immediately.

## Best practices

- **Use `UPPER_SNAKE_CASE` secret keys**: POSIX-compliant variable names (such as `OPENAI_API_KEY` or `R2_SECRET_ACCESS_KEY`) export cleanly into child shells under `bws run`.
- **Keep secrets out of `Note` fields**: reserve a secret's `Note` field strictly for non-secret metadata (account IDs, bucket names, endpoints, rotation reminders), because `with-secrets inspect <KEY>` surfaces `Note` to agents.
- **Stay value-blind in agent sessions**: discover keys with `with-secrets keys`, inspect one target key's metadata with `with-secrets inspect <KEY>`, and run tools through `with-secrets run -- <command>`. Never run `env`, `printenv`, `echo "$SECRET"`, `bws secret list`, or `bws secret get` inside an agent session.

## Guides

| Guide | What to check |
| --- | --- |
| [Bitwarden setup](../../skills/bws-secrets/references/bitwarden-setup.md) | Free Organization Secrets Manager activation, scoped Projects, `UPPER_SNAKE_CASE` keys, `Note` hygiene, and Read-Only Machine Accounts |
| [Linux and macOS](../../skills/bws-secrets/references/platforms.md) | Official installer and SHA-256 release zips, OS keyring backends, state hardening, `.bws-project`, and MCP server wrappers |

[Skill source](../../skills/bws-secrets/SKILL.md) · [Developer guide](../developers/skills.md)
