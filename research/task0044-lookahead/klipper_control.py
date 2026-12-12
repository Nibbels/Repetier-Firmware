"""Isolate XY rounding in Klipper's host lookahead. Python 3, no downloads.

Pass the root of a clean https://github.com/Klipper3d/klipper checkout at
9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247. Only the two SHA-256-verified
source files below are needed. Do not copy upstream files into this repo.

This exercises accepted Cartesian requests, not the parser, axis-specific
limits, PA filtering, step generation, buffer starvation or printer hardware.
The artificial input grid is a negative control, not a Klipper setting.
"""
import argparse
import hashlib
import math
from pathlib import Path
from types import SimpleNamespace


def source(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Different upstream source: {path}")
    return data.decode("utf-8").splitlines(keepends=True)


def load(root):
    tool = source(root / "klippy/toolhead.py",
                  "911d675604003f9cffc1356562de17c85c9bead3d744e53922a0d77d5dee1e3b")
    extruder = source(root / "klippy/kinematics/extruder.py",
                      "a38c3fb0f7c658fab4f2a52de1f633141bb4ba935c2925e84099871748ce6ef5")
    # Use Move and LookAheadQueue unchanged, plus two methods in isolation.
    # Neither import a module from the supplied directory nor run its setup.
    scope = {"math": math, "__name__": "pinned_planner"}
    code = ("".join(tool[11:195]) + "\nclass Limits:\n" + "".join(tool[533:537])
            + "\nclass Extruder:\n    instant_corner_v = 1.0\n"
            + "".join(extruder[235:240]))
    exec(compile(code, "<verified Klipper planner sections>", "exec"), scope)
    return SimpleNamespace(**scope)


def position(i, offset, mode):
    u = 0.05 * i / math.sqrt(2)
    xy = [10.0 + u, 10.0 + offset + u]
    if mode == "decimal3":
        xy = [round(x, 3) for x in xy]
    elif mode == "forced-grid":
        xy = [round(x * 152.38) / 152.38 for x in xy]
    return xy + [0.0, 0.002 * i]


def simulate(k, offset, mode, initial_fill):
    tool = SimpleNamespace(max_accel=1000., max_velocity=60.,
                           square_corner_velocity=5., min_cruise_ratio=0.5,
                           extra_axes=[k.Extruder()])
    k.Limits._calc_junction_deviation(tool)
    queue = k.LookAheadQueue()
    if initial_fill:
        queue.set_flush_time(k.BUFFER_TIME_HIGH)
    done = []
    previous = position(0, offset, mode)
    for i in range(1, 501):
        target = position(i, offset, mode)
        if queue.add_move(k.Move(tool, previous, target, 60.)):
            done.extend(queue.flush(lazy=True))
        previous = target
    done.extend(queue.flush())
    if len(done) != 500 or done[0].start_v or done[-1].end_v:
        raise ValueError("Incomplete motion")
    duration = sum(m.accel_t + m.cruise_t + m.decel_t for m in done)
    v = [m.start_v for m in done] + [done[-1].end_v]
    valleys = sum(b + 1e-5 < min(a, c) for a, b, c in zip(v, v[1:], v[2:]))
    return duration, v, valleys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("klipper", type=Path)
    k = load(parser.parse_args().klipper)
    print("mode offset_mm seconds max_junction_mm_s strict_valleys")
    for mode in ("exact", "decimal3", "forced-grid"):
        for offset in (0., 0.001):
            t, v, dips = simulate(k, offset, mode, False)
            if (t, v, dips) != simulate(k, offset, mode, True):
                raise ValueError("Initial and steady-state queue results differ")
            if offset == 0.:
                reference = v
            print(f"{mode} {offset:.3f} {t:.9f} {max(v):.6f} {dips}")
            if offset:
                diff = max(abs(x - y) for x, y in zip(v, reference))
                print(f"  max absolute junction difference: {diff:.6g} mm/s")
                if mode == "forced-grid":
                    if dips != 76 or diff < 40:
                        raise ValueError("Negative control lost its sensitivity")
                elif dips or diff > 1e-9:
                    raise ValueError("Unexpected dependence on start offset")


if __name__ == "__main__":
    main()
