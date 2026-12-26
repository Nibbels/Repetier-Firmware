"""Calibrated XY and E, F5880, 100% feed. Bound a family of rounded moves.

This is a conditional E service check. The arm-to-edge obligation remains
separate. No inference that the planner or machine reaches the rate limit.
"""

from pathlib import Path
import os
import subprocess
import sys
import tempfile

HZ = 16_000_000
UNIT = 1 << 23
R = 4225  # Shared RF2000, recomputed in timing and intervals
B = R + 38 * 64
D = R + 42 * 64
F = R + 129 + max(0, D - B) + D
RATIO = 419431  # 5% rounded up on the Q23 grid


def periods(checkout):
    """Use actual request conversion, geometry, pacing and period helpers."""
    root = checkout / "Repetier"
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() == (
        "ce532c78757fd675aa8905cb166600bee2ee52e3"
    )
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "tests", "Repetier"],
                                       cwd=checkout)
    subprocess.run([sys.executable, str(checkout / "tests/energy-period-exact.py")], check=True)

    def function(file, signature):
        source = (root / file).read_text()
        start = source.index(signature)
        return source[start:source.index("\n}", start) + 2]

    defaults = (root / "RFx000Defaults.h").read_text().splitlines()
    defines = [s for s in defaults if s.startswith(("#define MOVE_CACHE_LOW ",
               "#define LOW_TICKS_PER_MOVE ", "#define XYAXIS_STEPS_PER_MM "))]
    assert len(defines) == 3
    source = "\n".join(defines) + r"""
#define RF_MICRO_STEPS_XY 32
#include <cassert>
#include <cstdio>
#include <initializer_list>
#include "MotionNumericDomain.h"
#include "FastRoot98.h"
#include "PreparedDirectProfile.h"
#include "ExactQueuedPeriod.h"
#include "PhysicalEClock.h"
#include "ExtrusionCompensation.h"
#include "ExtrusionPlanner.h"
""" + function("MotionPlanner.cpp", "static float paceShortMove(") + "\n" + function(
        "StepExecutor.cpp", "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {"
    ) + r"""
#include "xy98.inc"
int main() {
    shortXY();
    assert(MOVE_CACHE_LOW == 10 && LOW_TICKS_PER_MOVE == 250000);
    const unsigned steps[] = {140,280,560,128,256,512};
    const unsigned ticks[] = {72,36,18,79,40,20};
    for (unsigned j = 0; j < 6; ++j)
        assert(PhysicalEClock::prepareInterval(25, float(steps[j])) == ticks[j]);
    assert(ExtrusionCompensation::unitsPerStep == 8388608);
    assert(ExtrusionCompensation::prepareRatio(0.05f) == 419430);
    const float mm = 1.0f / XYAXIS_STEPS_PER_MM;
    assert(MotionNumericDomain::bits(mm) == 0x3bd70a95);
    // 256 absolute Binary V2 E endpoints, initially zero. Use the same
    // rounding and carry as the actual host admission in Motion.cpp.
    for (unsigned j = 0; j < 3; ++j) {
        ExtrusionPlanner e;
        int net=0, low=8, high=0;
        for (int i=1; i<=256; ++i) {
            ExtrusionPlanner::Prepared r{};
            assert(e.prepareSteps({float(i/80.0),0}, 1, float(steps[j]), r));
            assert(r.steps > 0 && r.requestedSteps > 1);
            net += r.steps;
            if (r.steps < low) low=r.steps;
            if (r.steps > high) high=r.steps;
            const float scale = 20.0f * 65.536f;
            // Each length is tested with every actual request. The
            // sub-step smoothing case requires requestedSteps <= 1.
            for (int n : {30,31,1402}) {
                const float gain = (r.requestedSteps / n) * scale;
                assert(gain >= 0 && gain < (j==0 ? 77 : j==1 ? 153 : 306));
            }
            e.commitPrepared(r);
        }
        assert(net == (448 << j));
        assert(low == (j==0 ? 1 : j==1 ? 3 : 7));
        assert(high == (j==0 ? 2 : j==1 ? 4 : 7));
    }
    for (int f = 98; f <= 99; ++f) {
        float feed = 0;
        assert(MotionNumericDomain::scaleFeedrate(float(60*f), 100, 0, feed));
        const int lengths[] = {30,31,1402};
        for (int n : lengths) {
            const float dx = n * mm;
            for (int depth = 0; depth <= 40; ++depth) {
                const float distance = depth < MOVE_CACHE_LOW ? sqrtf(dx*dx) : fastGeometryUpperRoot(dx*dx);
                assert(distance > 4.0f/280.0f);
                const float time = paceShortMove(16000000.0f * distance / feed, depth);
                int32_t d;
                assert(MotionNumericDomain::timerTicks(time/n, d) && d >= 512 && d <= 65535);
                const uint16_t q = uint16_t(PreparedDirectProfile::ceilEnergyPeriod(uint16_t(d)));
                const bool extra = !(q & 1) && uint16_t(uint32_t(q)*d) != uint16_t(32000000UL);
                const uint16_t rate = (q >> 1) - extra;
                assert(rate == 16000000UL / d && rate <= 31250);
                printf("%d %d %d %d %u %u\n", f,n,depth,int(d),unsigned(rate),
                       unsigned(queuedEnergyPeriod(uint16_t(2*rate))));
            }
        }
    }
}
"""
    with tempfile.TemporaryDirectory() as work:
        here = Path(work)
        (here / "avr").mkdir()
        (here / "avr/pgmspace.h").write_text("#define PROGMEM\n#define pgm_read_word(p) (*(p))\n")
        (here / "profile.cpp").write_text(source)
        (here / "xy98.inc").write_text(Path(__file__).with_name("xy98.inc").read_text())
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-ffp-contract=off",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(root), "-I", str(here),
                        "profile.cpp", "-o", "profile"], cwd=here, check=True)
        raw = subprocess.check_output([here / "profile"], text=True).splitlines()
    xy = [tuple(map(int, s.split()[1:])) for s in raw if s.startswith("XY ")]
    assert len(xy) == 189
    grid(xy)
    rows = [tuple(map(int, s.split())) for s in raw if not s.startswith("XY ")]
    assert len(rows) == 246
    result = {}
    for speed in (98, 99):
        for n in (30, 31, 1402):
            data = [(d, rate, period) for v, m, depth, d, rate, period in rows
                    if v == speed and m == n]
            assert len(data) == 41
            assert all((period - 1)*rate < HZ <= period*rate for d, rate, period in data)
            result[speed, n] = min(d for d, r, p in data), max(r for d, r, p in data), min(p for d, r, p in data)
    return result


