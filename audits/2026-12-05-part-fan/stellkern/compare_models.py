#!/usr/bin/env python3
"""Compare a two-pulse candidate against fixed-period PWM, without a printer.

The 256 us nominal quantum comes from Repetier/HAL.cpp at firmware commit
52a7fe0366c1f42452274caff6aae19ecb1bd30c: Timer0 /64, OCR0B += 64,
16 MHz. The schedules below are research candidates, not an AVR replay.
Uses Python 3 standard library only. Prints a deterministic test report.
"""

from bisect import bisect_left
from collections import Counter
from math import expm1, isclose
from statistics import median

TICK = 256e-6
VS = 24.0
SLOTS = 256
# The candidate core interpolates these five S anchors over S=1..255.
ANCHORS = (1, 65, 128, 192, 255)
LAYOUTS = ((1, 220), (0.25, 47), (3, 470))  # ohms, microfarads


def intervals(mode, q):
    if mode == 'PWM':
        return ((True, q), (False, SLOTS - q))
    if q <= 64:
        a, b = q, 0
    elif q <= 128:
        a, b = 64, q - 64
    else:
        a, b = (q + 1) // 2, q // 2
    return ((True, a), (False, 128 - a), (True, b), (False, 128 - b))


def check_masks():
    for mode in ('PWM', 'split'):
        previous = set()
        for q in range(SLOTS + 1):
            mask = set()
            phase = 0
            for high, count in intervals(mode, q):
                if high:
                    mask.update(range(phase, phase + count))
                phase += count
            assert phase == SLOTS and len(mask) == q and previous <= mask
            previous = mask


class Load:
    """One-state connector model; separated source in OFF, no motor state.

    'R' is a resistor. 'I' is a constant current sink floored at zero
    terminal voltage, so the off-state flow is nonlinear at depletion.
    Rated current is only the label for these artificial models.
    """

    def __init__(self, kind, ma, resistance, microfarads, k):
        self.step = TICK * k
        current = ma * 0.001
        cap = microfarads * 1e-6
        resistance_load = VS / current
        self.current_sink = kind == 'I'
        self.drop_per_second = current / cap
        if self.current_sink:
            self.full = VS - resistance * current
            tau_on = resistance * cap
        else:
            self.full = VS * resistance_load / (resistance + resistance_load)
            tau_on = resistance * resistance_load / (resistance + resistance_load) * cap
        tau_off = resistance_load * cap
        self.coefficients = {}
        for high, tau, target in ((True, tau_on, self.full), (False, tau_off, 0.0)):
            for bins in range(SLOTS + 1):
                dt = bins * self.step
                if self.current_sink and not high:
                    self.coefficients[high, bins] = 1.0, -dt * self.drop_per_second, 0, 0
                else:
                    gain = -expm1(-dt / tau)
                    # U'=A*U+B; integral U dt = M*U+N.
                    self.coefficients[high, bins] = (1.0 - gain, target * gain,
                                                     tau * gain, target * (dt - tau * gain))

    def stationary(self, schedule):
        # Whole-frame map is max(L,A*v+B), where L also handles the sink
        # discharging to zero before the next ON interval.
        a, b, low = 1.0, 0.0, 0.0
        for high, bins in schedule:
            alpha, beta, _, _ = self.coefficients[high, bins]
            a, b = alpha * a, alpha * b + beta
            low = max(0.0, alpha * low + beta)
        return max(low, b / (1.0 - a)) if a < 1.0 else low

    def wave(self, mode, q):
        schedule = intervals(mode, q)
        v = initial = self.stationary(schedule)
        area = 0.0
        trace = []
        for high, bins in schedule:
            if not bins:
                continue
            start = v
            alpha, beta, m, n = self.coefficients[high, bins]
            if self.current_sink and not high:
                active = min(bins * self.step, v / self.drop_per_second)
                area += active * (v - 0.5 * self.drop_per_second * active)
            else:
                area += m * v + n
            v = max(0.0, alpha * v + beta)
            # Exact phase-boundary sample from the start of the interval.
            for i in range(bins):
                ai, bi, _, _ = self.coefficients[high, i]
                trace.append(max(0.0, ai * start + bi))
        assert len(trace) == SLOTS and isclose(v, initial, abs_tol=1e-8)
        return area / (self.step * SLOTS), trace


