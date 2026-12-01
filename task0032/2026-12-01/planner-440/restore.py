import argparse
import hashlib
import json
from pathlib import Path


here = Path(__file__).resolve().parent
manifest = json.loads((here.parent / "manifest.json").read_text(encoding="utf-8"))
record = next(entry for entry in manifest["artifacts"] if entry["artifact_id"] == 15314817971)
parser = argparse.ArgumentParser(description="Restore the exact Planner #440 input ZIP.")
parser.add_argument("destination", type=Path, help="Path for a new output ZIP")
output = parser.parse_args().destination
chunks = []
for part in record["original_zip_parts"]:
    payload = (here / Path(part["path"]).name).read_bytes()
    if len(payload) != part["bytes"] or hashlib.sha256(payload).hexdigest() != part["sha256"]:
        raise SystemExit(f"Checksum error: {part['path']}")
    chunks.append(payload)
original = b"".join(chunks)
if len(original) != record["original_zip_bytes"]:
    raise SystemExit("Incorrect ZIP length")
if hashlib.sha256(original).hexdigest() != record["original_zip_sha256"]:
    raise SystemExit("Incorrect original ZIP SHA-256")
with output.open("xb") as stream:
    stream.write(original)
print(record["original_zip_sha256"], output)
