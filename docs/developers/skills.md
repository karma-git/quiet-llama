# Developing Agent Skills

The [Freefall skill](../../skills/freefall/SKILL.md) contains the routing rules. Separate [platform guides](../../skills/freefall/references) keep client-specific commands out of the main prompt. The [Python helper](../../skills/freefall/scripts/freefall_skill.py) builds argument arrays and runs the selected client. It needs Python 3.9+ and the standard library.

## Change a route

1. Extend the relevant guide. Keep `SKILL.md` portable across hosts. Use the actual MCP schema supplied by the host.
2. Keep discovery and `--preview` free of screen capture, token reads and live input. Test the invocation with a fake executable. An unavailable private target must stay blocked.
3. Add a case to [test_freefall.py](../../tests/skills/test_freefall.py). Cover the success path, refusal and redaction. Avoid a dependency on a desktop or running Brain.

```sh
python3 -B -m unittest discover -s tests/skills -p 'test_freefall.py'
python3 skills/freefall/scripts/freefall_skill.py detect
```

The [CI matrix](../../.github/workflows/skills-freefall.yml) runs on Linux, macOS and Windows. Passing unit tests validates command construction. A live check also needs the correct client, an authorized desktop and an available stop control.

## Bitwarden Secrets skill

The [Bitwarden Secrets skill](../../skills/bws-secrets/SKILL.md) pairs value-blind agent rules with the Python 3.9+ stdlib [`with-secrets`](../../skills/bws-secrets/scripts/with-secrets) wrapper. Keep all keyring and `bws` tests offline with mocked subprocesses and never touch real user credentials.

```sh
python3 -B -m unittest discover -s tests/skills -p 'test_bws_secrets.py'
python3 skills/bws-secrets/scripts/with-secrets --help
```

Its [CI workflow](../../.github/workflows/skills-bws-secrets.yml) runs the offline test suite on Linux, macOS and Windows.

For another skill, put `SKILL.md` under `skills/<name>/`, keep resources relative to the skill and add a focused test and workflow. Document which actions can share data or change the desktop.

[Install Freefall](../users/freefall.md) · [Install Bitwarden Secrets](../users/bws-secrets.md) · [MCP guide](../../skills/freefall/references/mcp.md)
