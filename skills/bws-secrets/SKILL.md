---
name: bws-secrets
description: Run commands, tests, deployments, and MCP servers with Bitwarden Secrets Manager (bws) secrets injected directly into child process RAM via the OS keyring (with-secrets). Use whenever a task needs API keys, cloud credentials, or runtime secrets without storing plaintext tokens in shell profiles, .env files, or agent transcripts. Covers Linux (secret-tool) and macOS (Keychain).
---

# Bitwarden Secrets (`with-secrets`)

Inject secrets from Bitwarden Secrets Manager directly into a child process's memory through `with-secrets` and the `bws` CLI. Keep secret values and `BWS_ACCESS_TOKEN` out of `.env` files, shell profiles, process arguments, and LLM context windows.

## Value-blind execution rules

1. **Never read or print secret values.** Do not run `env`, `printenv`, `set`, `echo "$SECRET"`, `bws secret get`, or `bws secret list` inside or outside `with-secrets`. Secret values must stay inside the child process RAM and never enter terminal output, logs, or agent transcripts.
2. **Use `with-secrets keys` and `with-secrets inspect` for metadata discovery.** Use `with-secrets keys` to discover available secret key names (it drops both `value` and `note` text). Only call `with-secrets inspect <KEY>` for one specific target key when you need its non-secret `Note` metadata (such as a public account ID, bucket name, or endpoint). Never run raw `bws secret list` or `bws secret get`, and never inspect unrelated projects or secrets.
3. **Always execute through `with-secrets run`.** Pass the target command after `--` so secrets exist only for that child process lifetime:
   ```sh
   with-secrets run --project <project-uuid-or-name> -- <command> [args...]
   ```
4. **Never write secrets to disk.** Do not create `.env` files, shell exports, or temporary credential files containing fetched secrets or `BWS_ACCESS_TOKEN`.
5. **Never store secrets in `Note` fields and use `UPPER_SNAKE_CASE` keys.** Treat a secret's `Note` field as non-secret metadata only, because `with-secrets inspect <KEY>` displays it. Name secret keys in `UPPER_SNAKE_CASE` POSIX format so `bws run` exports shell-compatible environment variables cleanly.
6. **Never pass or ask for raw tokens in chat.** If `with-secrets auth status` reports a missing token, ask the user to run `with-secrets auth set` directly in their own terminal. Never request that the user paste `BWS_ACCESS_TOKEN` into an agent prompt.
7. **Confirm scope before destructive or external actions.** Running tests or read-only checks with injected credentials is routine; confirm with the user before deploying, mutating production infrastructure, or sending external requests on their behalf.

## Daily workflow

1. **Check local readiness** (safe, value-blind):
   ```sh
   with-secrets auth status
   with-secrets auth status --verify
   ```
   Use `scripts/with-secrets` relative to this `SKILL.md` if `with-secrets` is not on `PATH`.
2. **Discover accessible project scopes and secret key names** (value-blind):
   ```sh
   with-secrets projects
   with-secrets keys --project my-app-dev
   with-secrets inspect MY_SERVICE_KEY --project my-app-dev
   ```
   `keys` lists only `key`, `id`, `projectId`, and whether a note exists (`[note]` / `hasNote`), discarding both `value` and `note` text. `inspect <key-or-uuid>` surfaces metadata and the non-secret `note` for a single secret while discarding `value`.
   Pass `--refresh` to `auth status`, `doctor`, `projects`, `keys`, `inspect`, or `run` after changing Machine Account permissions in the Bitwarden Web Vault so `with-secrets` clears cached JWT files in `~/.config/bws/state/` and fetches a fresh token immediately.
3. **Run the target command with scoped secrets**:
   ```sh
   # Explicit project by name or UUID
   with-secrets run --project my-app-dev -- pytest tests/integration

   # Using .bws-project in the repository root or BWS_PROJECT in the environment
   with-secrets run -- npm run deploy

   # Shell expansion when a command needs $VAR interpolation inside the child
   with-secrets run --project my-app-dev -- sh -c 'curl -fsS -H "Authorization: Bearer $API_TOKEN" https://api.example.com/health'
   ```
   `with-secrets` fetches `BWS_ACCESS_TOKEN` from the OS keyring in memory, hardens `~/.config/bws` and `~/.config/bws/state` to `0700` (and cached state files to `0600`) under `umask 0077`, passes `BWS_ACCESS_TOKEN` to `bws run` via environment (never argv), and `bws run` removes `BWS_ACCESS_TOKEN` from the child process environment before spawning the command.
   Use `--no-inherit-env` when you want a clean child environment containing only `PATH` and the injected project secrets.

## Project & profile resolution

- **Project scope precedence**: `--project <uuid-or-name>` > `BWS_PROJECT` environment variable > nearest `.bws-project` file (walking upward to the Git repository root).
- **`.bws-project` format**: a single non-comment line containing either the project UUID (preferred for stability and zero extra API round-trip) or the exact project name. Safe to commit because it contains no secrets.
- **Keyring profile**: defaults to `agents` (or `WITH_SECRETS_PROFILE`). Pass `--profile <name>` to separate Machine Accounts (for example, `agents` vs `prod-deploy`).

## Setup & onboarding

Read only the guide you need:
- [Bitwarden Secrets Manager setup](references/bitwarden-setup.md) — activating Secrets Manager in a Free Organization, creating scoped Projects and Read-Only Machine Accounts isolated from personal Password Manager vaults.
- [Linux & macOS setup and MCP wrappers](references/platforms.md) — installing `bws` v2.1.0 with SHA-256 verification, installing `with-secrets`, OS keyring behavior (`secret-tool` / macOS Keychain), and wrapping MCP servers cleanly.

## Troubleshooting

- **`bws: missing`**: follow [platforms.md](references/platforms.md) to install `bws` via the official installer or SHA-256-verified release archive.
- **`token: missing`**: ask the user to run `with-secrets auth set` in a local terminal and paste their read-only Machine Account token there.
- **`keyring: error`**: on Linux, verify `secret-tool` is installed and the user's desktop Secret Service (GNOME Keyring / COSMIC Secret Service) is unlocked; on macOS, ensure the login Keychain is unlocked (`security unlock-keychain`).
- **`Project '...' not found` or newly granted secrets not appearing**: run `with-secrets projects --refresh` (or add `--refresh` to `keys`, `inspect`, `run`, or `auth status --verify`) to clear stale cached JWTs in `~/.config/bws/state/` and verify exact project names granted to the active Machine Account.
