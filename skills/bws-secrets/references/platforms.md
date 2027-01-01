# Linux and macOS Setup

`with-secrets` requires Python 3.9+ (standard library only), the official Bitwarden Secrets Manager CLI (`bws`), and the platform's built-in keyring tool.

## Linux

### 1. Prerequisites

Ensure `secret-tool` is installed (part of `libsecret-tools` on Debian, Ubuntu, and Pop!_OS; `libsecret` on Fedora and Arch) and your desktop Secret Service (GNOME Keyring or COSMIC Secret Service) is active.

```sh
which secret-tool
```

### 2. Install `bws`

Install using Bitwarden's official installer script (verifies SHA-256) or manually into `~/.local/bin` (no `sudo` required):

```sh
# Option A: Official Bitwarden installer (verifies SHA-256)
curl -fsSL https://bws.bitwarden.com/install | sh

# Option B: Official Linux release zip (manual SHA-256 verification, no sudo)
mkdir -p ~/.local/bin /tmp/bws-install && cd /tmp/bws-install
curl -fsSLO https://github.com/bitwarden/sdk-sm/releases/download/bws-v2.1.0/bws-x86_64-unknown-linux-gnu-2.1.0.zip
curl -fsSLO https://github.com/bitwarden/sdk-sm/releases/download/bws-v2.1.0/bws-sha256-checksums-2.1.0.txt
grep 'bws-x86_64-unknown-linux-gnu-2.1.0.zip' bws-sha256-checksums-2.1.0.txt | sha256sum -c -
unzip -o bws-x86_64-unknown-linux-gnu-2.1.0.zip
install -m 0755 bws ~/.local/bin/bws
rm -rf /tmp/bws-install
bws --version
```

On ARM64 Linux, substitute `bws-aarch64-unknown-linux-gnu-2.1.0.zip` in Option B. Ensure `~/.local/bin` is on your `PATH`.

### 3. Install `with-secrets`

From a checkout of `quiet-llama` or an installed skill directory (`~/.agents/skills/bws-secrets`):

```sh
ln -sf ~/.agents/skills/bws-secrets/scripts/with-secrets ~/.local/bin/with-secrets
with-secrets auth status
```

### Linux keyring details

- `with-secrets` stores tokens under libsecret attributes `service=bws` and `account=<profile>` (default profile: `agents`).
- `auth set` pipes the token to `secret-tool store` over stdin so it never appears in process arguments (`ps`).
- `auth status` uses `secret-tool search` to check entry existence without reading the token value unless `--verify` is passed.

## macOS

### 1. Install `bws`

Install using Bitwarden's official installer script (which verifies SHA-256 checksums and installs `bws` from `bitwarden/sdk-sm`) or manually from the official universal macOS release archive:

```sh
# Option A: Official Bitwarden installer (verifies SHA-256)
curl -fsSL https://bws.bitwarden.com/install | sh

# Option B: Official universal release zip (manual SHA-256 verification)
mkdir -p ~/.local/bin /tmp/bws-install && cd /tmp/bws-install
curl -fsSLO https://github.com/bitwarden/sdk-sm/releases/download/bws-v2.1.0/bws-macos-universal-2.1.0.zip
curl -fsSLO https://github.com/bitwarden/sdk-sm/releases/download/bws-v2.1.0/bws-sha256-checksums-2.1.0.txt
grep 'bws-macos-universal-2.1.0.zip' bws-sha256-checksums-2.1.0.txt | shasum -a 256 -c -
unzip -o bws-macos-universal-2.1.0.zip
install -m 0755 bws ~/.local/bin/bws
rm -rf /tmp/bws-install
bws --version
```

Alternatives if you already use them: `mise use -g bitwarden-secrets-manager@latest` or `cargo install bws --locked`.

### 2. Install `with-secrets`

```sh
mkdir -p ~/.local/bin
ln -sf ~/.agents/skills/bws-secrets/scripts/with-secrets ~/.local/bin/with-secrets
with-secrets auth status
```

Ensure `~/.local/bin` is in your `PATH` (for example in `~/.zshrc`).

### macOS Keychain details

- `with-secrets` uses `/usr/bin/security` with generic password attributes `-s bws` and `-a <profile>`.
- `auth set` feeds `add-generic-password -U ...` to `/usr/bin/security -i` over stdin so the token never appears in `ps` output.
- `auth status` calls `find-generic-password` without `-w` to check presence without retrieving password bytes unless `--verify` is requested.

## First-time machine onboarding

Once `bws` and `with-secrets` are installed on a machine:

```sh
with-secrets auth set
with-secrets auth status --verify
with-secrets projects
```

## Project pinning with `.bws-project`

Place a `.bws-project` file in a repository root containing a single project UUID or exact project name:

```text
# Bitwarden Secrets Manager project for this repository
01234567-89ab-cdef-0123-456789abcdef
```

Commit `.bws-project` if the project scope is shared across machines; it holds no secrets. Override it anytime with `--project <uuid-or-name>` or `BWS_PROJECT=<uuid-or-name>`.

## Wrapping MCP servers

Wrap stdio MCP servers with `with-secrets run` so API keys never sit in `mcp.json`, Claude Desktop config, or Codex config files:

```json
{
  "mcpServers": {
    "example-api": {
      "command": "with-secrets",
      "args": [
        "run",
        "--project",
        "01234567-89ab-cdef-0123-456789abcdef",
        "--",
        "npx",
        "-y",
        "@example/mcp-server"
      ]
    }
  }
}
```

## State cache hardening and `--refresh`

`bws` caches short-lived OAuth JWT files under `~/.config/bws/state/` (or `<dirname($BWS_CONFIG_FILE)>/state`). Under default Linux `umask 0002`, `bws` can create those files world-readable (`0664`), and cached JWTs can temporarily mask newly added Project grants.

- On POSIX systems (Linux and macOS), `with-secrets` sets `umask 0077` before invoking `bws`, ensures the `bws` config and `state` directories are `0700`, and tightens regular files inside `state/` to `0600` (without following symlinks).
- Pass `--refresh` to `auth status`, `doctor`, `projects`, `keys`, `inspect`, or `run` to clear cached regular files in `state/` before calling `bws` so Web Vault permission updates take effect immediately.

## Regional or self-hosted Bitwarden servers

`bws` honors `BWS_SERVER_URL` from the environment (for example `https://vault.bitwarden.eu` for Bitwarden EU cloud). `with-secrets` preserves `BWS_SERVER_URL` when invoking `bws`.
