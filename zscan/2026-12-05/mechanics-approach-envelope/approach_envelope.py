#!/usr/bin/env python3
"""Independent static ideal-elastic stress control for ScanApproachBudget.h.

Not a linked firmware execution and not a measured printer safety bound.
"""
import json

LIMIT = 8000
RESERVE = 512
ABS_LIMIT = 10000
CALIBRATIONS = (1280, 8000, 12000)
STIFFNESSES = (32.768, 65.536, 100, 131.072, 140, 150, 160, 200, 300)

def approach_budget(steps_per_mm, digits=0, idle=0, requested=100000):
    relative = LIMIT - abs(digits - idle)
    absolute = ABS_LIMIT - abs(digits)
    remaining = min(relative, absolute) - RESERVE
    if remaining <= 0 or steps_per_mm <= 0 or steps_per_mm > 1000000 or requested <= 0:
        return 0
    return min(int(steps_per_mm * (float(remaining) / 131072.0)), requested)

def run():
    rows = []
    for spm in CALIBRATIONS:
        # ScanSettings.cpp: fast approach = -0.02 mm, requested=three times that.
        requested = -3 * int(spm * -0.02)
        steps = approach_budget(spm, requested=requested)
        travel_um = 1000.0 * steps / spm
        for stiffness in STIFFNESSES:
            load = stiffness * travel_um
            rows.append(dict(steps_per_mm=spm, requested_steps=requested,
                             admitted_steps=steps, displacement_um=travel_um,
                             stiffness_digits_per_um=stiffness, load_digits=load,
                             relative_overload=load >= LIMIT,
                             absolute_overload=load >= ABS_LIMIT))
    assert all(not x["relative_overload"] for x in rows if x["stiffness_digits_per_um"] <= 131.072)
    assert all(x["relative_overload"] for x in rows if x["stiffness_digits_per_um"] >= 150)
    assert all(x["absolute_overload"] for x in rows if x["stiffness_digits_per_um"] >= 200)
    return {"scenario": "free-start full-engagement, linear elastic, perfect motion",
            "model_only": True, "relative_limit": LIMIT, "raw_limit": ABS_LIMIT,
            "reserve": RESERVE, "rows": rows}

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
