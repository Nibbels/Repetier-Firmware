#!/usr/bin/env python3
"""Run the motion probes on the four newly built native recovery images."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")


def cases():
    # Keep the long simulations independent. The mixed one also
    # verifies signed E attribution, every STEP interval, and both ledgers.
    yield "mixed", "step-variation", []
    yield "straight", "timed-admission", ["--moves", "1000", "--prefill", "20", "--expect-single-scale"]
    # Preserve the short terminal case as well. The long L30 control
    # exposed 513 reversals with the former floor-only release. Hold it
    # to the observed 18-pulse ceiling of the matching host regression.
    yield "diagonal-long", "timed-admission", ["--case", "diagonal", "--advance", "30",
                                               "--moves", "1000", "--prefill", "20",
                                               "--max-reverse", "18"]
    for board in BOARDS:
        yield board, "linked", ["--board", board, "--repeat"]
    yield "rolling", "admission", ["--board", "RF1000", "--rolling", "48"]
    yield "heatwait", "heatwait", []
    yield "diagonal", "timed-admission", ["--case", "diagonal", "--advance", "30",
                                          "--moves", "35", "--prefill", "20"]
    yield "no-advance", "advance-attribution", ["--advance", "0", "--moves", "35", "--expect-reverse", "0"]
    short = ["--moves", "30", "--prefill", "12", "--expect-single-scale"]
    yield "gap", "timed-admission", [*short, "--gap-after", "18"]
    # Exercise expiry separately, retaining the occupied queue and
    # the stale-ceiling rejection check from the former per-gap cutoff.
    yield "expired", "timed-admission", ["--moves", "30", "--prefill", "20", "--expect-single-scale",
                                        "--gap-after", "18", "--gap-ms", "1010"]
    yield "frozen", "timed-admission", [*short, "--mode", "frozen"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    root = parser.parse_args().artifacts.resolve()
    summary = json.loads((root / "summary.json").read_text())
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    if (summary["sha"] != sha or summary["profile"] != "native-avr-recovery"
            or summary["failures"] or set(summary["targets"]) != set(BOARDS)):
        parser.error("Expected a complete passing four-board native capture of HEAD")
    # Each entry also verifies its ELF and HEX against the capture before
    # interpreting any instructions. Save independent logs in the archive.
    out = root / "task0044"
    out.mkdir(exist_ok=True)

    def run(case):
        label, probe, flags = case
        with (out / (label + ".txt")).open("w") as log:
            status = subprocess.run([sys.executable, "-B", HERE / ("task0044-" + probe + ".py"),
                                     "--artifacts", root, *flags], stdout=log).returncode
        print(sha, label, status, flush=True)
        return status

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, cases()))
    return int(any(results))


if __name__ == "__main__":
    sys.exit(main())
