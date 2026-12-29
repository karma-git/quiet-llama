# Bitwarden Secrets Manager Setup

Bitwarden Secrets Manager stores machine-to-machine runtime secrets inside an Organization, completely isolated from personal Password Manager vaults.

## 1. Enable Secrets Manager on a Free Organization

1. Sign in to the Bitwarden Web Vault (`https://vault.bitwarden.com` or `https://vault.bitwarden.eu`).
2. Create or select a **Free Organization** (personal Password Manager items remain separate and are never exposed to Secrets Manager).
3. Open **Admin Console** -> **Billing** -> **Subscription**.
4. Choose **Subscribe to Secrets Manager** (the Free plan includes Secrets Manager with projects and machine accounts suitable for personal and small-team workflows).

## 2. Create scoped Projects

1. Switch to **Secrets Manager** from the app switcher.
2. Create one **Project** per environment or application boundary (for example, `local-dev`, `staging`, or `my-service`).
3. Add runtime secrets to the appropriate Project using `UPPER_SNAKE_CASE` POSIX environment variable names (such as `OPENAI_API_KEY`, `DATABASE_URL`, `AWS_ACCESS_KEY_ID`). Avoid hyphens or spaces in secret keys so `bws run` exports shell-compatible environment variables cleanly.
4. Keep the **Note** field strictly for non-secret metadata (for example, public account IDs, bucket names, service endpoints, or rotation notes). Never store secondary passwords, tokens, or private keys in **Note**, because `with-secrets inspect <KEY>` surfaces `Note` to help agents read non-secret context without accessing `value`.
5. Note the **Project UUID** from the Project details view if you plan to pin it in `.bws-project`.

## 3. Create a Read-Only Machine Account

1. In Secrets Manager, open **Machine accounts** -> **New machine account** (for example, `agents-readonly`).
2. Under **Projects**, grant access only to the specific Projects your coding agents or local tools need, and set permission to **Can read** (never **Can read, write** unless automation genuinely must modify secrets).
3. Open the **Access tokens** tab -> **Create access token**.
4. Give the token a descriptive name (such as `laptop-agents`) and an expiration policy if desired.
5. Copy the generated token **once** and store it immediately in your OS keyring from a local terminal:
   ```sh
   with-secrets auth set
   ```
   Never save the token in `.bashrc`, `.zshrc`, `.env`, Git repositories, or agent chat transcripts.

## 4. Separation and rotation

- **Personal vault isolation**: Machine Accounts can only access Secrets Manager Projects explicitly assigned to them. They cannot see your personal Password Manager logins, passkeys, or cards.
- **Multiple profiles**: Create separate Machine Accounts for different trust levels (for example, `agents` for read-only dev/test projects and `deploy` for release environments) and store each under its own keyring profile with `with-secrets auth set --profile <name>`.
- **Token rotation**: Generate a new access token in Bitwarden Secrets Manager, run `with-secrets auth set --profile <name>` on each machine to overwrite the keyring entry, verify with `with-secrets auth status --verify --profile <name>`, and revoke the old token in the Web Vault.
- **Permission changes and cache refresh**: `bws` caches short-lived OAuth JWTs under `~/.config/bws/state/`. After granting or revoking a Project on a Machine Account in the Web Vault, pass `--refresh` (for example, `with-secrets projects --refresh` or `with-secrets auth status --verify --refresh`) to discard the cached JWT immediately instead of waiting for it to expire.
- **Revoking a machine**: Run `with-secrets auth clear --profile <name>` locally and revoke the machine's access token in Bitwarden Secrets Manager.
