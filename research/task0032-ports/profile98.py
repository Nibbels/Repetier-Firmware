"""Factory X and E, F5880, 100% feed. Bound a family of rounded moves.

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
#include "MotionNumericDomain.h"
#include "FastRoot98.h"
#include "PreparedDirectProfile.h"
#include "ExactQueuedPeriod.h"
#include "PhysicalEClock.h"
#include "ExtrusionCompensation.h"
""" + function("MotionPlanner.cpp", "static float paceShortMove(") + "\n" + function(
        "StepExecutor.cpp", "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {"
    ) + r"""
int main() {
    assert(MOVE_CACHE_LOW == 10 && LOW_TICKS_PER_MOVE == 250000);
    const unsigned steps[] = {140,280,560,128,256,512};
    const unsigned ticks[] = {72,36,18,79,40,20};
    for (unsigned j = 0; j < 6; ++j)
        assert(PhysicalEClock::prepareInterval(25, float(steps[j])) == ticks[j]);
    assert(ExtrusionCompensation::unitsPerStep == 8388608);
    assert(ExtrusionCompensation::prepareRatio(0.05f) == 419430);
    const float mm = 1.0f / XYAXIS_STEPS_PER_MM;
    assert(MotionNumericDomain::bits(mm) == 0x3bd70a95);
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
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-ffp-contract=off",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(root), "-I", str(here),
                        "profile.cpp", "-o", "profile"], cwd=here, check=True)
        rows = [tuple(map(int, s.split())) for s in
                subprocess.check_output([here / "profile"], text=True).splitlines()]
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


def bounds(family, lead, ratio):
    # Exact suffix invariant in units of 1/(10 B UNIT) pulse. Never credit
    # the gap between lines or the gap immediately before the last booking.
    unit = 10 * B * UNIT

    def scan(line, incoming):
        n, e, period = line
        total = peak = 0
        for step in range(1, n + 1):
            booking = ((step*e + n-1)//n - ((step-1)*e + n-1)//n)
            demand = 10 * B * (UNIT + ratio) * booking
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
    pending = lead + 1 + (burst + 9 * (F + B) * UNIT) // unit
    assert pending < 16383
    return pending, F + (pending - 1) * B, F + pending * B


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


def check(checkout):
    data = periods(checkout)
    print("REQUEST", data)
    calibration()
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


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Pass the qualified checkout with assertions enabled")
    check(Path(sys.argv[1]).resolve())
