#!/usr/bin/env python3
"""Linux microphone recorder. Shared by the Agent Skill and Vicinae."""

import argparse
import fcntl
import json
import os
import re
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path

RATE = 16000
STAMP = "%Y%m%dT%H%M%S%fZ"
ID = re.compile(r"[0-9]{8}T[0-9]{12}Z-[a-f0-9]{32}")
STATE = Path(".session.json")
DISCONNECTED = "Microphone disconnected or rerouted. Check the input and start again."


class RecorderError(Exception):
    pass


def data_directory():
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not base.is_absolute():
        raise RecorderError("XDG_DATA_HOME must be absolute.")
    folder = base / "quiet-llama" / "audio-recorder"
    for path in (folder.parent, folder):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = path.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & (0o077 if path == folder else 0o022)
        ):
            raise RecorderError(f"Check ownership and private permissions of {path}.")
    return folder


def pactl(*args):
    try:
        return subprocess.check_output(
            ["pactl", *args],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2,
            env={**os.environ, "LC_ALL": "C.UTF-8"},
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise RecorderError(
            "Cannot query audio. Check pactl 16+ and PulseAudio or pipewire-pulse."
        ) from exc


def devices():
    result = []
    for item in json.loads(pactl("--format=json", "list", "sources")):
        name = item["name"]
        if (
            name.endswith(".monitor")
            or item["properties"].get("device.class") == "monitor"
        ):
            continue
        unavailable = any(
            port["name"] == item.get("active_port")
            and port.get("availability") in ("no", "not available")
            for port in item.get("ports") or []
        )
        if not unavailable:
            result.append(
                {
                    "name": name,
                    "label": item.get("description") or name,
                    "index": item["index"],
                }
            )
    return result


def inputs():
    sources = devices()
    default = pactl("get-default-source") if sources else ""
    return {"sources": sources, "default": default}


def microphone(name):
    available = inputs()
    target = available["default"] if name is None else name
    for source in available["sources"]:
        if source["name"] == target:
            return source
    raise RecorderError(
        f"Microphone unavailable: {target or 'system default'}. Select another input."
    )


def open_private(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
    ):
        os.close(fd)
        raise RecorderError("Expected a regular recorder file.")
    return os.fdopen(fd, "rb")


def recording(key):
    if not ID.fullmatch(key):
        raise RecorderError("Choose a recording ID from recent.")
    stamp = datetime.strptime(key.split("-")[0], STAMP).replace(tzinfo=timezone.utc)
    path = Path(f"{key}.wav").absolute()
    with open_private(path) as file, wave.open(file) as wav:
        if (
            wav.getframerate() != RATE
            or wav.getnchannels() != 1
            or wav.getsampwidth() != 2
            or not wav.getnframes()
        ):
            raise RecorderError("Invalid recorder WAV file.")
        return {
            "id": key,
            "path": str(path),
            "timestamp": stamp.isoformat(),
            "duration": wav.getnframes() / RATE,
        }


def recent(limit=None):
    files = []
    for path in sorted(Path(".").glob("*.wav"), reverse=True):
        try:
            files.append(recording(path.stem))
        except (RecorderError, OSError, ValueError, EOFError, wave.Error):
            continue
        if limit and len(files) >= limit:
            break
    return files


def publish(state):
    with tempfile.NamedTemporaryFile(dir=".", delete=False, mode="w") as temp:
        json.dump(state, temp)
    os.replace(temp.name, STATE)


def status():
    try:
        with open_private(STATE) as file:
            state = json.load(file)
    except FileNotFoundError:
        return {"session": None}
    session = state["session"]
    if session:
        if not isinstance(session, dict) or not ID.fullmatch(str(session.get("id"))):
            raise RecorderError("Invalid session ID.")
        # A dead worker cannot keep the directory locked, even after a crash.
        fd = os.open(".", os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            return {
                "session": None,
                "warning": "Recorder exited unexpectedly. Check the input.",
            }
        except BlockingIOError:
            session["elapsed"] = max(0, time.monotonic() - session["started"])
        finally:
            os.close(fd)
    return state


def verify_route(child, source):
    outputs = json.loads(pactl("--format=json", "list", "source-outputs"))
    if source not in devices() or not any(
        str(item.get("properties", {}).get("application.process.id")) == str(child.pid)
        and item["source"] == source["index"]
        for item in outputs
    ):
        raise RecorderError(DISCONNECTED)


def capture(wav, session, marker, ready):
    source = session["source"]
    args = [
        "parec",
        "--raw",
        "--rate=16000",
        "--channels=1",
        "--format=s16le",
        "--latency-msec=100",
        "--device=" + source["name"],
    ]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as child:
        try:
            pending = bytearray()
            last = time.monotonic()
            check = last
            while True:
                if select.select([child.stdout], [], [], 0.1)[0]:
                    chunk = os.read(child.stdout.fileno(), 16384)
                    if not chunk:
                        raise RecorderError(DISCONNECTED)
                    pending.extend(chunk)
                    last = time.monotonic()
                now = time.monotonic()
                stopping = not marker.exists()
                if now - last > 4:
                    raise RecorderError(
                        "No audio from microphone. Check the selected input."
                    )
                if stopping or (pending and now >= check):
                    # An audio server can move a stream on unplug. Check the actual
                    # route before committing each batch, including the final one.
                    verify_route(child, source)
                    size = len(pending) // 2 * 2
                    wav.writeframesraw(pending[:size])
                    del pending[:size]
                    check = now + 0.75
                    if "started" not in session and wav.getnframes():
                        session["started"] = now
                        publish({"session": session})
                        ready({"session": session})
                    if stopping:
                        return
                    if wav.getnframes() >= 2_140_000_000:
                        raise RecorderError(
                            "Reached the WAV size limit. Start a new recording."
                        )
        finally:
            # Only signal this unreaped direct child. No saved PID is ever trusted.
            child.terminate()
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()


def marker_for(key):
    return Path(f".{key}.live")


def worker(source, pipe):
    key = datetime.now(timezone.utc).strftime(STAMP) + "-" + uuid.uuid4().hex
    session = {"id": key, "source": source}
    marker = marker_for(key)
    part = Path(f".{key}.part")
    warning = None

    def ready(result):
        pipe.write(json.dumps(result) + "\n")
        pipe.close()

    try:
        marker.touch(exist_ok=False)
        with part.open("xb") as file, wave.open(file, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            try:
                capture(wav, session, marker, ready)
            except (RecorderError, OSError, ValueError) as exc:
                warning = str(exc)
        if wav.getnframes():
            # Publish only a closed WAV, without overwriting an existing file.
            os.link(part, f"{key}.wav")
        part.unlink()
    except (OSError, ValueError, KeyError, wave.Error) as exc:
        warning = f"Recording failed: {exc}"
    finally:
        marker.unlink(missing_ok=True)
        publish({"session": None, "warning": warning})
        if not pipe.closed:
            ready({"error": warning or "No audio received."})


def start(name):
    if not shutil.which("parec"):
        raise RecorderError("Install pulseaudio-utils for parec and pactl.")
    source = microphone(name)
    fd = os.open(".", os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise RecorderError("A recording is already active. Check status.") from exc
    publish({"session": None})
    # The detached worker inherits this open file description and its lock.
    # Return only once the selected route has delivered verified PCM.
    read, write = os.pipe()
    if os.fork() == 0:
        try:
            os.close(read)
            os.setsid()
            with open(os.devnull, "r+b") as null:
                for stream in (0, 1, 2):
                    os.dup2(null.fileno(), stream)
            with os.fdopen(write, "w") as pipe:
                worker(source, pipe)
        finally:
            os._exit(0)
    os.close(write)
    os.close(fd)
    with os.fdopen(read) as pipe:
        response = pipe.readline()
    if not response:
        raise RecorderError("Recorder failed to initialize. Check the audio server.")
    result = json.loads(response)
    if "error" in result:
        raise RecorderError(result["error"])
    return result


def stop(expected):
    session = status()["session"]
    if not session or (expected and expected != session["id"]):
        raise RecorderError("No matching active recording. Refresh status.")
    key = session["id"]
    marker_for(key).unlink(missing_ok=True)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        state = status()
        if (state["session"] or {}).get("id") != key:
            if state.get("warning"):
                raise RecorderError(state["warning"])
            return recording(key)
        time.sleep(0.05)
    raise RecorderError("Still finalizing. Check status and recent.")


def transcribe(path):
    model = os.environ.get("AUDIO_RECORDER_WHISPER_MODEL", "")
    if (
        not shutil.which("whisper-cli")
        or not Path(model).is_absolute()
        or not Path(model).is_file()
    ):
        raise RecorderError(
            "Install whisper.cpp (whisper-cli on PATH) and set "
            "AUDIO_RECORDER_WHISPER_MODEL to an existing absolute model path."
        )
    result = subprocess.run(
        ["whisper-cli", "-m", model, "-f", path, "-l", "auto", "-nt"],
        check=False,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode or not result.stdout.strip():
        raise RecorderError(
            "No transcript. Check the whisper.cpp model, audio and whisper-cli."
        )
    return {"text": result.stdout.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("inputs", "status", "recent", "dashboard"):
        commands.add_parser(command)
    commands.add_parser("start").add_argument("--source", help="Exact name from inputs")
    commands.add_parser("stop").add_argument(
        "--id", help="Require a matching session ID"
    )
    for command in ("show", "delete", "transcribe"):
        sub = commands.add_parser(command, allow_abbrev=False)
        sub.add_argument("id", help="Recording ID from recent")
        if command == "delete":
            sub.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args()
    if args.command == "inputs":
        return inputs()
    os.umask(0o077)
    os.chdir(data_directory())
    if args.command == "status":
        return status()
    if args.command == "dashboard":
        result = {**status(), "files": recent(30)}
        try:
            result.update(inputs())
        except RecorderError as exc:
            result.update(sources=[], default="", inputError=str(exc))
        return result
    if args.command == "start":
        return start(args.source)
    if args.command == "stop":
        return stop(args.id)
    if args.command == "recent":
        return recent()
    entry = recording(args.id)
    if args.command == "transcribe":
        return transcribe(entry["path"])
    if args.command == "delete":
        Path(entry["path"]).unlink()
        return {"deleted": args.id}
    return entry


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (
        RecorderError,
        OSError,
        KeyError,
        ValueError,
        EOFError,
        wave.Error,
    ) as error:
        print(str(error) or "Invalid recorder data.", file=sys.stderr)
        sys.exit(1)
