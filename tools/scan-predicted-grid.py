#!/usr/bin/env python3
"""Actual-source repeated point/ADC grid experiment, request caps only.

The previously measured height is a predictor, not a clearance bound.
The independent path oracle uses the synthetic true surface and stops a
counterfactual traverse at an intersecting edge; it is NOT firmware logic.
"""
import csv
from collections import defaultdict
import itertools
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "Repetier"
TESTS = ROOT / "tests"

# mode, landing penetration or step cap, half-width of local zone (steps)
POLICIES = (("old",0,0), ("aim",8,0), ("aim",16,0), ("aim",32,0),
            ("zone",8,64), ("zone",16,64), ("zone",32,64), ("zone",16,32))
SHAPES = ("flat", "rising", "falling", "saddle", "checker")


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def instrument_probe(s):
    anchor = """    const int32_t requested = fine ? -int32_t(probeSettings().slowApproachSteps)
                                   : -3L * probeSettings().fastApproachSteps;"""
    return replace(s, anchor, anchor.replace("const int32_t", "int32_t") + """
    // Research only. The previous completed point provides a prediction,
    // never admission. Do not enlarge the ordinary request.
    if (!fine && lastProbeZ_) {
        long cap = requested;
        const long anchor = lastProbeZ_;
        if (researchPolicy == "aim") {
            const long aim = anchor - researchCap;
            if (currentZ > aim)
                cap = RMath::min(cap, currentZ - aim);
        } else if (researchPolicy == "zone") {
            const long upper = anchor + researchBand;
            if (currentZ > upper)
                cap = RMath::min(cap, currentZ - upper);
            else if (currentZ >= anchor - researchBand)
                cap = RMath::min(cap, researchCap);
        }
        assert(cap > 0 && cap <= requested);
        researchCaps += cap < requested;
        requested = int32_t(cap);
    }""")


def fixture(s):
    s = replace(s, '#include "probe.inc"', r'''// Test-only predictors have no plant access. Shape is an independent oracle.
static const std::string researchPolicy = std::getenv("RFX_GRID_POLICY");
static const std::string researchShape = std::getenv("RFX_GRID_SHAPE");
static const long researchCap = std::atol(std::getenv("RFX_GRID_CAP"));
static const long researchBand = std::atol(std::getenv("RFX_GRID_BAND"));
static unsigned researchCaps = 0;
static long researchMinGap = 32767;
static int researchHeight(int i) {
    const int x = i / 10;
    const int y = x % 2 ? 9 - i % 10 : i % 10;
    if (researchShape == "rising") return -640 + 8*(x-5) + 12*(y-5);
    if (researchShape == "falling") return -640 - 8*(x-5) - 12*(y-5);
    if (researchShape == "saddle") return -640 + 3*(x-4)*(y-4);
    if (researchShape == "checker") return -640 + ((x+y)%2 ? 40 : -40);
    return -640;
}
#include "probe.inc"''')
    s = replace(s, "        target = (profile ? -640 : -1600) + offset + (i % 10 - 5) * 8 + (i / 10 - 5) * 6;",
        """        assert(profile);
        const int nextTarget = researchHeight(i) + offset;
        if (i) {
            // Along an edge the chosen nominal surfaces are linear.
            // A hidden ridge deliberately violates that assumption.
            long peak = std::max(target, nextTarget);
            if (researchShape == "hidden-ridge" && i == 1)
                peak += 300;
            const long gap = Printer::zMotion.position - peak;
            researchMinGap = std::min(researchMinGap, gap);
            if (gap <= 0) {
                std::printf("\\nblocked point=%d gap=%ld peak_load=%ld caps=%u\\n",
                    i, gap, peakPlantLoad, researchCaps);
                return 0;
            }
        }
        target = nextTarget;""")
    s = replace(s, '    std::printf("points=100 retry_points=%u moves=%u conversions=%u elapsed_ms=%u expired_wait_ticks=%u\\n",',
        '''    std::printf("grid gap=%ld peak_load=%ld caps=%u\\n",
                researchMinGap, peakPlantLoad, researchCaps);
    std::printf("points=100 retry_points=%u moves=%u conversions=%u elapsed_ms=%u expired_wait_ticks=%u\\n",''')
    return s


def build(path):
    gauge = (FIRMWARE / "StrainGauge.cpp").read_text()
    probe = (FIRMWARE / "ScanProbe.cpp").read_text()
    (path / "gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    (path / "probe.inc").write_text(instrument_probe(probe[probe.index("namespace Calibration {"):
                                                          probe.index("// Scan phases own")]) + "\n}\n")
    cpp = path / "scan-point-reuse.cpp"
    cpp.write_text(fixture((TESTS / "scan-point-reuse.cpp").read_text()))
    exe = path / "grid"
    subprocess.run([os.environ.get("CXX","c++"), "-std=c++11","-O2","-Wall","-Wextra","-Werror",
                    "-I", str(path), "-I", str(FIRMWARE), str(cpp), "-o", str(exe)], check=True)
    return exe


def truth(shape,x,y):
    if shape == "rising": return -640+8*(x-5)+12*(y-5)
    if shape == "falling": return -640-8*(x-5)-12*(y-5)
    if shape == "saddle": return -640+3*(x-4)*(y-4)
    if shape == "checker": return -640+(40 if (x+y)%2 else -40)
    return -640


