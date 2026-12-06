#!/usr/bin/env python3
"""Task0039 discovery inventory, not a proof of Arduino independence.

Default mode inventories tracked firmware source for canonical host evidence.
With --evidence, also inventory the actual four canonical recovery images.
LTO can erase names and inline bodies: symbol counts are only discovery data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
TOKENS = re.compile(
    r"\b(?:Arduino|Arduino_h|ARDUINO(?:_[A-Z0-9_]+)?|ARDUINO_ARCH_AVR|"
    r"millis|micros|delay|delayMicroseconds|random|randomSeed|"
    r"pinMode|digitalRead|digitalWrite|analogRead|analogWrite|analogReference|"
    r"digitalPinTo\w+|analogPinTo\w+|port(?:Input|Output|Mode)Register|"
    r"turnOffPWM|initVariant|serialEventRun|yield|setup|loop|"
    r"INPUT|INPUT_PULLUP|OUTPUT|HIGH|LOW|boolean|byte|word|"
    r"bitRead|bitWrite|bitSet|bitClear|bit|lowByte|highByte|"
    r"constrain|map|sq|min|max|radians|degrees|"
    r"clockCyclesPerMicrosecond|clockCyclesToMicroseconds|microsecondsToClockCycles|"
    r"PROGMEM|F|String|HardwareSerial|Print|Stream|Wire|SPI)\b"
)
CORE_PATH = re.compile(r"(?:[/\\](?:cores[/\\]arduino|variants[/\\][^/\\\s]+)[/\\]|core\.a\b|(?:^|[/\\])libraries[/\\])", re.I)
CORE_SYMBOL = re.compile(r"\b(?:main|init|initVariant|yield|millis|micros|delayMicroseconds|delay|random|randomSeed|digitalWrite|digitalRead|pinMode|analogRead|analogWrite|serialEventRun|timer0_\w+|digital_pin_to_\w+|port_to_\w+|__vector_23)\b")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Repetier"], cwd=ROOT
    ).decode().split("\0")
    result = {}
    for name in sorted(files):
        path = ROOT / name
        if path.suffix not in {".h", ".hpp", ".c", ".cpp", ".ino", ".S"}:
            continue
        hits = []
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            tokens = sorted(set(TOKENS.findall(line)))
            if tokens:
                hits.append({"line": number, "tokens": tokens, "text": line.strip()})
        result[name] = {"sha256": digest(path), "hits": hits}
    if not result:
        raise ValueError("No tracked firmware sources")
    return result


def linked(evidence):
    summary = json.loads((evidence / "summary.json").read_text())
    if summary["failures"] or set(summary["targets"]) != set(BOARDS):
        raise ValueError("Incomplete or failed canonical evidence")
    result = {}
    for board in BOARDS:
        folder = evidence / board
        build = folder / "build"
        elf, = build.glob("*.elf")
        map_path = build / "firmware.map"
        stats = summary["targets"][board]
        if digest(elf) != stats["elf_sha256"] or digest(map_path) != stats["map_sha256"]:
            raise ValueError(f"{board}: ELF/map hash mismatch")
        for filename, sha in stats["image_sha256"].items():
            if digest(build / filename) != sha:
                raise ValueError(f"{board}: image hash mismatch: {filename}")
        dependencies = sorted(build.rglob("*.d"))
        if not dependencies:
            raise ValueError(f"{board}: dependency files missing")
        dep_hits = {}
        for path in dependencies:
            lines = [line.strip() for line in path.read_text(errors="replace").splitlines() if CORE_PATH.search(line)]
            if lines:
                dep_hits[str(path.relative_to(folder))] = lines
        def select(path, pattern):
            return [line for line in path.read_text(errors="replace").splitlines() if pattern.search(line)]
        result[board] = {
            "elf_sha256": digest(elf), "map_sha256": digest(map_path),
            "image_sha256": stats["image_sha256"],
            "dependency_file_count": len(dependencies),
            "dependency_hits": dep_hits,
            "map_core_path_hits": select(map_path, CORE_PATH),
            "symbol_hits": select(folder / "symbols.txt", CORE_SYMBOL),
            "compile_core_path_hits": select(folder / "compile.txt", CORE_PATH),
            "disassembly_symbol_hits": select(folder / "disassembly.txt", CORE_SYMBOL),
            "flash_bytes": stats["flash_bytes"],
            "global_sram_bytes": stats["global_sram_bytes"],
        }
    return {"tested_sha": summary["sha"], "boards": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    report = {
        "source_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "classification": "discovery only; textual hits include comments, own symbols and inactive branches",
        "sources": sources(),
    }
    if args.evidence:
        report["linked"] = linked(args.evidence)
        if report["linked"]["tested_sha"] != report["source_sha"]:
            raise ValueError("Source checkout and linked evidence SHA differ")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
