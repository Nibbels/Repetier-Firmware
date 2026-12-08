#!/usr/bin/env python3
"""Replay the immutable pre-CU-051 control-flow boundary, not a shipping regression oracle."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

BASE = "3e7c28898e0a89d08491dbeac97176ad3906f34d"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
# Each extract is pinned to a full Git blob and to its exact extracted bytes.
BLOBS = {
    "RF.cpp": "26baae3ddcb43990c27e0415461de56cb35b8dc1",
    "GCodeInput.cpp": "4d664914de305afe045eda897d22808fc594ad6d",
    "Printer.cpp": "37973e1a2cc670e76aeba838d83b3c4c72444caf",
    "GCodeMotion.cpp": "b875b7c285b2ffec2afd98e5ac8d65b30d00564e",
    "Commands.cpp": "f0a2101aa8acec9f94ef216ed39f37c7ce53186e",
    "PrintJob.cpp": "15a3f2203ccdd036730fb4ad3c96616607adabd9",
    "PrintJob.h": "6cc8c65d6543aaa41b8647a29c93975e7bc38350",
    "MoveTarget.h": "8267ae2e39f4a91b56e1450f060f7a55fcf3cb39",
    "GCodeModes.h": "16166e72fad7cfbcc8d03143a8dae67b4c64d933",
    "MotionNumericDomain.h": "f1b754812b8cff25c2e2c5b9b9b3730e90355cbe",
}
EXTRACTS = {
    "rf.inc": ("RF.cpp", "void outputObject(bool showerrors)", "static __attribute__((noinline)) void servicePrintFeatures", "c6c88fbbc69b7f99279ef11e55cbde5ac6a58bf3ee1a79554206907495d39f99"),
    "program.inc": ("GCodeInput.cpp", "bool GCodeInput::flashScriptActive()", "// Receive one complete command", "12cd3ff44dfe385c28e2bef03fc1450ed3ede8af380ce83264a30763e94f247a"),
    "extrusion.inc": ("Printer.cpp", "inline bool isExtrusionAllowed(float e)", "/**\n* Set the printers feedrate", "283c2cac8605ba5ff118251812b34bbe9b51d668896f96e955634d445f0c2983"),
    "modal.inc": ("Printer.cpp", "// Host and typed internal moves share", "// Convert G-code positions in a draft.", "6658e0de0c77e7c2ad610264d48dd8297d40392991eb5b82eb124e8d2b7602a5"),
    "queue.inc": ("Printer.cpp", "bool Printer::queueInternalAxisMove(", "/** \\brief Move printer the given number of steps.", "08d375bfb9f5ac7d93c92380f59b1992a4155ec5f1ea465dc701aef439fcb1a6"),
    "positioning.inc": ("GCodeMotion.cpp", "void selectAbsolutePositioningWithSource(", "void selectAbsolutePositioning(GCode* com)", "63067ff5c63fe689a08ff4afa4124e6144179b0bb963d93b7ebffbfdc6e4e45c"),
    "wait.inc": ("Commands.cpp", "bool Commands::waitForMotion(", "void Commands::printCurrentPosition()", "4abeed78ee064bfa9a91d5c8d28eb3c800708b29ff20a433d971dc9ad9358d06"),
    "job.inc": ("PrintJob.cpp", "PrintJob Printer::printJob;", None, "ccff185bed5d737a73785bda945d373e02ff5d21dfb0d93923314986c33620df"),
    "bits.inc": ("MotionNumericDomain.h", "inline uint32_t bits(float v)", "// Limit the already rounded", "47ae154ab44e97f16a77013d3cf935a7ebb34c34183b38f6104869d955e50a1f"),
    "scale.inc": ("MotionNumericDomain.h", "inline bool scaleFeedrate(", "inline bool scaledAcceleration(", "ca16142b33601e05a6d2242d39c62a2bf6f9de1b7ab80c9a2e438d283f696ced"),
    "PrintJob.h": ("PrintJob.h", None, None, "d17177c92ff137ee4e4353f254b8c5aab713ccba2e8d16843e28ea86c29c0220"),
    "MoveTarget.h": ("MoveTarget.h", None, None, "98acbc554d1b0caf796e9c45d44ed5c54c73b06795f544588ff3abd9d5234ce5"),
    "GCodeModes.h": ("GCodeModes.h", None, None, "5ab9fb39c2ee42ffe85f652b667f2d2a74cba3060c76df08bde8f6c67f315a1b"),
}


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def populate(output, extracted):
    cache = {}
    for name, (path, start, end, expected) in EXTRACTS.items():
        if extracted:
            data = (extracted / name).read_bytes()
        else:
            if path not in cache:
                raw = subprocess.check_output(["git", "show", f"{BASE}:Repetier/{path}"], cwd=REPO)
                assert blob_sha(raw) == BLOBS[path], path
                cache[path] = raw
            data = cache[path]
            if start:
                assert data.count(start.encode()) == 1, start
                a = data.index(start.encode())
                b = data.index(end.encode(), a) if end else len(data)
                data = data[a:b].rstrip() + b"\n"
        assert hashlib.sha256(data).hexdigest() == expected, name
        if start is None:
            assert blob_sha(data) == BLOBS[path], path
        (output / name).write_bytes(data)
    print(f"Verified {len(EXTRACTS)} pinned source fragments/headers", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracts", type=Path, help="Optional offline exact extracted bytes; every SHA256 is checked.")
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cu051-") as directory:
        output = Path(directory)
        populate(output, args.extracts)
        exe = output / "witness"
        subprocess.run([args.cxx, "-std=c++11", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        "-I", str(output), str(HERE / "witness.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
