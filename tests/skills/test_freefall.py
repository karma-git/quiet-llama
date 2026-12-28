"""Behavior checks for the Freefall helper. No desktop, network or installed client required."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "freefall" / "scripts"))
import freefall_skill as skill

LINUX = {
    "freefall": "/bin/freefall",
    "freefall-linux": "/bin/freefall-linux",
    "freefall-drive": "/bin/freefall-drive",
    "freefall-talk": "/bin/freefall-talk",
}
TASK = 'Type "test ✓" without sending. $(echo nope) ; & | $HOME'
RUN = ["run", "--text", TASK]


class Requests(unittest.TestCase):
    def command(self, *extra, system="Linux", tools=None):
        args = skill.parse_args([*RUN, *extra])
        return skill.run_command(args, system, LINUX if tools is None else tools)

    def test_default_is_dry_run(self):
        self.assertEqual(self.command(), [LINUX["freefall-linux"], "--mode", "dry-run", "--text", TASK])

    def test_guide_private(self):
        self.assertEqual(
            self.command("--mode", "guide", "--private", "pid:123", "--seconds", "55", "--port", "9876"),
            [
                LINUX["freefall-linux"],
                "--mode",
                "guide",
                "--brain",
                "ws://127.0.0.1:9876/v1/session",
                "--private",
                "pid:123",
                "--seconds",
                "55",
                "--text",
                TASK,
            ],
        )

    def test_background_requires_target_and_authorization(self):
        for extra in ([], ["--allow-input"], ["--private", "app"], ["--preview"]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.command("--mode", "background", *extra)
        cmd = self.command("--mode", "background", "--private", "Text Editor", "--allow-input")
        self.assertEqual(cmd[-4:], ["--private", "Text Editor", "--text", TASK])

    def test_drive_wrapper_is_explicit_and_never_weakens_scope(self):
        flags = ["--mode", "drive", "--allow-input"]
        direct = self.command(*flags, "--private", "pid:123", "--vicinae")
        self.assertEqual(direct[0], LINUX["freefall-linux"])
        self.assertIn("ws://127.0.0.1:18765/v1/session", direct)
        self.assertNotIn("--yes", direct)
        self.assertIn("--private", direct)
        wrapper = [*flags, "--accept-wrapper-sharing"]
        self.assertEqual(self.command(*wrapper), [LINUX["freefall-drive"], TASK])
        for extra in (["--private", "app"], ["--port", "8765"], ["--seconds", "90"], ["--vicinae"]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.command(*wrapper, *extra)
        with self.assertRaises(ValueError):
            self.command("--mode", "drive", "--accept-wrapper-sharing")

    def test_invalid_requests(self):
        for options in (
            ["--mode", "drive"],
            ["--accept-wrapper-sharing"],
            ["--mode", "guide", "--fake"],
            ["--private", "pid:0"],
            ["--private", "pid:-1"],
            ["--private", "pid:word"],
            ["--port", "0"],
            ["--port", "65536"],
            ["--seconds", "-1"],
            ["--mode", "drive", "--allow-input", "--fake"],
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.command(*options)

    def test_malformed_or_ambiguous_cli(self):
        for options in (
            ["--text", " "],
            ["--text=--drive"],
            ["--text", "hi", "--private=--max-width"],
            ["--text", "hi", "--text", "oops"],
            ["--text", "hi", "--private", "A", "--private", "B"],
            ["--text", "hi", "--mode", "guide", "--mode", "drive"],
            ["--text", "hi", "--yes"],
            ["--text", "hi", "--allow"],
            ["--text", "hi", "--brain", "ws://example.org"],
        ):
            with (
                self.subTest(options=options),
                self.assertRaises(SystemExit),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                skill.parse_args(["run", *options])

    def test_macos(self):
        self.assertEqual(self.command(system="Darwin"), ["/bin/freefall", "run", "--dry-run", "--text", TASK])
        self.assertEqual(
            self.command("--mode", "drive", "--allow-input", system="Darwin"),
            ["/bin/freefall", "run", "--live", "--text", TASK],
        )
        for options in (["--private", "app"], ["--mode", "guide"], ["--vicinae"], ["--fake"]):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.command(*options, system="Darwin")

    def test_windows(self):
        tools = {"freefall-windows.exe": r"C:\Program Files\Freefall\freefall-windows.exe"}
        self.assertEqual(
            self.command(
                "--mode", "background", "--private", "notepad", "--allow-input", system="Windows", tools=tools
            ),
            [tools["freefall-windows.exe"], "--mode", "background", "--private", "notepad", "--text", TASK],
        )
        for options in (["--mode", "drive", "--allow-input"], ["--private", "pid:123"], ["--vicinae"]):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.command(*options, system="Windows", tools=tools)

    def test_linux_appimage_vs_python(self):
        tools = {"freefall": "/bin/freefall"}
        with patch.object(skill, "help_text", return_value="run doctor serve"), self.assertRaises(ValueError):
            self.command(tools=tools)
        with patch.object(skill, "help_text", return_value="--mode --text --brain --private"):
            self.assertEqual(self.command(tools=tools)[0], "/bin/freefall")
            with self.assertRaises(ValueError):
                self.command("--vicinae", tools=tools)

    def test_no_client_or_unsupported_system(self):
        with self.assertRaises(ValueError):
            self.command(tools={})
        with self.assertRaises(ValueError):
            self.command(system="Other")


class Execution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for obj, attr, result in (
            (skill.platform, "system", "Linux"),
            (skill, "installed", LINUX),
            (skill.Path, "home", self.home),
        ):
            mock = patch.object(obj, attr, return_value=result)
            mock.start()
            self.addCleanup(mock.stop)
        process = patch.object(skill, "launch", return_value=3)
        self.run_client = process.start()
        self.addCleanup(process.stop)

    def test_detect_and_preview_are_local(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(skill.main(["detect"]), 0)
        self.assertEqual(json.loads(output.getvalue())["system"], "Linux")
        for mode in ("dry-run", "guide", "background", "drive"):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = skill.main([*RUN, "--preview", "--mode", mode, "--private", "Secret", "--vicinae"])
            self.assertEqual(status, 0)
            plan = json.loads(output.getvalue())["preview"]
            self.assertEqual(plan[-1], "<task>")
            self.assertNotIn("Secret", plan)
            self.assertNotIn(TASK, plan)
        self.run_client.assert_not_called()

    def test_doctor_checks_capability_without_ping(self):
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(skill, "help_text", return_value="doctor"),
        ):
            skill.main(["doctor"])
        self.run_client.assert_called_once_with(["/bin/freefall", "doctor"], env=None)

    def test_stop_does_not_start_a_task(self):
        skill.main(["stop"])
        self.run_client.assert_called_once_with(["/bin/freefall-linux", "stop"], env=None)
        with patch.object(skill.platform, "system", return_value="Darwin"), self.assertRaises(ValueError):
            skill.main(["stop"])
        self.run_client.assert_called_once()

    def test_passthrough_argv_and_status(self):
        self.assertEqual(skill.main([*RUN, "--fake"]), 3)
        self.run_client.assert_called_once_with(
            ["/bin/freefall-linux", "--mode", "dry-run", "--fake", "--text", TASK], env=None
        )

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux file ownership and permissions")
    def test_owner_proof_is_explicit_and_bound_to_port(self):
        token = self.home / ".config/freefall/owner-token"
        token.parent.mkdir(parents=True, mode=0o700)
        token.write_text("a" * 64 + "\n")
        token.chmod(0o600)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(skill.main([*RUN, "--vicinae", "--port", "18768"]), 3)
            self.assertNotIn("FREEFALL_OWNER_TOKEN", os.environ)
        command = self.run_client.call_args.args[0]
        env = self.run_client.call_args.kwargs["env"]
        self.assertNotIn("a" * 64, str(command))
        self.assertEqual(env["FREEFALL_OWNER_TOKEN"], "a" * 64)
        self.assertEqual(env["FREEFALL_OWNER_BRAIN"], "ws://127.0.0.1:18768/v1/session")
        self.assertIn(env["FREEFALL_OWNER_BRAIN"], command)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux file ownership and permissions")
    def test_missing_bad_public_or_linked_token_fails_closed(self):
        token = self.home / ".config/freefall/owner-token"
        token.parent.mkdir(parents=True, mode=0o700)
        with self.assertRaises(FileNotFoundError):
            skill.main([*RUN, "--vicinae"])
        token.write_text("bad")
        token.chmod(0o600)
        with self.assertRaises(ValueError):
            skill.main([*RUN, "--vicinae"])
        token.write_text("a" * 64)
        token.chmod(0o644)
        with self.assertRaises(ValueError):
            skill.main([*RUN, "--vicinae"])
        token.chmod(0o600)
        target = token.rename(token.with_name("another"))
        token.symlink_to(target)
        with self.assertRaises(OSError):
            skill.main([*RUN, "--vicinae"])
        self.run_client.assert_not_called()


class Launch(unittest.TestCase):
    def test_posix_replaces_wrapper(self):
        argv = ["/bin/freefall-linux", "--text", TASK]
        with (
            patch.object(skill.os, "name", "posix"),
            patch.object(skill.os, "execve", side_effect=SystemExit) as execute,
        ):
            with self.assertRaises(SystemExit):
                skill.launch(argv, env={})
            execute.assert_called_once_with(argv[0], argv, {})

    def test_windows_uses_argv_and_propagates_exit(self):
        argv = [r"C:\Program Files\Freefall\freefall-windows.exe", "--text", TASK]
        with patch.object(skill.os, "name", "nt"), patch.object(skill.subprocess, "run") as run:
            run.return_value.returncode = 7
            self.assertEqual(skill.launch(argv, env=None), 7)
            run.assert_called_once_with(argv, env=None, check=False)


if __name__ == "__main__":
    unittest.main()
