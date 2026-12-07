#!/usr/bin/env python3
"""CU-025 tracked-tree inventory; canonical host auto-discovery, no firmware execution.

In baseline mode, the expected source references are definitions only. In
candidate mode, they must be absent. Any unexpected production reference is a
real review blocker, not proof that the consumer is dead. All test/tool/docs
hits are reported for classification; no history is changed by this scan.
"""
import hashlib
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve().relative_to(ROOT).as_posix()
SYMBOLS = ("timeInMicroseconds", "serialFlush", "getFreeRam",
           "PERIODICAL_ACTIONS_CALL_INTERVAL")
TOKEN = re.compile(r"\b(?:" + "|".join(SYMBOLS) + r")\b")
RELATED = re.compile(r"\b(?:__heap_start|__brkval|tFreeRAM)\b")
SOURCE_NAMES = re.compile(r"\b(?:HAL\.cpp|HAL\.h|Configuration\.h|ui-workflows\.py)\b")
PIN_WORDS = re.compile(r"sha256|sha1|blob|digest|fingerprint|source.pin|source.hash|source.sha", re.I)
FILES = ("Repetier/HAL.h", "Repetier/HAL.cpp", "Repetier/Configuration.h",
         "tests/ui-workflows.py")

# Exact expected occurrences, including the old closing comments.
BASELINE = Counter({
    ("Repetier/HAL.h", "static inline unsigned long timeInMicroseconds() {"): 1,
    ("Repetier/HAL.h", "} // timeInMicroseconds"): 1,
    ("Repetier/HAL.h", "static inline void serialFlush() {"): 1,
    ("Repetier/HAL.h", "} // serialFlush"): 1,
    ("Repetier/HAL.h", "static int getFreeRam();"): 1,
    ("Repetier/HAL.cpp", "int HAL::getFreeRam() {"): 1,
    ("Repetier/HAL.cpp", "} // getFreeRam"): 1,
    ("Repetier/Configuration.h",
     "#define PERIODICAL_ACTIONS_CALL_INTERVAL    10                                                  // [ms]"): 1,
})


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def group(path):
    if path.startswith("Repetier/"):
        return "production"
    if path.startswith(("tests/", "tools/", ".github/")):
        return "tests/tools/CI"
    if path.startswith(("research/", "task0032/", "audits/", "coordination/")):
        return "research/evidence/coordination"
    return "documentation/other"


def main():
    print("CU025 exact checkout", git("rev-parse", "HEAD").decode().strip())
    pins = {}
    for path in FILES:
        data = (ROOT / path).read_bytes()
        sha1 = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        sha256 = hashlib.sha256(data).hexdigest()
        pins[path] = (sha1, sha256)
        print("SOURCE", path, sha1, sha256)
    # Include predecessor identities even when candidate files change.
    predecessor = {
        "HAL.h": "39d2ba282ef2a31b4234168aea2e34d3e54f56f3",
        "HAL.cpp": "73dbced659ecaf2adad5a889ae3d05f64e6e9ef4",
        "Configuration.h": "3df8a5fe22da3683d5abad281c18b1637a1a93e6",
        "ui-workflows.py": "ef44737bd5462a2d98b5c59317a276387416687e",
    }
    # Match exact hashes and substantial prefixes; not every historical
    # source pin names a file on the same line, so also list suspect files.
    pin_tokens = set(predecessor.values())
    for sha1, sha256 in pins.values():
        pin_tokens.update((sha1, sha256))
    pin_re = re.compile(r"\b(?:" + "|".join(sorted({h[:12] for h in pin_tokens})) + r")[0-9a-f]*\b")
    actual = Counter()
    groups = Counter()
    occurrences = Counter()
    fixture_hits = []
    skipped_binary = []
    source_pin_candidates = []
    paths = sorted(p.decode("utf-8") for p in git("ls-files", "-z").split(b"\0") if p)
    for path in paths:
        if path == SELF:
            continue
        data = (ROOT / path).read_bytes()
        if b"\0" in data:
            skipped_binary.append(path)
            continue
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            # Git includes legacy non-UTF8 text (e.g. changelogs); ASCII
            # identifier tokens survive latin-1 decoding exactly.
            content = data.decode("latin-1")
        kind = group(path)
        groups[kind] += 1
        if kind == "tests/tools/CI" and SOURCE_NAMES.search(content) and PIN_WORDS.search(content):
            source_pin_candidates.append(path)
        for i, line in enumerate(content.splitlines(), 1):
            names = TOKEN.findall(line)
            if names:
                occurrences[kind] += len(names)
                print("TOKEN", kind, f"{path}:{i}", line.strip()[:500])
                if kind == "production":
                    actual[path, line.strip()] += 1
                elif kind == "tests/tools/CI":
                    fixture_hits.append((path, i, line.strip()))
            if RELATED.search(line) and kind in ("production", "tests/tools/CI"):
                print("RELATED", kind, f"{path}:{i}", line.strip()[:500])
            if pin_re.search(line) and kind == "tests/tools/CI":
                print("EXACT/PREFIX PIN", f"{path}:{i}", line.strip()[:500])
    for path in source_pin_candidates:
        print("SOURCE-PIN REVIEW", path)
    print("COUNTS", dict(groups), "tokens", dict(occurrences))
    print("BINARY/NUL EXCLUDED", len(skipped_binary), skipped_binary)
    print("MAINTAINED TOKEN LINES", len(fixture_hits))
    for path, i, line in fixture_hits:
        print("MAINTAINED REVIEW", f"{path}:{i}", line[:500])
    assert groups["production"] >= 170, "Production tree scan incomplete"
    assert groups["tests/tools/CI"] >= 350, "Maintained test/tool scan incomplete"
    if actual == BASELINE:
        print("CU025 BASELINE: 8 exact production definition/comment lines, no additional production token")
    elif not actual:
        assert not any(path == "tests/ui-workflows.py" for path, _, _ in fixture_hits), "Obsolete UI extraction remains"
        print("CU025 CANDIDATE: zero production tokens and no obsolete UI extraction")
    else:
        print("UNEXPECTED PRODUCTION LINES", actual - BASELINE)
        print("MISSING BASELINE LINES", BASELINE - actual)
        raise AssertionError("Unexpected/partial production domain; review before deletion")
    # The inventory is intentionally not an automatic assertion that every
    # maintained-tool hit is dead, or that linked images are byte-identical.
    print("CU025 tracked-tree token and source-pin inventory complete; classify reported tool/evidence hits")


if __name__ == "__main__":
    main()