def required(n, e, ratio, block=B):
    # At most e base bookings and e*ratio/UNIT extra on average. Charge
    # one more once per cut window for the continuous signed remainder.
    demand = 10 * block * e * (UNIT + ratio)
    service = 9 * (n - 1) * UNIT
    period = (demand + service - 1) // service
    assert (period - 1) * service < demand <= period * service
    return period


def bounds(family, lead, ratio, block=B, first=F):
    # Exact suffix invariant in units of 1/(10 B UNIT) pulse. Never credit
    # the gap between lines or the gap immediately before the last booking.
    unit = 10 * block * UNIT

    def scan(line, incoming):
        n, e, period = line
        total = peak = 0
        for step in range(1, n + 1):
            booking = ((step*e + n-1)//n - ((step-1)*e + n-1)//n)
            demand = 10 * block * (UNIT + ratio) * booking
            gap = 9 * period * UNIT if step > 1 else 0
            peak = max(peak, incoming + demand)
            incoming = max(0, incoming - gap) + demand
            total += demand - gap
        assert total <= 0
        return incoming, peak

    carry = max(scan(line, 0)[0] for line in family)
    values = [scan(line, carry) for line in family]
    assert max(v for v, _ in values) <= carry
    burst = max(p for _, p in values) + (unit if ratio else 0)
    pending = lead + 1 + (burst + 9 * (first + block) * UNIT) // unit
    assert pending < 16383
    return pending, first + (pending - 1) * block, first + pending * block


def calibration():
    """Invert the per-line inequality at both periods for all four links."""
    from domain import service

    for name, response in (("RF1000", 4096), ("RF2000-X44", R),
                           ("RF2000", 4673), ("RF2000v2", 4673)):
        for ticks in ((79, 40, 20) if name.endswith("v2") else (72, 36, 18)):
            block, _ = service(response, ticks)
            caps = []
            for t, ratio in ((1072, RATIO), (2179, RATIO), (2179, UNIT)):
                top = 9 * 29 * t * UNIT // (10 * block * (UNIT + ratio))
                assert required(30, top, ratio, block) <= t < required(30, top + 1, ratio, block)
                caps.append(top)
            print("BASE_CAP", name, ticks, caps)


def grid(xy):
    """Sufficient per-line limits, not rejection limits of the firmware.

    Use the worst over every secondary count, E calibration, admissible
    E count and occupancy at this XY count. No inter-line spacing credit.
    """
    from domain import service
    from edge_floor import EXTRA

    for micro in (16, 32, 64):
        rows = [(n, d, v, t) for step, n, d, v, t in xy if micro == step]
        assert [r[0] for r in rows] == list(range(2, 65))
        assert all(HZ//d == v <= 31250 and (t-1)*v < HZ <= t*v for n, d, v, t in rows)
        print("XY_MIN", micro, min(d for _, d, _, _ in rows), max(v for _, _, v, _ in rows),
              min(t for _, _, _, t in rows))
        for name, response in (("RF1000", 4096), ("RF2000-X44", R),
                               ("RF2000", 4673), ("RF2000v2", 4673)):
            for ticks in ((79, 40, 20) if name.endswith("v2") else (72, 36, 18)):
                block, first = service(response, ticks)
                for ratio in (RATIO, UNIT):
                    caps, family = {}, []
                    for n, _, _, period in rows:
                        t = period + EXTRA
                        cap = 9 * (n-1) * t * UNIT // (10 * block * (UNIT + ratio))
                        assert 0 <= cap < n - 1
                        assert required(n, cap, ratio, block) <= t < required(n, cap+1, ratio, block)
                        caps[n] = cap
                        family.extend((n, e, t) for e in range(1, cap+1))
                    # Lead is additive. Show the excess above a separately
                    # established maximum lead. The same 1-step remainder
                    # charge is kept even at the full compensation ratio.
                    excess = bounds(family, 0, ratio, block, first)[0]
                    assert 0 < excess <= 7  # cross-check admission.inc
                    print("XY_CAP", name, micro, ticks, ratio, len(family), excess,
                          [caps[n] for n in (7, 8, 15, 16, 30, 31, 38, 61, 64)],
                          "releaseProof=False")


def edge_service(data):
    """Interior edges only. Keep the missing cross-segment gap uncharged."""
    from domain import service
    from edge_floor import EXTRA

    assert EXTRA == 496
    for ticks, counts, gain in ((72,(1,2),76), (36,(3,4),152), (18,(7,),305)):
        block, first = service(R, ticks)
        family = []
        lead = 0
        for n in (30,31,1402):
            _, maximum, nominal = data[98,n]
            assert nominal >= 1072
            lead = max(lead, maximum * gain // 65536)
            for e in counts:
                assert required(n, e, RATIO, block) <= nominal + EXTRA
                family.append((n, e, nominal + EXTRA))
        lag = bounds(family, lead, RATIO, block, first)
        threshold = required(30, max(counts), RATIO, block)
        limit = (9 * 29 * (1072+EXTRA) * UNIT) // (10 * block * (UNIT+RATIO))
        assert required(30, limit, RATIO, block) <= 1072+EXTRA
        assert required(30, limit+1, RATIO, block) > 1072+EXTRA
        reserve = 1 - block * max(counts) * (UNIT + RATIO) / (29 * (1072 + EXTRA) * UNIT)
        assert reserve >= 0.1
        print("EDGE_SERVICE", ticks, block, first, threshold, limit, reserve, lead, lag,
              "releaseProof=False")
    assert required(30,7,RATIO,block) > 1072
    assert required(30,7,UNIT,block) > 1072+EXTRA


def check(checkout):
    data = periods(checkout)
    print("REQUEST", data)
    calibration()
    edge_service(data)
    assert (R, B, F) == (4225, 6657, 11523)
    assert required(30, 4, RATIO) == 1072
    assert required(30, 4, 0) == 1021
    assert required(30, 4, UNIT) == 2041
    assert required(30, 4, RATIO, B + 64) > 1072
    assert required(30, 4, RATIO, B + 28) > 1072
    assert required(30, 5, RATIO) > 1072
    assert data[99, 30][2] < required(30, 4, RATIO)
    # Measured 256-move stream has a separate approach and a supply
    # ceiling on the short moves. Hold both reported floors as premises.
    for name, ratio, limit in (("paced", UNIT, 2179), ("unthrottled", RATIO, 0)):
        family = []
        lead = 0
        for n, gain in ((1402, 3), (30, 152), (31, 147)):
            _, rate, floor = data[98, n]
            if n != 1402 and limit:
                floor = max(floor, limit)
                rate = min(rate, 7344)
            lead = max(lead, rate * gain // 65536)
            for e in (3, 4):
                assert floor >= required(n, e, ratio)
                family.append((n, e, floor))
        print("FAMILY", name, "lead", lead, "pending,follow,drain", bounds(family, lead, ratio),
              "releaseProof=False")


def linked_fade(checkout, archive):
    """Repeat the owner's rounding gate on the exact archived helper bodies."""
    import hashlib
    import zipfile
    from packet_check import ZIP

    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == ZIP
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "tools"], cwd=checkout)
    sys.path[:0] = [str(checkout / "tools/task0032"), str(checkout / "tools/avr-motion-diagnostics")]
    import linked_motion
    from ecmp_rounding_proof import review_ecmp_rounding
    from ecmp_float_linked import replay_ecmp_math

    with zipfile.ZipFile(archive) as z:
        for name in ("RF2000-X44", "RF1000", "RF2000", "RF2000v2"):
            img = linked_motion.Image(archive, name)
            proof = review_ecmp_rounding(img, z.read(name + "/disassembly.txt").decode())
            run = replay_ecmp_math(linked_motion, img)
            assert len(proof["helperBlocks"]) == 7
            assert (run["conversionInputs"], run["geometryRatioPairs"]) == (701, 637)
            assert proof["maximumAutomaticFadePublication"] == run["maximumObservedRatioUnits"] == 419430 < RATIO
            print("FADE", name, proof["maximumAutomaticFadePublication"], "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("Pass the qualified checkout and optionally the #2988 ZIP with assertions enabled")
    root = Path(sys.argv[1]).resolve()
    check(root)
    if len(sys.argv) == 3:
        linked_fade(root, Path(sys.argv[2]).resolve())
