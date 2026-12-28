"""Unit and smoke tests for the Bitwarden Secrets (with-secrets) wrapper.

Runs completely offline with mocked OS keyring tools and fake bws binaries;
never reads or modifies real user credentials.
"""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "bws-secrets" / "scripts" / "with-secrets"


def load_module():
    loader = importlib.machinery.SourceFileLoader("with_secrets", str(SCRIPT))
    spec = importlib.util.spec_from_loader("with_secrets", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


ws = load_module()

SAMPLE_TOKEN = "0.11111111-2222-3333-4444-555555555555.fakeSecretPart:ZmFrZUtleQ=="
PROJECT_UUID_A = "aaaaaaaa-1111-2222-3333-444444444444"
PROJECT_UUID_B = "bbbbbbbb-1111-2222-3333-444444444444"
SAMPLE_PROJECTS = [
    {"id": PROJECT_UUID_B, "name": "staging"},
    {"id": PROJECT_UUID_A, "name": "dev-app"},
]


def completed(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class ParseAndValidationTests(unittest.TestCase):
    def test_parse_run_preserves_flags_and_inner_double_dash(self):
        args = ws.parse_args(
            [
                "run",
                "--profile",
                "ci-bot",
                "--project",
                "dev-app",
                "--no-inherit-env",
                "--",
                "cargo",
                "test",
                "-p",
                "api",
                "--",
                "--nocapture",
            ]
        )
        self.assertEqual(args.subcommand, "run")
        self.assertEqual(args.profile, "ci-bot")
        self.assertEqual(args.project, "dev-app")
        self.assertTrue(args.no_inherit_env)
        self.assertEqual(args.command, ["cargo", "test", "-p", "api", "--", "--nocapture"])

    def test_parse_default_profile_and_env_override(self):
        with patch.dict(os.environ, {}, clear=True):
            args = ws.parse_args(["auth", "status"])
            self.assertEqual(args.profile, "agents")
        with patch.dict(os.environ, {"WITH_SECRETS_PROFILE": "ops"}, clear=True):
            args = ws.parse_args(["doctor", "--verify", "--json"])
            self.assertEqual(args.profile, "ops")
            self.assertTrue(args.verify)
            self.assertTrue(args.json)

    def test_rejects_malformed_or_repeated_cli_args(self):
        bad_invocations = [
            ["run", "--project", "dev-app"],
            ["run", "--project", "dev-app", "--"],
            ["run", "--project", "a", "--project", "b", "--", "echo", "hi"],
            ["run", "--profile", "a", "--profile", "b", "--", "echo", "hi"],
            ["run", "--project=--bad", "--", "echo", "hi"],
            ["run", "extra", "--", "echo", "hi"],
            ["auth", "status", "--ver"],
        ]
        for argv in bad_invocations:
            with (
                self.subTest(argv=argv),
                self.assertRaises(SystemExit),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                ws.parse_args(argv)

    def test_profile_and_token_validation(self):
        for ok in ("agents", "dev.1", "prod_deploy-2"):
            self.assertEqual(ws.validate_profile(ok), ok)
        for bad in ("", "-flag", "bad space", 'quote"name', "a/b", "x" * 65):
            with self.subTest(profile=bad), self.assertRaises(ValueError):
                ws.validate_profile(bad)

        self.assertEqual(ws.validate_token(f"  {SAMPLE_TOKEN}\n"), SAMPLE_TOKEN)
        for bad_tok in ("", "   \n", "has space", "line1\nline2", "null\x00byte"):
            with self.subTest(token=bad_tok), self.assertRaises(ValueError):
                ws.validate_token(bad_tok)


class KeyringBackendTests(unittest.TestCase):
    def test_linux_secret_tool_never_passes_token_in_argv(self):
        backend = ws.LinuxSecretToolBackend(tool_path="/usr/bin/secret-tool")
        with patch.object(ws.subprocess, "run", return_value=completed(0)) as mock_run:
            backend.set("agents", SAMPLE_TOKEN)
        argv = mock_run.call_args.args[0]
        self.assertEqual(
            argv,
            [
                "/usr/bin/secret-tool",
                "store",
                "--label",
                "Bitwarden Secrets Manager (agents)",
                "service",
                "bws",
                "account",
                "agents",
            ],
        )
        self.assertNotIn(SAMPLE_TOKEN, " ".join(argv))
        self.assertEqual(mock_run.call_args.kwargs["input"], SAMPLE_TOKEN)

    def test_linux_secret_tool_exists_lookup_and_errors(self):
        backend = ws.LinuxSecretToolBackend(tool_path="/usr/bin/secret-tool")
        with patch.object(ws.subprocess, "run", return_value=completed(0, stdout="")):
            self.assertFalse(backend.exists("agents"))
        with patch.object(
            ws.subprocess, "run", return_value=completed(0, stdout="[/org/freedesktop/secrets/1]\n")
        ):
            self.assertTrue(backend.exists("agents"))
        with patch.object(
            ws.subprocess, "run", return_value=completed(1, stderr="Cannot autolaunch D-Bus")
        ):
            with self.assertRaises(ws.KeyringError):
                backend.exists("agents")
        with patch.object(ws.subprocess, "run", return_value=completed(1, stderr="")):
            with self.assertRaises(ws.TokenNotFoundError):
                backend.get("agents")
        with patch.object(
            ws.subprocess, "run", return_value=completed(1, stderr=f"boom {SAMPLE_TOKEN}")
        ):
            with self.assertRaises(ws.KeyringError) as ctx:
                backend.set("agents", SAMPLE_TOKEN)
            self.assertNotIn(SAMPLE_TOKEN, str(ctx.exception))
            self.assertIn("[REDACTED]", str(ctx.exception))

    def test_macos_security_uses_interactive_stdin_and_catches_zero_exit_errors(self):
        backend = ws.MacOSSecurityBackend(tool_path="/usr/bin/security")
        with patch.object(ws.subprocess, "run", return_value=completed(0)) as mock_run:
            backend.set("agents", SAMPLE_TOKEN)
        argv = mock_run.call_args.args[0]
        stdin_text = mock_run.call_args.kwargs["input"]
        self.assertEqual(argv, ["/usr/bin/security", "-i"])
        self.assertNotIn(SAMPLE_TOKEN, " ".join(argv))
        self.assertIn("add-generic-password -U", stdin_text)
        self.assertIn('-s "bws"', stdin_text)
        self.assertIn('-a "agents"', stdin_text)
        self.assertIn(f'-w "{SAMPLE_TOKEN}"', stdin_text)

        # macOS `security -i` can exit 0 while printing `security: ...` on failure.
        with patch.object(
            ws.subprocess,
            "run",
            return_value=completed(0, stderr=f"security: SecKeychainAddGenericPassword: {SAMPLE_TOKEN}"),
        ):
            with self.assertRaises(ws.KeyringError) as ctx:
                backend.set("agents", SAMPLE_TOKEN)
            self.assertNotIn(SAMPLE_TOKEN, str(ctx.exception))
            self.assertIn("[REDACTED]", str(ctx.exception))

    def test_macos_exists_get_and_clear(self):
        backend = ws.MacOSSecurityBackend(tool_path="/usr/bin/security")
        with patch.object(ws.subprocess, "run", return_value=completed(0)) as mock_run:
            self.assertTrue(backend.exists("agents"))
        # Existence check must omit -w so password bytes are not read.
        self.assertNotIn("-w", mock_run.call_args.args[0])

        with patch.object(ws.subprocess, "run", return_value=completed(44)):
            self.assertFalse(backend.exists("agents"))
            with self.assertRaises(ws.TokenNotFoundError):
                backend.get("agents")
            self.assertFalse(backend.clear("agents"))

        with patch.object(ws.subprocess, "run", return_value=completed(0, stdout=f"{SAMPLE_TOKEN}\n")):
            self.assertEqual(backend.get("agents"), SAMPLE_TOKEN)

        with patch.object(ws.subprocess, "run", return_value=completed(0)):
            self.assertTrue(backend.clear("agents"))


class ProjectResolutionTests(unittest.TestCase):
    def test_uuid_resolves_without_api_call(self):
        with patch.object(ws, "list_projects") as mock_list:
            pid, name = ws.resolve_project(PROJECT_UUID_A.upper(), "/bin/bws", SAMPLE_TOKEN)
        self.assertEqual(pid, PROJECT_UUID_A)
        self.assertIsNone(name)
        mock_list.assert_not_called()

    def test_exact_name_resolves_and_handles_missing_or_ambiguous(self):
        with patch.object(ws, "list_projects", return_value=SAMPLE_PROJECTS):
            pid, name = ws.resolve_project("dev-app", "/bin/bws", SAMPLE_TOKEN)
            self.assertEqual((pid, name), (PROJECT_UUID_A, "dev-app"))

            with self.assertRaisesRegex(ws.SecretsError, "not found.*dev-app"):
                ws.resolve_project("unknown", "/bin/bws", SAMPLE_TOKEN)

        dups = [
            {"id": PROJECT_UUID_A, "name": "shared"},
            {"id": PROJECT_UUID_B, "name": "shared"},
        ]
        with patch.object(ws, "list_projects", return_value=dups):
            with self.assertRaisesRegex(ws.SecretsError, "Multiple projects"):
                ws.resolve_project("shared", "/bin/bws", SAMPLE_TOKEN)

    def test_find_project_file_walks_up_and_stops_at_git_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".bws-project").write_text("outer-project\n", encoding="utf-8")
            repo = root / "repo"
            nested = repo / "a" / "b"
            nested.mkdir(parents=True)
            (repo / ".git").mkdir()

            # Should stop at repo/.git and NOT climb to outer-project.
            val, found = ws.find_project_file(nested)
            self.assertIsNone(val)
            self.assertIsNone(found)

            # Once repo/.bws-project exists, nested finds it ignoring comments/blanks.
            (repo / ".bws-project").write_text(
                f"# repo scope\n\n  {PROJECT_UUID_A}  \n", encoding="utf-8"
            )
            val, found = ws.find_project_file(nested)
            self.assertEqual(val, PROJECT_UUID_A)
            self.assertEqual(found, repo / ".bws-project")

            # Multiple lines fail closed.
            (repo / ".bws-project").write_text("one\ntwo\n", encoding="utf-8")
            with self.assertRaises(ws.SecretsError):
                ws.find_project_file(nested)


class CommandExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env_patch = patch.dict(
            os.environ, {"BWS_CONFIG_FILE": str(Path(tmp.name) / "bws" / "config")}, clear=False
        )
        env_patch.start()
        self.addCleanup(env_patch.stop)
        if os.name == "posix":
            orig_umask = os.umask(0o022)
            os.umask(orig_umask)
            self.addCleanup(os.umask, orig_umask)

    def test_build_bws_run_argv_quotes_metacharacters_safely(self):
        cmd = ["python3", "-c", 'print("hi $(whoami) ; $SECRET")']
        argv = ws.build_bws_run_argv("/bin/bws", cmd, project_id=PROJECT_UUID_A, no_inherit_env=True)
        self.assertEqual(
            argv[:6],
            ["/bin/bws", "run", "--project-id", PROJECT_UUID_A, "--no-inherit-env", "--"],
        )
        self.assertTrue(argv[6].startswith("exec "))
        self.assertIn("$(whoami)", argv[6])

    def test_run_uses_env_for_token_and_respects_project_precedence(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            (repo / ".git").mkdir()
            (repo / ".bws-project").write_text(PROJECT_UUID_B + "\n", encoding="utf-8")
            with (
                patch.object(ws, "find_bws", return_value="/bin/bws"),
                patch.object(ws, "get_keyring_backend", return_value=fake_backend),
                patch.object(ws, "launch", return_value=0) as mock_launch,
                patch.object(ws.Path, "cwd", return_value=repo),
                patch.dict(os.environ, {}, clear=True),
            ):
                rc = ws.main(["run", "--", "echo", "hello world"])
                self.assertEqual(rc, 0)
                argv = mock_launch.call_args.args[0]
                env = mock_launch.call_args.kwargs["env"]
                self.assertIn(PROJECT_UUID_B, argv)
                self.assertNotIn(SAMPLE_TOKEN, " ".join(argv))
                self.assertEqual(env["BWS_ACCESS_TOKEN"], SAMPLE_TOKEN)
                self.assertNotIn("BWS_ACCESS_TOKEN", os.environ)

            # BWS_PROJECT overrides .bws-project.
            with (
                patch.object(ws, "find_bws", return_value="/bin/bws"),
                patch.object(ws, "get_keyring_backend", return_value=fake_backend),
                patch.object(ws, "launch", return_value=0) as mock_launch,
                patch.object(ws.Path, "cwd", return_value=repo),
                patch.dict(os.environ, {"BWS_PROJECT": PROJECT_UUID_A}, clear=True),
            ):
                ws.main(["run", "--", "echo", "hi"])
                self.assertIn(PROJECT_UUID_A, mock_launch.call_args.args[0])

    def test_auth_status_and_verify_never_leak_token(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.name = "secret-tool"
        fake_backend.tool = "/usr/bin/secret-tool"
        fake_backend.exists.return_value = True
        fake_backend.get.return_value = SAMPLE_TOKEN

        out = io.StringIO()
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "bws_version", return_value="bws 2.1.0"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws, "list_projects", return_value=SAMPLE_PROJECTS),
            patch.object(ws, "find_project_file", return_value=(None, None)),
            contextlib.redirect_stdout(out),
        ):
            rc = ws.main(["auth", "status", "--verify", "--json"])
        self.assertEqual(rc, 0)
        text = out.getvalue()
        self.assertNotIn(SAMPLE_TOKEN, text)
        payload = json.loads(text)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["verify"]["ok"])
        self.assertEqual(len(payload["verify"]["projects"]), 2)

    def test_auth_status_missing_token_returns_nonzero(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.name = "secret-tool"
        fake_backend.tool = "/usr/bin/secret-tool"
        fake_backend.exists.return_value = False

        out = io.StringIO()
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "bws_version", return_value="bws 2.1.0"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws, "find_project_file", return_value=(None, None)),
            contextlib.redirect_stdout(out),
        ):
            rc = ws.main(["auth", "status"])
        self.assertEqual(rc, 1)
        self.assertIn("token: missing", out.getvalue())

    def test_list_projects_redacts_token_on_error(self):
        with patch.object(
            ws.subprocess,
            "run",
            return_value=completed(1, stderr=f"auth error with {SAMPLE_TOKEN}"),
        ):
            with self.assertRaises(ws.SecretsError) as ctx:
                ws.list_projects("/bin/bws", SAMPLE_TOKEN)
        self.assertNotIn(SAMPLE_TOKEN, str(ctx.exception))
        self.assertIn("[REDACTED]", str(ctx.exception))

    def test_auth_set_clear_and_projects_commands(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.name = "secret-tool"
        fake_backend.clear.return_value = True
        fake_backend.get.return_value = SAMPLE_TOKEN

        out = io.StringIO()
        with (
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws, "read_token_input", return_value=SAMPLE_TOKEN),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(ws.main(["auth", "set", "--profile", "work"]), 0)
        fake_backend.set.assert_called_once_with("work", SAMPLE_TOKEN)
        self.assertNotIn(SAMPLE_TOKEN, out.getvalue())

        out = io.StringIO()
        with (
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(ws.main(["auth", "clear", "--profile", "work"]), 0)
        fake_backend.clear.assert_called_once_with("work")
        self.assertIn("Removed access token", out.getvalue())

        out = io.StringIO()
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws, "list_projects", return_value=SAMPLE_PROJECTS),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(ws.main(["projects"]), 0)
        self.assertIn(f"{PROJECT_UUID_A}\tdev-app", out.getvalue())
        self.assertNotIn(SAMPLE_TOKEN, out.getvalue())

    def test_unsupported_os_fails_closed(self):
        with self.assertRaises(ws.KeyringError):
            ws.get_keyring_backend(system="Plan9")

    def test_launch_uses_execve_on_posix(self):
        argv = ["/bin/bws", "run", "--", "exec true"]
        env = {"BWS_ACCESS_TOKEN": SAMPLE_TOKEN}
        with (
            patch.object(ws.os, "name", "posix"),
            patch.object(ws.os, "execve", side_effect=SystemExit) as mock_execve,
        ):
            with self.assertRaises(SystemExit):
                ws.launch(argv, env=env)
        mock_execve.assert_called_once_with("/bin/bws", argv, env)

    @unittest.skipUnless(os.name == "posix", "POSIX executable smoke test")
    def test_end_to_end_smoke_with_fake_bws_strips_access_token_in_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_bws = tmp_path / "bws"
            # Mimics real bws 2.1.0 `run`: verifies BWS_ACCESS_TOKEN came via env (not argv),
            # removes BWS_ACCESS_TOKEN, injects a secret, and executes `sh -c <command>`.
            fake_bws.write_text(
                "#!/usr/bin/env python3\n"
                "import os, subprocess, sys\n"
                "if sys.argv[1:] == ['--version']:\n"
                "    print('bws 2.1.0')\n"
                "    sys.exit(0)\n"
                "assert os.environ.get('BWS_ACCESS_TOKEN') == " + repr(SAMPLE_TOKEN) + "\n"
                "assert " + repr(SAMPLE_TOKEN) + " not in ' '.join(sys.argv)\n"
                "if sys.argv[1:3] == ['project', 'list']:\n"
                "    print('[{\"id\": \"" + PROJECT_UUID_A + "\", \"name\": \"demo\"}]')\n"
                "    sys.exit(0)\n"
                "if sys.argv[1] == 'run':\n"
                "    idx = sys.argv.index('--')\n"
                "    shell_cmd = ' '.join(sys.argv[idx + 1:])\n"
                "    child_env = dict(os.environ)\n"
                "    child_env.pop('BWS_ACCESS_TOKEN', None)\n"
                "    child_env['DEMO_SECRET'] = 'injected-ok'\n"
                "    sys.exit(subprocess.run(['/bin/sh', '-c', shell_cmd], env=child_env).returncode)\n"
                "sys.exit(2)\n",
                encoding="utf-8",
            )
            fake_bws.chmod(fake_bws.stat().st_mode | stat.S_IXUSR)

            fake_backend = unittest.mock.MagicMock()
            fake_backend.get.return_value = SAMPLE_TOKEN

            # Invoke build_bws_run_argv + subprocess against fake_bws directly to verify sh -c quoting.
            bws_argv = ws.build_bws_run_argv(
                str(fake_bws),
                [
                    sys.executable,
                    "-c",
                    "import os, sys; assert 'BWS_ACCESS_TOKEN' not in os.environ; "
                    "assert os.environ['DEMO_SECRET'] == 'injected-ok'; "
                    "assert sys.argv[1] == 'a b $(nope) ; |'; print('smoke-passed')",
                    "a b $(nope) ; |",
                ],
                project_id=PROJECT_UUID_A,
            )
            res = subprocess.run(
                bws_argv,
                env=ws.bws_env_with_token(SAMPLE_TOKEN),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.strip(), "smoke-passed")


SECRET_UUID_1 = "11111111-aaaa-bbbb-cccc-111111111111"
SECRET_UUID_2 = "22222222-aaaa-bbbb-cccc-222222222222"
SECRET_UUID_3 = "33333333-aaaa-bbbb-cccc-333333333333"
ORG_UUID = "99999999-aaaa-bbbb-cccc-999999999999"

SAMPLE_SECRETS = [
    {
        "id": SECRET_UUID_1,
        "organizationId": ORG_UUID,
        "key": "API_TOKEN",
        "value": "super-secret-value-alpha-999",
        "creationDate": "2026-01-01T00:00:00Z",
        "revisionDate": "2026-01-02T00:00:00Z",
        "projectId": PROJECT_UUID_A,
        "note": "Account ID: acct_public_123\nBucket: media-assets",
    },
    {
        "id": SECRET_UUID_2,
        "organizationId": ORG_UUID,
        "key": "DB_PASSWORD",
        "value": "super-secret-db-pass-888",
        "creationDate": "2026-01-01T00:00:00Z",
        "revisionDate": "2026-01-03T00:00:00Z",
        "projectId": PROJECT_UUID_A,
        "note": "",
    },
    {
        "id": SECRET_UUID_3,
        "organizationId": ORG_UUID,
        "key": "API_TOKEN",
        "value": "super-secret-value-staging-777",
        "creationDate": "2026-01-01T00:00:00Z",
        "revisionDate": "2026-01-04T00:00:00Z",
        "projectId": PROJECT_UUID_B,
        "note": "Staging unrelated note should never leak",
    },
]


class SecretMetadataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg_file = str(Path(tmp.name) / "bws" / "config")
        env_patch = patch.dict(os.environ, {"BWS_CONFIG_FILE": self.cfg_file}, clear=False)
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_parse_keys_inspect_and_refresh_flags(self):
        args = ws.parse_args(["keys", "--project", "dev-app", "--refresh", "--json"])
        self.assertEqual(args.subcommand, "keys")
        self.assertEqual(args.project, "dev-app")
        self.assertTrue(args.refresh)
        self.assertTrue(args.json)

        args = ws.parse_args(["keys", "--all-projects"])
        self.assertTrue(args.all_projects)

        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            ws.parse_args(["keys", "--project", "dev-app", "--all-projects"])

        args = ws.parse_args(["inspect", "API_TOKEN", "--project", "dev-app", "--refresh", "--json"])
        self.assertEqual(args.subcommand, "inspect")
        self.assertEqual(args.target, "API_TOKEN")
        self.assertEqual(args.project, "dev-app")
        self.assertTrue(args.refresh)
        self.assertTrue(args.json)

        for cmd in (
            ["auth", "status", "--refresh"],
            ["doctor", "--refresh"],
            ["projects", "--refresh"],
            ["run", "--refresh", "--", "true"],
        ):
            parsed = ws.parse_args(cmd)
            self.assertTrue(parsed.refresh)

    def test_keys_never_outputs_values_or_note_text(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN
        raw_json = json.dumps(SAMPLE_SECRETS[:2])

        for extra_flags in ([], ["--json"]):
            out = io.StringIO()
            with (
                patch.object(ws, "find_bws", return_value="/bin/bws"),
                patch.object(ws, "get_keyring_backend", return_value=fake_backend),
                patch.object(ws.subprocess, "run", return_value=completed(0, stdout=raw_json)) as mock_run,
                contextlib.redirect_stdout(out),
            ):
                rc = ws.main(["keys", "--project", PROJECT_UUID_A, *extra_flags])
            self.assertEqual(rc, 0)
            argv = mock_run.call_args.args[0]
            self.assertEqual(
                argv, ["/bin/bws", "secret", "list", "--output", "json", "--color", "no", PROJECT_UUID_A]
            )
            rendered = out.getvalue()
            # Neither secret values nor note contents may ever appear.
            self.assertNotIn("super-secret-value-alpha-999", rendered)
            self.assertNotIn("super-secret-db-pass-888", rendered)
            self.assertNotIn("acct_public_123", rendered)
            self.assertNotIn("media-assets", rendered)
            self.assertNotIn(SAMPLE_TOKEN, rendered)
            if "--json" in extra_flags:
                parsed = json.loads(rendered)
                self.assertEqual(
                    parsed,
                    [
                        {
                            "key": "API_TOKEN",
                            "id": SECRET_UUID_1,
                            "projectId": PROJECT_UUID_A,
                            "hasNote": True,
                        },
                        {
                            "key": "DB_PASSWORD",
                            "id": SECRET_UUID_2,
                            "projectId": PROJECT_UUID_A,
                            "hasNote": False,
                        },
                    ],
                )
            else:
                self.assertIn(f"API_TOKEN\t{PROJECT_UUID_A}\t{SECRET_UUID_1}\t[note]", rendered)
                self.assertIn(f"DB_PASSWORD\t{PROJECT_UUID_A}\t{SECRET_UUID_2}\n", rendered)

    def test_keys_all_projects_ignores_project_file(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws, "find_project_file", return_value=(PROJECT_UUID_A, Path(".bws-project"))),
            patch.object(ws.subprocess, "run", return_value=completed(0, stdout="[]")) as mock_run,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            ws.main(["keys", "--all-projects"])
        self.assertEqual(
            mock_run.call_args.args[0],
            ["/bin/bws", "secret", "list", "--output", "json", "--color", "no"],
        )

    def test_inspect_by_key_returns_note_and_never_value(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN
        raw_json = json.dumps(SAMPLE_SECRETS[:2])

        for extra_flags in ([], ["--json"]):
            out = io.StringIO()
            with (
                patch.object(ws, "find_bws", return_value="/bin/bws"),
                patch.object(ws, "get_keyring_backend", return_value=fake_backend),
                patch.object(ws.subprocess, "run", return_value=completed(0, stdout=raw_json)),
                contextlib.redirect_stdout(out),
            ):
                rc = ws.main(["inspect", "API_TOKEN", "--project", PROJECT_UUID_A, *extra_flags])
            self.assertEqual(rc, 0)
            rendered = out.getvalue()
            self.assertNotIn("super-secret-value-alpha-999", rendered)
            self.assertNotIn("super-secret-db-pass-888", rendered)
            self.assertNotIn(str(len("super-secret-value-alpha-999")), rendered)
            self.assertIn("acct_public_123", rendered)
            self.assertIn("media-assets", rendered)
            if "--json" in extra_flags:
                parsed = json.loads(rendered)
                self.assertEqual(
                    set(parsed.keys()),
                    {
                        "key",
                        "id",
                        "projectId",
                        "organizationId",
                        "creationDate",
                        "revisionDate",
                        "hasValue",
                        "note",
                    },
                )
                self.assertTrue(parsed["hasValue"])
                self.assertNotIn("value", parsed)

    def test_inspect_by_uuid_uses_secret_get_and_enforces_project_scope(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN
        single_json = json.dumps(SAMPLE_SECRETS[0])

        out = io.StringIO()
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws.subprocess, "run", return_value=completed(0, stdout=single_json)) as mock_run,
            patch.object(ws, "find_project_file", return_value=(None, None)),
            contextlib.redirect_stdout(out),
        ):
            rc = ws.main(["inspect", SECRET_UUID_1.upper(), "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(
            mock_run.call_args.args[0],
            ["/bin/bws", "secret", "get", "--output", "json", "--color", "no", SECRET_UUID_1],
        )
        self.assertNotIn("super-secret-value-alpha-999", out.getvalue())

        # Mismatched --project must fail closed.
        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws.subprocess, "run", return_value=completed(0, stdout=single_json)),
            self.assertRaisesRegex(ws.SecretsError, "does not belong to project"),
        ):
            ws.main(["inspect", SECRET_UUID_1, "--project", PROJECT_UUID_B])

    def test_inspect_duplicate_key_and_missing_key_fail_without_leaking_notes_or_values(self):
        fake_backend = unittest.mock.MagicMock()
        fake_backend.get.return_value = SAMPLE_TOKEN
        all_json = json.dumps(SAMPLE_SECRETS)

        with (
            patch.object(ws, "find_bws", return_value="/bin/bws"),
            patch.object(ws, "get_keyring_backend", return_value=fake_backend),
            patch.object(ws.subprocess, "run", return_value=completed(0, stdout=all_json)),
            patch.object(ws, "find_project_file", return_value=(None, None)),
        ):
            with self.assertRaises(ws.SecretsError) as ctx:
                ws.main(["inspect", "API_TOKEN"])
            err = str(ctx.exception)
            self.assertIn("Multiple secrets share the key", err)
            self.assertIn(PROJECT_UUID_A, err)
            self.assertIn(PROJECT_UUID_B, err)
            self.assertNotIn("acct_public_123", err)
            self.assertNotIn("Staging unrelated note", err)
            self.assertNotIn("super-secret-value", err)

            with self.assertRaisesRegex(ws.SecretsError, "not found"):
                ws.main(["inspect", "NONEXISTENT_KEY"])


class StateHardeningTests(unittest.TestCase):
    def test_clear_bws_state_unlinks_regular_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "bws"
            state_dir = cfg_dir / "state"
            state_dir.mkdir(parents=True)
            jwt_file = state_dir / "cached-jwt"
            jwt_file.write_text("jwt-data", encoding="utf-8")
            subdir = state_dir / "keep-dir"
            subdir.mkdir()

            outside = Path(tmp) / "outside-file"
            outside.write_text("keep-me", encoding="utf-8")
            link = state_dir / "symlink-jwt"
            created_link = False
            try:
                link.symlink_to(outside)
                created_link = True
            except OSError:
                pass

            removed = ws.clear_bws_state(config_dir=cfg_dir)
            self.assertEqual(removed, 1)
            self.assertFalse(jwt_file.exists())
            self.assertTrue(subdir.is_dir())
            self.assertTrue(outside.is_file())
            if created_link:
                self.assertTrue(link.is_symlink())

    @unittest.skipUnless(os.name == "posix", "POSIX file mode hardening")
    def test_harden_bws_state_tightens_dirs_and_files_and_skips_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "bws"
            state_dir = cfg_dir / "state"
            state_dir.mkdir(parents=True)
            jwt_file = state_dir / "jwt-token"
            jwt_file.write_text("cached", encoding="utf-8")
            outside = Path(tmp) / "outside"
            outside.write_text("untouched", encoding="utf-8")
            outside.chmod(0o644)
            (state_dir / "bad-link").symlink_to(outside)

            os.chmod(cfg_dir, 0o775)
            os.chmod(state_dir, 0o775)
            os.chmod(jwt_file, 0o664)

            ws.harden_bws_state(config_dir=cfg_dir)

            self.assertEqual(stat.S_IMODE(cfg_dir.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(state_dir.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(jwt_file.stat().st_mode), 0o600)
            # Symlink target outside state/ must not be modified.
            self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o644)

    def test_harden_bws_state_is_noop_on_non_posix(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "bws"
            with patch.object(ws.os, "name", "nt"):
                ws.harden_bws_state(config_dir=cfg_dir)
            self.assertFalse(cfg_dir.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX umask and chmod enforcement")
    def test_run_bws_json_enforces_umask_0077_and_hardens_new_state_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "bws"
            cfg_file = cfg_dir / "config"
            state_file = cfg_dir / "state" / "new-jwt"

            def fake_run(argv, **kwargs):
                # Verify process umask while bws runs is 0077.
                current_umask = os.umask(0o077)
                os.umask(current_umask)
                self.assertEqual(current_umask, 0o077)
                state_file.parent.mkdir(parents=True, exist_ok=True)
                state_file.write_text("jwt", encoding="utf-8")
                os.chmod(state_file, 0o644)
                return completed(0, stdout="[]")

            prev_umask = os.umask(0o022)
            try:
                with (
                    patch.dict(os.environ, {"BWS_CONFIG_FILE": str(cfg_file)}, clear=False),
                    patch.object(ws.subprocess, "run", side_effect=fake_run),
                ):
                    data = ws.run_bws_json(["/bin/bws", "project", "list"], SAMPLE_TOKEN)
                self.assertEqual(data, [])
                self.assertEqual(stat.S_IMODE(state_file.stat().st_mode), 0o600)
                restored_umask = os.umask(prev_umask)
                self.assertEqual(restored_umask, 0o022)
            finally:
                os.umask(prev_umask)

    def test_refresh_flag_clears_state_before_bws_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "bws"
            state_dir = cfg_dir / "state"
            state_dir.mkdir(parents=True)
            stale = state_dir / "stale-jwt"
            stale.write_text("old", encoding="utf-8")

            fake_backend = unittest.mock.MagicMock()
            fake_backend.get.return_value = SAMPLE_TOKEN

            def assert_cleared_before_bws(*args, **kwargs):
                self.assertFalse(stale.exists())
                return completed(0, stdout="[]")

            with (
                patch.dict(os.environ, {"BWS_CONFIG_FILE": str(cfg_dir / "config")}, clear=False),
                patch.object(ws, "find_bws", return_value="/bin/bws"),
                patch.object(ws, "get_keyring_backend", return_value=fake_backend),
                patch.object(ws.subprocess, "run", side_effect=assert_cleared_before_bws),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(ws.main(["projects", "--refresh"]), 0)


if __name__ == "__main__":
    unittest.main()
