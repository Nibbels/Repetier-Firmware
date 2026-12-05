"""Reproduce the two PR 133 review observations on exact source trees."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

BASE = "9fb264ee63f16d806495b809f337a18eec6b6eb1"
HEAD = "72ecd72aa6961f769008e7bd2d8e948f6bfe55c2"

SCENARIO = r"""
namespace {
bool reviewPending = false;
bool useFullQueue = false;
unsigned reviewTicks = 0;
void tickReviewScan();
}
"""

# All wire bytes enter through the RX ISR included from UsbSerial.cpp. Each
# revision receives the same bytes at the same virtual times in the same case.
QUEUE_TEST = r"""
void tickReviewScan() {
    if (!reviewPending) return;
    clockMs = ++reviewTicks * 10U;
    if (useFullQueue && reviewTicks == 1) rxFeed("G1 X1\n");
    if (useFullQueue && reviewTicks == 2) rxFeed("G1 X2\n");
    if (reviewTicks == 3) rxFeed("M112\n");
    if (reviewTicks == 1000) {
        assert(!dispatchedCommands && UsbSerial::available());
        reviewPending = false;
    }
}
void reviewQueue(bool full) {
    useFullQueue = full;
    rxFeed("M3900\n");
    try {
        for (int visit = 0; visit < 1100; ++visit) canonicalLoop();
        assert(false && "M112 never arrived at emergencyStop");
    } catch (const EmergencyReached&) {
        const unsigned expectedG1 = full ? REVIEW_AFTER_FULL : 0;
        const unsigned expectedTick = full || REVIEW_SYNCHRONOUS ? 1000 : 3;
        assert(dispatchedCommands == expectedG1 && reviewTicks == expectedTick);
        std::printf("queue=%s M112_at_virtual_ms=%u G1_dispatched_before_M112=%u\n",
                    full ? "full" : "empty", reviewTicks * 10, dispatchedCommands);
    }
}
"""

INDEX_TEST = r"""
    if (!std::strcmp(argv[1], "review-index")) {
        assert(BedMesh::reloadActive());
        GCode command;
        command.M = 3901;
        command.X = 256;
        command.Y = -1;
        Commands::executeGCode(&command);
        const auto point = zOffsetScan.settings().point;
        std::printf("point_write_requests=%u resulting_xy=(%u,%u)\n",
                    EEPROM::pointWrites, unsigned(point.x), unsigned(point.y));
        assert(EEPROM::pointWrites == 1);
        return 0;
    }
"""


def replace_one(source, anchor, update):
    assert source.count(anchor) == 1, anchor
    return source.replace(anchor, update)


def extract(repo, sha, dest):
    with tempfile.TemporaryFile() as tar:
        subprocess.run(["git", "-C", repo, "archive", sha, "Repetier", "tests"], stdout=tar, check=True)
        tar.seek(0)
        subprocess.run(["tar", "-xf", "-", "-C", dest], stdin=tar, check=True)


def queue(root, sha):
    base = sha == BASE
    tests = root / "tests"
    fixture = tests / "serial-protocol.cpp"
    cxx = fixture.read_text()
    cxx = replace_one(cxx, "namespace Commands {\nvoid commandLoop();", SCENARIO + "\nnamespace Commands {\nvoid commandLoop();")
    cxx = replace_one(cxx, "    ++periodicVisits;", "    ++periodicVisits;\n    tickReviewScan();")
    if base:
        source = (root / "Repetier/ZOffsetScan.cpp").read_text()
        wait = re.search(r"while \(::Calibration::zOffsetScanRunning\(\)\) \{\s*Commands::checkForPeriodicalActions\(Calibrating\);\s*\}", source).group()
        wait = wait.replace("::Calibration::zOffsetScanRunning()", "reviewPending")
        anchor = "void dispatchMachine(GCode* code) {"
        cxx = replace_one(cxx, anchor, anchor + "\n    if (code->M == 3900) { reviewPending = true; " + wait + " return; }")
    else:
        cxx = replace_one(cxx, "        hostZOffsetScan = true;", "        reviewPending = true;")
        cxx = replace_one(cxx, "return hostZOffsetScan;", "return reviewPending;")
    scenario = QUEUE_TEST.replace("REVIEW_AFTER_FULL", "2" if base else "1").replace("REVIEW_SYNCHRONOUS", "true" if base else "false")
    anchor = "void internalProgramSerialBoundary() {"
    cxx = replace_one(cxx, anchor, scenario + "\n" + anchor)
    anchor = 'else if (scenario == "queue") queueBackpressure();'
    cxx = replace_one(cxx, anchor, anchor + '\n    else if (scenario == "review-full") reviewQueue(true);\n    else if (scenario == "review-empty") reviewQueue(false);')
    fixture.write_text(cxx)
    runner = tests / "serial-protocol.py"
    source = runner.read_text()
    anchor = '        subprocess.run(compiler + [str(tests / "serial-protocol.cpp"), "-o", str(replay)], check=True)'
    runner.write_text(source[:source.index(anchor) + len(anchor)] + '\n        for case in ("review-empty","review-full"):\n            subprocess.run([replay, case], check=True, timeout=10)\n\nmain()\n')
    print(sha, flush=True)
    subprocess.run([sys.executable, "-B", runner], check=True)


def index(root):
    tests = root / "tests"
    fixture = tests / "z-offset-scan.cpp"
    anchor = '    if (!std::strcmp(argv[1], "eeprom-admission")) {'
    fixture.write_text(replace_one(fixture.read_text(), anchor, INDEX_TEST + anchor))
    runner = tests / "z-offset-scan.py"
    source = replace_one(runner.read_text(), '"-std=c++11", "-O2"', '"-std=c++11", "-O2", "-fsanitize=float-cast-overflow"')
    anchor = '        subprocess.run([*compile_replay, str(executable)], check=True)'
    runner.write_text(source[:source.index(anchor) + len(anchor)] + '\n        subprocess.run([executable,"review-index"], check=True, timeout=10)\n\nmain()\n')
    result = subprocess.run([sys.executable, "-B", runner], text=True, capture_output=True,
                            env=dict(os.environ, UBSAN_OPTIONS="halt_on_error=0"), check=True)
    diagnostics = [line.split("runtime error: ", 1)[1] for line in result.stderr.splitlines() if "runtime error: " in line]
    assert len(diagnostics) == 2, result.stderr
    assert diagnostics[0].startswith("256 ") and diagnostics[1].startswith("-1 "), diagnostics
    print(*diagnostics, sep="\n")
    print(result.stdout.strip())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Pass a git checkout containing both pinned commits.")
    repo = str(Path(sys.argv[1]).resolve())
    for sha in (BASE, HEAD):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            extract(repo, sha, root)
            queue(root, sha)
            if sha == HEAD:
                index(root)
