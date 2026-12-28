#!/usr/bin/env python3
"""A small, shell-free adapter for Freefall's separate desktop clients."""

import argparse
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path


def installed(system):
    names = {
        "Linux": ["freefall-linux", "freefall-drive", "freefall-talk", "Freefall.AppImage"],
        "Windows": ["freefall-windows.exe", "freefall-brain.cmd"],
    }
    return {name: shutil.which(name) for name in ["freefall", *names.get(system, [])]}


def report(system, tools):
    result = {"system": system, "commands": tools}
    if system == "Linux":
        result["session"] = os.environ.get("XDG_SESSION_TYPE") or (
            "wayland" if os.environ.get("WAYLAND_DISPLAY") else "unknown"
        )
        result["desktop"] = os.environ.get("XDG_CURRENT_DESKTOP", "unknown")
    if system == "Darwin":
        result["app_found"] = any(
            (base / "Freefall.app").is_dir() for base in (Path("/Applications"), Path.home() / "Applications")
        )
    print(json.dumps(result, indent=2))


def required(tools, name):
    if not tools.get(name):
        raise ValueError(f"{name} missing from PATH. Check the platform guide or connected MCP tools.")
    return tools[name]


def help_text(executable):
    # Never probe freefall-drive or freefall-talk. Even '--help' can be a task.
    result = subprocess.run(
        [executable, "--help"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=10,
        text=True,
        errors="replace",
        check=False,
    )
    return result.stdout if result.returncode == 0 else ""


def linux_client(tools):
    if tools.get("freefall-linux"):
        return tools["freefall-linux"]
    # The upstream installer can name the AppImage 'freefall'. The Python
    # program of that name uses a different CLI and has no Linux desktop client.
    app = tools.get("Freefall.AppImage") or tools.get("freefall")
    if app:
        help_output = help_text(app)
        if all(flag in help_output for flag in ("--brain", "--mode", "--text", "--private")):
            return app
    raise ValueError("Need freefall-linux or the Linux AppImage on PATH.")


def vicinae_env(url):
    # Only for a native Linux client explicitly targeting the user's launcher.
    # Don't evaluate the shell config or put tokens on the command line.
    folder = Path.home() / ".config" / "freefall"
    directory = folder.lstat()
    if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid() or directory.st_mode & 0o022:
        raise ValueError("Expected a user-owned Freefall config directory with no other writers.")
    fd = os.open(folder / "owner-token", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Expected a private owner-token file owned by the current user.")
        token = stream.read(128).strip()
    if not re.fullmatch(rb"[0-9a-fA-F]{64}", token):
        raise ValueError("Invalid owner token. Check the launcher configuration.")
    return dict(os.environ, FREEFALL_OWNER_BRAIN=url, FREEFALL_OWNER_TOKEN=token.decode("ascii"))


def run_command(args, system, tools):
    """Build argv without launching a task, reading an owner token or recording task text."""
    acting = args.mode in ("background", "drive")
    if acting and not (args.allow_input or args.preview):
        raise ValueError("Live input requires an authorized task and --allow-input.")
    if args.fake and args.mode != "dry-run":
        raise ValueError("--fake is only available for dry-run.")
    if args.mode == "background" and not args.private:
        raise ValueError("Background requires --private APP.")
    if (
        args.private
        and args.private.lower().startswith("pid:")
        and (system != "Linux" or not re.fullmatch(r"pid:[1-9][0-9]*", args.private))
    ):
        raise ValueError("Use pid:N with a positive Linux PID, or an app name.")
    if args.port is not None and not 1 <= args.port <= 65535:
        raise ValueError("--port must be 1..65535.")
    if args.seconds is not None and args.seconds < 1:
        raise ValueError("--seconds must be positive.")

    if args.accept_wrapper_sharing:
        if system != "Linux" or args.mode != "drive":
            raise ValueError("--accept-wrapper-sharing is only for Linux Drive.")
        if args.private or args.port or args.seconds or args.vicinae:
            raise ValueError("freefall-drive is full-screen and manages its own Brain and timeout.")
        return [required(tools, "freefall-drive"), args.text]

    if system == "Darwin":
        if args.private or args.port or args.seconds or args.fake or args.vicinae:
            raise ValueError("For private targeting use the Mac app. Rust client options do not apply.")
        if args.mode not in ("dry-run", "drive"):
            raise ValueError("Use a connected Mac app with MCP for this mode.")
        flag = "--live" if args.mode == "drive" else "--dry-run"
        return [required(tools, "freefall"), "run", flag, "--text", args.text]

    if args.vicinae and system != "Linux":
        raise ValueError("--vicinae requires the Linux launcher.")
    if system == "Linux":
        if args.mode == "drive" or args.vicinae:
            client = required(tools, "freefall-linux")
        else:
            client = linux_client(tools)
    elif system == "Windows":
        if args.mode == "drive":
            raise ValueError("The Windows preview client does not support Drive.")
        client = required(tools, "freefall-windows.exe")
    else:
        raise ValueError("Unsupported CLI platform. Check connected Freefall MCP tools.")

    command = [client, "--mode", args.mode]
    if args.vicinae or args.port:
        port = args.port or 18765
        command += ["--brain", f"ws://127.0.0.1:{port}/v1/session"]
    if args.private:
        command += ["--private", args.private]
    if args.seconds:
        command += ["--seconds", str(args.seconds)]
    if args.fake:
        command += ["--fake"]
    return [*command, "--text", args.text]


def value(text):
    # Some Linux builds pre-parse --drive/--max-width even in option values.
    if not text.strip() or text.lstrip().startswith("-") or "\x00" in text:
        raise argparse.ArgumentTypeError("Use a nonempty value starting with a word.")
    return text


class Once(argparse.Action):
    """Keep repeated options from silently changing a task's scope."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"{option_string} may be given only once")
        setattr(namespace, self.dest, values)


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("detect", help="List local commands without launching them.")
    actions.add_parser("doctor", help="Run the installed doctor's local checks without --ping.")
    actions.add_parser("stop", help="Request a stop via the Linux stop file.")
    run = actions.add_parser("run", allow_abbrev=False)
    run.add_argument("--text", type=value, required=True, action=Once)
    run.add_argument("--mode", choices=["dry-run", "guide", "background", "drive"], action=Once)
    run.add_argument("--private", type=value, metavar="APP", action=Once)
    run.add_argument("--seconds", type=int, action=Once)
    run.add_argument(
        "--port", type=int, action=Once, help="Local Brain port. Default 8765, or 18765 with --vicinae."
    )
    run.add_argument("--fake", action="store_true", help="Simulated desktop. Model calls are still possible.")
    run.add_argument("--allow-input", action="store_true", help="For explicitly authorized live input.")
    run.add_argument(
        "--vicinae", action="store_true", help="Use an existing local owner-verified Linux Brain."
    )
    run.add_argument(
        "--accept-wrapper-sharing",
        action="store_true",
        help="Use the fork's full-screen freefall-drive wrapper, which passes --yes.",
    )
    run.add_argument("--preview", action="store_true", help="Show the redacted invocation without a session.")
    args = parser.parse_args(argv)
    if args.action == "run" and args.mode is None:
        args.mode = "dry-run"
    return args


def launch(command, env):
    # Keep the foreground client's PID attached to the invoking agent on Unix.
    # Terminating a Python parent alone could otherwise leave input running.
    if os.name == "posix":
        os.execve(command[0], command, os.environ if env is None else env)
    return subprocess.run(command, env=env, check=False).returncode


def main(argv=None):
    args = parse_args(argv)
    system = platform.system()
    tools = installed(system)
    env = None
    if args.action == "detect":
        report(system, tools)
        return 0
    if args.action == "doctor":
        report(system, tools)
        cli = required(tools, "freefall")
        if "doctor" not in help_text(cli):
            raise ValueError("This freefall executable has no doctor command. Check the platform guide.")
        command = [cli, "doctor"]
    elif args.action == "stop":
        if system != "Linux":
            raise ValueError("Use the app stop control, Esc twice where supported, or freefall_stop on MCP.")
        command = [linux_client(tools), "stop"]
    else:
        command = run_command(args, system, tools)
        if args.preview:
            redacted = command[:-1] + ["<task>"]
            if "--private" in redacted:
                redacted[redacted.index("--private") + 1] = "<target>"
            print(json.dumps({"preview": redacted, "vicinae": args.vicinae}))
            return 0
        if args.vicinae:
            env = vicinae_env(command[command.index("--brain") + 1])
    sys.stdout.flush()
    return launch(command, env=env)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Freefall helper: {exc}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)