def label(policy):
    mode,cap,band = policy
    return mode if not cap else f"{mode}-{cap}-{band}"


def trial(exe, shape, config, policy):
    retreat,slope1,slope2,polarity,settle = config
    mode,cap,band = policy
    env = dict(os.environ, RFX_GRID_POLICY=mode, RFX_GRID_SHAPE=shape,
               RFX_GRID_CAP=str(cap), RFX_GRID_BAND=str(band))
    args = (1,retreat,slope1,slope2,polarity,0,settle)
    run = subprocess.run([str(exe),*map(str,args)],env=env,text=True,
                         capture_output=True,timeout=20)
    if run.returncode:
        # Keep original point/ADC/force assertions. Count a failed candidate
        # as failed instead of quietly dropping it from performance stats.
        return dict(status="fault", detail=run.stderr.strip()[-300:])
    blocked = re.search(r"blocked point=(\d+) gap=(-?\d+) peak_load=(\d+) caps=(\d+)", run.stdout)
    if blocked:
        p,g,l,c = map(int,blocked.groups())
        return dict(status="blocked",points=p,gap=g,peak=l,caps=c)
    m = re.search(r"grid gap=(-?\d+) peak_load=(\d+) caps=(\d+)",run.stdout)
    timing = re.search(r"points=100 retry_points=(\d+) moves=(\d+) conversions=(\d+) elapsed_ms=(\d+)",run.stdout)
    assert m and timing, run.stdout
    gap,peak,caps = map(int,m.groups())
    retries,moves,adc,ms = map(int,timing.groups())
    heights = tuple(map(int,run.stdout.splitlines()[0].strip(",").split(",")))
    assert len(heights)==100
    grid = {}
    for i,z in enumerate(heights):
        x=i//10
        y=9-i%10 if x%2 else i%10
        grid[x,y]=z-truth(shape,x,y)
    error=max(map(abs,grid.values()))
    # Exact center error for these bilinear model cells, expressed in
    # quarter-steps; not a bound for unobserved non-bilinear geometry.
    center4=max(abs(sum(grid[x+dx,y+dy] for dx,dy in itertools.product((0,1),repeat=2)))
                for x in range(9) for y in range(9))
    assert error <= 1 and center4 <= 4 and gap > 0
    return dict(status="ok",points=100,gap=gap,peak=peak,caps=caps,
                retries=retries,moves=moves,adc=adc,ms=ms,error=error,
                center4=center4,heights=heights)


def main():
    configs = list(itertools.product((128,256),
                 ((32768,32768),(65536,131072),(131072,131072)),
                 (-1,1),(100,180)))
    configs = [(r,*k,p,s) for r,k,p,s in configs]
    cols=("status","points","gap","peak","caps","retries","moves","adc","ms","error","center4","detail")
    out=csv.writer(sys.stdout,lineterminator="\n")
    out.writerow(("case","shape","retreat","slope1","slope2","polarity","settle","policy",*cols,
                  "gain_ms","same_heights"))
    stats=defaultdict(list)
    with TemporaryDirectory(prefix="rfx-predicted-grid-") as directory:
        exe=build(Path(directory))
        for shape,config in itertools.product(SHAPES,configs):
            base=None
            for policy in POLICIES:
                result=trial(exe,shape,config,policy)
                if policy==POLICIES[0]:
                    base=result
                paired=result["status"]==base["status"]=="ok"
                gain=base["ms"]-result["ms"] if paired else ""
                same=int(result["heights"]==base["heights"]) if paired else ""
                out.writerow(("case",shape,*config,label(policy),
                              *(result.get(k,"") for k in cols),gain,same))
                stats[label(policy)].append((result,base,gain,same))
            sys.stdout.flush()
        for retreat in (128,256):
            config=(retreat,65536,131072,-1,100)
            for policy in POLICIES:
                result=trial(exe,"hidden-ridge",config,policy)
                assert result["status"]=="blocked" and result["points"]==1, (config,policy,result)
                out.writerow(("case","hidden-ridge",*config,label(policy),
                              *(result.get(k,"") for k in cols),"",""))
    out.writerow(("summary","policy","trials","ok","paired","faster","equal","slower",
                  "mean_gain_ms","min_gain_ms","max_gain_ms","same_heights","max_peak",
                  "min_gap","max_error_steps","max_center_error_quarter_steps"))
    for name,rows in stats.items():
        good=[a for a,_,_,_ in rows if a["status"]=="ok"]
        gains=[g for _,_,g,_ in rows if g!=""]
        out.writerow(("summary",name,len(rows),len(good),len(gains),
                      sum(g>0 for g in gains),sum(g==0 for g in gains),sum(g<0 for g in gains),
                      round(sum(gains)/len(gains),1) if gains else "",
                      min(gains,default=""),max(gains,default=""),
                      sum(s==1 for _,_,_,s in rows),
                      max((a["peak"] for a in good),default=""),
                      min((a["gap"] for a in good),default=""),
                      max((a["error"] for a in good),default=""),
                      max((a["center4"] for a in good),default="")))
    # The unmodified reference is expected to complete every nominal grid.
    # A rejected alternative remains visible as a negative result.
    assert all(a["status"]=="ok" for a,_,_,_ in stats["old"])


if __name__ == "__main__":
    main()
