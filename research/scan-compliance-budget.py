"""Illustrative scan approach budget, not calibrated or release-qualified.
All units: micrometres, seconds, corrected DMS digits.
A series-compliant bed reduces the static digit/displacement slope, not
necessarily the transient peak. No firmware limits are selected here.
"""
from math import floor, inf

HOTEND_UM_PER_DIGIT = 50 / 5500
OVERLOAD = 10000
CONTACT_DELTA = 33  # ZOS, HBS default 10

def static_slope(bed_um_per_digit):
    return 1 / (HOTEND_UM_PER_DIGIT + bed_um_per_digit)

def allowance(baseline, target, slope, uncertainty=0):
    # Both load polarities must be accommodated. target is an assumed
    # engineering ceiling, not the existing sensor-overload threshold.
    return max(0, target - abs(baseline) - CONTACT_DELTA - uncertainty) / slope

def speed_limit(allowance_um, latency_s, stop_um=0, uncertainty_um=0):
    return max(0, allowance_um-stop_um-uncertainty_um)/latency_s

def main():
    for compliance in (0, HOTEND_UM_PER_DIGIT/2, HOTEND_UM_PER_DIGIT):
        slope = static_slope(compliance)
        print(f"bed compliance {compliance*1000:.2f} um/1000 digits; {slope:.1f} digits/um; 20um: {20*slope:.0f} digits; 4um: {4*slope:.0f}")
        for baseline in (0, 5000, 7500):
            # Report a mathematical zero-uncertainty ceiling ONLY.
            available = allowance(baseline, OVERLOAD, slope)
            print(f"  baseline={baseline}: theoretical travel {available:.2f}um before absolute backstop; 0.154s: {speed_limit(available,.154)/1000:.3f}mm/s")
    # Independent checks of model units, monotonicity and sign symmetry.
    assert abs(static_slope(0)-110)<1e-10
    assert abs(static_slope(HOTEND_UM_PER_DIGIT)-55)<1e-10
    assert allowance(-7500,OVERLOAD,110)==allowance(7500,OVERLOAD,110)
    assert allowance(7500,OVERLOAD,110)<allowance(0,OVERLOAD,110)
    assert speed_limit(20,.154,20)==0
    assert speed_limit(20,.154,5,5)<speed_limit(20,.154)
    # Nominal increment throughput ignores movement, bus and settle costs.
    for rate in (6.5,8,11.5):
        old=0.020*rate/2
        synced=0.020*min(rate,8)
        print(f"ADC {rate:g}Hz: two conversions/increment {old:.3f}mm/s; one at 8Hz cap {synced:.3f}mm/s")
if __name__ == "__main__":
    main()
