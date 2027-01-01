"""Offline Linux tests. PATH contains only Python and fixture commands."""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "skills/audio-recorder/scripts/recorder.py"


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux audio helper")
class AudioRecorder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "quiet-llama/audio-recorder"
        self.env = {"HOME": temp.name, "XDG_DATA_HOME": temp.name, "PATH": temp.name}
        (self.root / "python3").symlink_to(sys.executable)
        for tool in ("pactl", "parec"):
            self.install(tool)
        self.addCleanup(self.cleanup_session)

    def install(self, tool):
        path = self.root / tool
        shutil.copyfile(HERE / "fake_audio.py", path)
        path.chmod(0o700)

    def cleanup_session(self):
        for marker in self.store.glob(".*.live"):
            marker.unlink(missing_ok=True)
            self.wait_for_idle()

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, CLI, *args],
            check=False,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=12,
        )

    def ok(self, *args):
        result = self.invoke(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def error(self, *args):
        result = self.invoke(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def wait_for_idle(self):
        for _ in range(40):
            state = self.ok("status")
            if not state["session"]:
                return state
            time.sleep(0.05)
        self.fail("worker did not finalize")

    def record(self):
        self.ok("start")
        return self.ok("stop")

    def test_discovery_never_starts_or_accepts_missing_sources(self):
        data = self.ok("dashboard")
        self.assertEqual(
            [s["name"] for s in data["sources"]], ["default_mic", "usb_mic"]
        )
        self.assertEqual(data["default"], "default_mic")
        self.assertIsNone(data["session"])
        for name in ("", "absent", "unplugged", "output.monitor", "a; echo no"):
            self.assertIn("unavailable", self.error("start", "--source", name))
        self.assertFalse((self.root / "stream").exists())

    def test_start_reopen_wrong_stop_finalize_and_sort(self):
        active = self.ok("start", "--source", "usb_mic")["session"]
        self.assertEqual(active["source"]["name"], "usb_mic")
        self.assertEqual(self.ok("recent"), [])
        self.error("stop", "--id", "old-session")
        reopened = self.ok("dashboard")["session"]
        self.assertEqual(active["id"], reopened["id"])
        self.assertGreater(reopened["elapsed"], 0)
        first = self.ok("stop", "--id", active["id"])
        self.assertEqual(self.ok("recent"), [first])
        with wave.open(first["path"]) as wav:
            self.assertEqual(wav.getframerate(), 16000)
            self.assertEqual(wav.getnframes() / 16000, first["duration"])
            self.assertGreater(len(wav.readframes(1)), 0)
        self.assertEqual(stat.S_IMODE(self.store.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(Path(first["path"]).stat().st_mode), 0o600)
        second = self.record()
        self.assertEqual(self.ok("dashboard")["files"], [second, first])
        self.error("stop")

    def test_racing_starts_only_one_wins(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.invoke, ["start", "start"]))
        self.assertEqual(sorted(r.returncode for r in results), [0, 1])
        self.assertIn("already active", "".join(r.stderr for r in results))
        self.ok("stop")
        self.assertEqual(len(self.ok("recent")), 1)

    def test_stale_session_cannot_signal_unrelated_process(self):
        self.ok("status")
        session = {"id": "20260101T000000000000Z-" + "0" * 32, "pid": os.getpid()}
        (self.store / ".session.json").write_text(json.dumps({"session": session}))
        self.assertIsNone(self.ok("status")["session"])
        self.error("stop")
        self.record()

    def test_capture_failure_releases_lock(self):
        (self.root / "fail").touch()
        self.assertIn("disconnected", self.error("start"))
        self.assertEqual(self.ok("recent"), [])
        (self.root / "fail").unlink()
        self.record()

    def test_disconnect_finalizes_verified_audio(self):
        self.ok("start", "--source", "usb_mic")
        (self.root / "unplug").touch()
        self.assertIn("disconnected", self.wait_for_idle()["warning"])
        self.assertEqual(len(self.ok("recent")), 1)

    def test_reroute_at_start_fails_closed(self):
        (self.root / "reroute").touch()
        self.assertIn("rerouted", self.error("start"))
        self.assertEqual(self.ok("recent"), [])

    def test_missing_audio_tools_leave_recent_accessible(self):
        file = self.record()
        (self.root / "parec").unlink()
        self.assertIn("pulseaudio-utils", self.error("start"))
        (self.root / "pactl").unlink()
        data = self.ok("dashboard")
        self.assertIn("pactl", data["inputError"])
        self.assertEqual(data["files"], [file])

    def test_missing_whisper_and_local_stub(self):
        file = self.record()
        self.assertIn("whisper.cpp", self.error("transcribe", file["id"]))
        self.install("whisper-cli")
        self.assertIn("WHISPER_MODEL", self.error("transcribe", file["id"]))
        model = self.root / "model.bin"
        self.env["AUDIO_RECORDER_WHISPER_MODEL"] = str(model)
        model.touch()
        self.assertEqual(self.ok("transcribe", file["id"]), {"text": "Test transcript"})
        self.assertEqual(self.ok("recent"), [file])

    def test_delete_requires_exact_confirmation_and_recorder_id(self):
        file = self.record()
        self.error("delete", file["id"])
        self.error("delete", file["id"], "--con")
        self.error("delete", "../outside", "--confirm")
        self.error("delete", file["path"], "--confirm")
        self.assertEqual(self.ok("show", file["id"]), file)
        self.ok("delete", file["id"], "--confirm")
        self.assertEqual(self.ok("recent"), [])
        self.assertFalse(Path(file["path"]).exists())

    def test_refuse_symlinked_directory_and_recordings(self):
        self.store.parent.mkdir(mode=0o700)
        self.store.symlink_to(self.root)
        self.error("recent")
        self.store.unlink()
        file = self.record()
        path = Path(file["path"])
        other = path.rename(self.root / "outside.wav")
        path.symlink_to(other)
        self.assertEqual(self.ok("recent"), [])
        for args in (
            ["show", file["id"]],
            ["delete", file["id"], "--confirm"],
            ["transcribe", file["id"]],
        ):
            self.error(*args)
        self.assertTrue(path.is_symlink())
        self.assertTrue(other.is_file())
