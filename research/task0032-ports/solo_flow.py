"""RF2000 Single #2992. Signed E arrivals on arbitrarily mixed short XY lines.

Supply the clean firmware checkout, then Arduino #2992. The response and
interior edge floors are conditional inputs from intervals --single.
This is a sufficient inequality, not a command restriction or release gate.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

BUILD = "357988099d0d52480b8ea785bb44b8549069eb46"
ARCHIVE = "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
IMAGE = "5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8"
BOARD = "RF2000-X44"
U = 1 << 23
Q = 1 << 20   # Allow one such unit of rounding error per E preparation.
AUTO = 419431
R = 4225
B = R + 38 * 64
D = R + 42 * 64
F = R + 129 + max(0, D - B) + D
EDGE = min(381 + 27, 386 + 25)
EDGE_E = min(469 + 27, 474 + 25)
UNIT = 10 * B * U


def qualify(checkout, archive):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=checkout, text=True).strip()

    assert git("rev-parse", "HEAD") == BUILD
    assert not git("status", "--porcelain", "--", "Repetier")
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE
    with zipfile.ZipFile(archive) as z:
        report = json.loads(z.read("summary.json"))
        assert report["sha"] == BUILD and not report["failures"]
        assert hashlib.sha256(z.read(BOARD + "/build/Repetier.ino.elf")).hexdigest() == IMAGE
        irq = json.loads(z.read("task0032/irq-cpu.json"))
        assert irq["boards"][BOARD]["17"]["conditionalOwnCpuBudget"]["elfSha256"] == IMAGE

    src = checkout / "Repetier"

    def body(file, signature, end="\n}"):
        text = (src / file).read_text()
        start = text.index(signature)
        return text[start:text.index(end, start) + len(end)]

    defaults = (src / "RFx000Defaults.h").read_text().splitlines()
    defines = [s for s in defaults if s.startswith(("#define MOVE_CACHE_LOW ",
               "#define LOW_TICKS_PER_MOVE ", "#define XYAXIS_STEPS_PER_MM "))]
    assert len(defines) == 3
    source = "\n".join(defines) + "\n" + r"""