def curve(load, mode):
    previous = [0.0] * SLOTS
    means = []
    for q in range(SLOTS + 1):
        mean, trace = load.wave(mode, q)
        assert all(v + 1e-8 >= old for v, old in zip(trace, previous))
        assert not means or mean + 1e-8 >= means[-1]
        previous = trace
        means.append(mean)
    assert abs(means[0]) < 1e-7 and isclose(means[-1], load.full)
    return means


def rounded_div(value, denominator):
    return (value + denominator // 2) // denominator


def voltage_error(means, s_nodes, low=1, high=256):
    """Nearest q at supplied voltage nodes, linear q interpolation between.

    True stationary model voltages serve as ideal calibration measurements.
    The error is a percentage of the active voltage span, not of VS.
    """
    span = means[high] - means[low]
    q_nodes = []
    for s in s_nodes:
        target = means[low] + (s - 1) * span / 254
        pos = bisect_left(means, target, low, high + 1)
        candidates = [i for i in (pos - 1, pos) if low <= i <= high]
        q_nodes.append(min(candidates, key=lambda i: abs(means[i] - target)))
    q_nodes[0], q_nodes[-1] = low, high
    if len(s_nodes) == 2:
        # Match makeLinear() in the C++ core: round the three interior anchor
        # levels, then interpolate from those anchors when processing a request.
        s_nodes = ANCHORS
        q_nodes = [low + rounded_div((high - low) * (s - 1), 254) for s in s_nodes]
    error = 0.0
    for i, (s0, s1) in enumerate(zip(s_nodes, s_nodes[1:])):
        q0, q1 = q_nodes[i:i + 2]
        for s in range(s0, s1 + 1):
            q = q0 + rounded_div((s - s0) * (q1 - q0), s1 - s0)
            error = max(error, abs((means[q] - means[low]) / span - (s - 1) / 254))
    return 100 * error


def numeric_crosscheck():
    """Independent midpoint integration of C*dV/dt, with no transfer maps.

    Use a warm-up period from the discharged state. In these two nonzero
    duty cases the first ON interval alone exceeds 200 charge time constants.
    """
    rs, cap, k = 1.0, 220e-6, 3
    for kind in ('R', 'I'):
        for mode, q in (('PWM', 64), ('split', 65)):
            ma = 200
            amps = ma / 1000
            equivalent_r = VS / amps
            v = 0.0
            for _ in range(2):
                integral = 0.0
                for high, bins in intervals(mode, q):
                    duration = bins * k * TICK
                    steps = max(1, round(duration / 2e-6))
                    h = duration / steps
                    def slope(voltage):
                        source = (VS - voltage) / rs if high else 0.0
                        sink = amps if kind == 'I' else voltage / equivalent_r
                        return (source - sink) / cap
                    for _ in range(steps):
                        midpoint = max(0.0, v + 0.5 * h * slope(v))
                        integral += midpoint * h
                        v = max(0.0, v + h * slope(midpoint))
            estimate = integral / (k * TICK * SLOTS)
            analytical, _ = Load(kind, ma, rs, cap * 1e6, k).wave(mode, q)
            assert abs(estimate - analytical) < 0.0001, (estimate, analytical)


def analyze():
    check_masks()
    numeric_crosscheck()
    print('24 V source; 7 Timer0 divisors x 3 Rsource/C combinations x 2 current labels x 2 load models.')
    print('Rsource/C[µF]: 1/220, 0.25/47, 3/470; load labels 50, 200 mA at 24 V.')
    print('Each point is a stationary model solution. No noise, fan, rotor, or bench measurements.')
    print('Example 1 ohm, 220 µF, k=3; errors are % of voltage span q=1..256.')
    print('load    mode    V[q=64]  V[q=65]  max err 2pt  max err 5pt')
    rows = {'PWM': [], 'split': []}
    winners = Counter()
    cases = 0
    profiled = []
    selection = {}
    for r, c in LAYOUTS:
        for kind in ('R', 'I'):
            for ma in (50, 200):
                for k in range(1, 8):
                    load = Load(kind, ma, r, c, k)
                    curves = {mode: curve(load, mode) for mode in rows}
                    assert all(isclose(a, b, abs_tol=1e-9) for a, b in zip(curves['PWM'][:65], curves['split'][:65]))
                    for mode, means in curves.items():
                        two = voltage_error(means, (1, 255))
                        five = voltage_error(means, ANCHORS)
                        jump = means[65] - means[64]
                        rows[mode].append((two, five, jump, kind, ma, k, r, c))
                        if (r, c, k) == (1, 220, 3):
                            print(f'{kind}{ma:<4}   {mode:<6} {means[64]:8.4f} {means[65]:8.4f} {two:11.2f} {five:12.2f}')
                    pwm = curves['PWM']
                    # Compare two plausible design objectives on the SAME fixed q
                    # interval and hypothetical load. No real fan is being tuned.
                    summary = (k, pwm[159] - pwm[1], voltage_error(pwm, ANCHORS, 1, 159))
                    selection.setdefault((kind, ma, r, c), []).append(summary)
                    if (r, c) == (1, 220) and k in (3, 5):
                        lo, hi = (1, 159) if k == 3 else (90, 192)
                        profiled.append((kind, ma, k, lo, hi, pwm[lo], pwm[hi],
                                         voltage_error(pwm, (1, 255), lo, hi),
                                         voltage_error(pwm, ANCHORS, lo, hi)))
                    diff = rows['split'][-1][1] - rows['PWM'][-1][1]
                    winners['split' if diff < -1e-8 else 'PWM' if diff > 1e-8 else 'tied'] += 1
                    cases += 1
    print(f'{cases} cases per schedule; q=0..256; 256 corresponding phase samples per q checked for monotonicity.')
    print('Exact mask nesting and scalar order-preserving flow extend the phase checks to each complete bin.')
    for mode, results in rows.items():
        for i, name, unit in ((0, 'max error 2pt', '% span'), (1, 'max error 5pt', '% span'), (2, '64->65 step', 'V')):
            largest = max(results, key=lambda row: row[i])
            print(f'{mode:5} {name:15} min={min(x[i] for x in results):.3f}, median={median(x[i] for x in results):.3f}, max={largest[i]:.3f} {unit}; worst (load,mA,k,Rs,CµF)={largest[3:]}')
    print(f'Smaller 5-point error count: PWM={winners["PWM"]}, split={winners["split"]}, tied={winners["tied"]}.')

    print('Nominal ranges, single PWM, 1 ohm, 220 µF, 24 V; values are synthetic, NOT v2 adapter voltages.')
    print('load/mA  k    q range         Umin      Umax     max err 2pt    max err 5pt')
    for kind, ma, k, lo, hi, low_v, high_v, e2, e5 in profiled:
        print(f'{kind}{ma:<4}    {k}    {lo:3}..{hi:<3}    {low_v:8.4f}  {high_v:8.4f}      {e2:8.3f}%       {e5:8.3f}%')
    print('Profile q=1..159, Rsource/C=1/220 and 3/470; select k by candidate voltage objectives.')
    print('load/mA  Rs      C   max-span k / span in V   min-error k / max 5pt error in % span')
    for (kind, ma, rs, cap), options in selection.items():
        if cap == 47:
            continue
        span = max(options, key=lambda pick: pick[1])
        err = min(options, key=lambda pick: pick[2])
        print(f'{kind}{ma:<4}   {rs:3}    {cap:3}       {span[0]}       {span[1]:7.3f}              {err[0]}       {err[2]:7.3f}')
    print('Four independent time-domain midpoint integrations agreed with analytical means to <0.1 mV.')


if __name__ == '__main__':
    analyze()
