#!/usr/bin/env python3
"""Stand-ins for three audio tools. Run only inside a temporary test directory."""

import json
import os
import sys
import time
from pathlib import Path

root = Path(os.environ["XDG_DATA_HOME"])
tool = Path(sys.argv[0]).name
args = sys.argv[1:]
sources = [
    {"name": "default_mic", "index": 1, "description": "Desk", "properties": {}},
    {"name": "usb_mic", "index": 2, "description": "USB", "properties": {}},
    {"name": "output.monitor", "index": 3, "properties": {}},
    {
        "name": "unplugged",
        "index": 4,
        "properties": {},
        "active_port": "jack",
        "ports": [{"name": "jack", "availability": "not available"}],
    },
]
if (root / "unplug").exists():
    sources = sources[:1]

if tool == "pactl":
    if args == ["get-default-source"]:
        print("default_mic")
    elif args == ["--format=json", "list", "sources"]:
        print(json.dumps(sources))
    elif args == ["--format=json", "list", "source-outputs"]:
        output = json.loads((root / "stream").read_text())
        if (root / "reroute").exists():
            output["source"] = 3
        print(json.dumps([output]))
    else:
        sys.exit(1)
elif tool == "parec":
    source = next(s for s in sources if "--device=" + s["name"] in args)
    (root / "stream").write_text(
        json.dumps(
            {
                "source": source["index"],
                "properties": {"application.process.id": str(os.getpid())},
            }
        )
    )
    if (root / "fail").exists():
        sys.exit(1)
    while True:
        os.write(1, b"\x00\x10\x00\xf0" * 400)
        time.sleep(0.05)
elif tool == "whisper-cli":
    assert args == ["-m", str(root / "model.bin"), "-f", args[3], "-l", "auto", "-nt"]
    assert Path(args[3]).is_file()
    print("Test transcript")
else:
    sys.exit("Use through test tool names only")
