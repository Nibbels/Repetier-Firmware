#!/usr/bin/env python3
"""Verify the exact source identities and patch applicability. Never apply.
Run from the target Git checkout: python3 path/to/verify.py /path/to/checkout
A clean target containing these exact source blobs is required.
"""
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
manifest = json.loads((here / "source-manifest.json").read_text())
for item in manifest["files"]:
    path = root / item["path"]
    actual = subprocess.check_output(["git", "hash-object", str(path)], cwd=root, text=True).strip()
    if actual != item["baseBlob"]:
        raise SystemExit(f"Review required: {item['path']} {actual} != {item['baseBlob']}")
subprocess.run(["git", "apply", "--check", str(here / "proposal.diff")], cwd=root, check=True)
print("Task0043 stage-A exact source and patch applicability PASS (not applied; no compile or release claim)")