#define RF_MICRO_STEPS_XY 32
#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "MotionNumericDomain.h"
#include "FastRoot98.h"
#include "ExactQueuedPeriod.h"
#include "PreparedDirectProfile.h"
#include "PhysicalEClock.h"
#include "ExtrusionCompensation.h"
#include "ExtrusionPlanner.h"
""" + body("MotionPlanner.cpp", "static float paceShortMove(") + "\n" + body(
        "StepExecutor.cpp", "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {"
    ) + "\n" + body("StepExecutor.h", "struct StepErrors {", "\n    };") + "\n"
    source += Path(__file__).with_suffix(".inc").read_text()
    with tempfile.TemporaryDirectory() as work:
        here = Path(work)
        (here / "avr").mkdir()
        (here / "avr/pgmspace.h").write_text("#define PROGMEM\n#define pgm_read_word(p) (*(p))\n")
        (here / "solo.cpp").write_text(source)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-ffp-contract=off",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(src), "-I", str(here),
                        "solo.cpp", "-o", "solo"], cwd=here, check=True)
        return subprocess.check_output([here / "solo"], text=True).splitlines()


def max_request(n, T, ratio):
    # Return floor of the sufficient bound on the Q20 grid, less one
    # unit for numerical error. Check the first excluded unit as well.
    # For no bookings the signed carry term has magnitude < 1+rho.
    # If already covered by plain spacing, the limiting case can only
    # come from E-bearing lines, which have a larger actual floor.
    lhs = 10 * B * (U + ratio)
    if 9 * (n - 1) * T * U >= lhs:
        T += EDGE_E - EDGE
    rhs = 9 * (n - 1) * T * U * Q
    limit = rhs // lhs - 1
    assert lhs * (limit + 1) <= rhs < lhs * (limit + 2)
    return limit


def envelope(limits, T, vmax, ratio):
    # Each complete line gets 0.9/B pulses per guaranteed CPU clock.
    # Sign s is whichever direction has continuous debt. For e signed
    # bookings and w = incoming minus outgoing base rounding residual,
    # s*e = s*(a + error + w), with |a| <= cap/Q and |w| < 1.
    # After removing (1+rho)*s*w, base and unrounded ECMP cost at most
    # (1+rho)*(cap+1)/Q for s*e >= 0, and -1 + (1+rho) otherwise.
    # This holds across changes of sign, flow and per-step ECMP ratio.
    suffix = prefix = inside = lead = families = slices = 0
    for n, cap in limits.items():
        assert 2 <= n <= 64 and 0 <= cap <= max_request(n, T, ratio)
        assert 10 * B * ratio <= 9 * (n-1) * T * U
        # A gain is either computed directly, or uses raw with
        # |raw-n| <= raw/8 after binary32 rounding and a <= 1.
        # 2^-16 relative guard covers subtraction, division and products.
        num = max(8 * cap, 9 * min(Q, cap))
        gain = (num * 20 * 65536 * 65537) // (8 * Q * n * 1000 * 65536)
        lead = max(lead, vmax * gain // 65536)
        # |e| < 1 + (cap + 1)/Q. No timing credit over a join.
        largest = (cap + Q) // Q
        assert largest < n
        for e in range(largest+1):
            families += 1
            counts = [(i*e+n-1)//n for i in range(n+1)]
            for i in range(1, n+1):
                # Book at i before primary rise i but after rise i-1.
                cost = 10 * B * (U + ratio)
                credit = 9 * (T + (EDGE_E - EDGE if e else 0)) * U
                suffix = max(suffix, cost*(e-counts[i-1]) - credit*(n-i))
                prefix = max(prefix, cost*counts[i] - credit*max(i-2, 0))
                for j in range(i, n+1):
                    inside = max(inside, cost*(counts[j]-counts[i-1]) - credit*max(j-i-1, 0))
                    slices += 1
    # Whole-line residuals telescope, leaving < 1 base step times
    # (1+rho). Charge the signed ECMP remainder once across all cuts.
    burst = max(inside, suffix + prefix + 10 * B * (U + ratio)) + UNIT
    excess = 1 + (burst + 9 * U * (F + B)) // UNIT
    pending = lead + excess
    assert 0 < pending < 16383
    return dict(pairs=families, slices=slices, lead=lead, excess=excess, pending=pending,
                follow=F+(pending-1)*B, drain=F+pending*B)


def check(lines):
    assert (B, F, EDGE, EDGE_E) == (6657, 11523, 408, 496)
    assert len(lines) == 6 and lines[2:4] == ["PHASE 89439", "SHORT 2438 280 12"]
    assert lines[4] == "SIGNED 78814 18674 18090"
    # Repeated n=9 with 1.5 requested steps each. Keep one base carry
    # (scaled by 1+rho) and one ECMP remainder for the entire cut.
    assert lines[5] == "CONTROLS 50 67 96"
    assert 3*Q//2 < max_request(9, 1072 + EDGE, AUTO)
    cap = 9*8*1568*32*U + 10*B*(2*U+AUTO)
    assert 50*UNIT <= cap < min(67,96)*UNIT
    print(*lines, sep="\n")
    for line, speed in zip(lines[:2], (98, 45), strict=True):
        tag, feed, ceiling, floor, cases = line.split()
        assert tag == "PERIOD" and int(feed) == speed and int(cases) == 41 * sum(n*(n+1) for n in range(2, 65))
        vmax, T = int(ceiling), int(floor) + EDGE
        assert (vmax, T) == ((14939, 1480) if speed == 98 else (6858, 2742))
        ratio = AUTO if speed == 98 else U
        limits = {n: max_request(n, T, ratio) for n in range(2 if speed == 98 else 7, 65)}
        print("CAP", speed, {n: limits[n] for n in (7, 8, 9, 10, 16, 17, 30, 31, 64)})
        result = envelope(limits, T, vmax, ratio)
        assert (result["pairs"], result["slices"], result["lead"], result["pending"]) == (
            (503, 505612, 59, 67) if speed == 98 else (470, 481843, 25, 37))
        print("MIXED", speed, result, "releaseProof=False")
        # Paired lengths 0.05, 0.0625, 0.11 and 0.20 mm, nominal E
        # 1/16 at 280 steps/mm. Add 1/256 step input tolerance.
        for pct in (100, 130):
            typical = {n: (half_microns * 280 * Q * pct + 3199999)//3200000 + Q//256
                       for half_microns, ns in ((100,(7,8)), (125,(9,10)), (220,(16,17)), (400,(30,31)))
                       for n in ns}
            result = envelope(typical, T, vmax, ratio)
            assert (result["lead"], result["pending"]) == {
                (98,100): (42,49), (98,130): (48,56),
                (45,100): (19,29), (45,130): (22,33),
            }[speed,pct]
            print("TYPICAL", speed, pct, result, "releaseProof=False")
            short = {n: typical[n] for n in (9,10)}
            print("SHORT_LIMIT", speed, pct, envelope(short, T, vmax, ratio), "releaseProof=False")
        if speed == 98:
            # n=9 with two bookings is real at command six. Even the
            # extra E edge credit cannot make this line pass alone.
            assert 10*B*2*(U+ratio) > 9*8*(1072+496)*U
            assert limits[9] > (35*Q)//32
            assert limits[7] < (7*Q*140)//800


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Supply clean firmware directory and Arduino #2992 archive with assertions enabled")
    check(qualify(*(Path(f).resolve() for f in sys.argv[1:])))
