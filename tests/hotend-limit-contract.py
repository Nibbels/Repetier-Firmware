#!/usr/bin/env python3
"""CU-056: actual fitted-profile domain and compile-time rejection boundaries.

Exercise the shipping arithmetic on every uint16 encoding, then include the
real board/profile/preheat headers with only custom profile cutoffs/defaults
overridden. Expected values are independent contract examples. Thermal, LCD,
host-message and EEPROM replays separately execute their actual consumers.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


FW = Path(__file__).resolve().parents[1] / "Repetier"
CXX = os.environ.get("CXX", "c++")

ARITHMETIC = r'''
#include <cassert>
#include "HotendTemperatureLimit.h"
static_assert(HotendTemperatureLimit::maximumTargetC(275)==270, "stock target");
// Representation witness only: the current fitted-profile guard rejects 350.
static_assert(HotendTemperatureLimit::maximumTargetC(350)==345, "wide arithmetic");
int main() {
    for (uint32_t raw=0; raw<=65535; ++raw) {
        const int32_t difference=int32_t(raw)-5;
        const uint16_t expected=difference>0 ? uint16_t(difference) : 0;
        assert(HotendTemperatureLimit::maximumTargetC(uint16_t(raw))==expected);
    }
}
'''

PROFILE = r'''
#include <stdint.h>
#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
constexpr HotendProfile withCutoff(HotendProfile p, uint16_t cutoff) {
    return {cutoff,p.pidDriveMax,p.pidDriveMin,p.pidPGain,p.pidIGain,p.pidDGain,p.pidMax};
}
constexpr HotendProfile selected0=withCutoff(DEFAULT_HOTEND_PROFILE,CUTOFF0);
constexpr HotendProfile selected1=withCutoff(DEFAULT_HOTEND_PROFILE,CUTOFF1);
#define EXT0_HOTEND_PROFILE selected0
#define EXT1_HOTEND_PROFILE selected1
#ifdef FACTORY_A
#undef PREHEAT_A_HOTEND_C
#define PREHEAT_A_HOTEND_C FACTORY_A
#endif
#ifdef FACTORY_B
#undef PREHEAT_B_HOTEND_C
#define PREHEAT_B_HOTEND_C FACTORY_B
#endif
#ifdef SELECTABLE_MIN
#undef UI_SET_MIN_EXTRUDER_TEMP
#define UI_SET_MIN_EXTRUDER_TEMP SELECTABLE_MIN
#endif
#include "BoardConfiguration.h"
#include "PreheatProfiles.h"
#ifdef EXPECT_COMMON
static_assert(HotendProfiles::commonMaximumTargetC==EXPECT_COMMON, "fitted common target");
static_assert(PreheatProfiles::validStoredTemperature(EXPECT_COMMON,PreheatProfiles::Heater::Hotend), "upper inclusive");
static_assert(!PreheatProfiles::validStoredTemperature(EXPECT_COMMON+1,PreheatProfiles::Heater::Hotend), "upper exclusive");
#endif
static_assert(PreheatProfiles::validStoredTemperature(0,PreheatProfiles::Heater::Hotend), "off");
static_assert(!PreheatProfiles::validStoredTemperature(-1,PreheatProfiles::Heater::Hotend), "negative");
static_assert(!PreheatProfiles::validStoredTemperature(65535,PreheatProfiles::Heater::Hotend), "stored word before narrowing");
constexpr PreheatProfiles coldProfiles;
'''


def main():
    with TemporaryDirectory(prefix="rfx-hotend-limit-") as directory:
        build=Path(directory)
        arithmetic=build/"arithmetic.cpp"
        arithmetic.write_text(ARITHMETIC)
        executable=build/"arithmetic"
        subprocess.run([CXX,"-std=c++11","-O2","-Wall","-Wextra","-Werror",
                        "-fsanitize=undefined","-fno-sanitize-recover=all",
                        "-I",str(FW),str(arithmetic),"-o",str(executable)],check=True)
        subprocess.run([str(executable)],check=True,timeout=10)

        profile=build/"profile.cpp"
        profile.write_text(PROFILE)
        passed=rejected=0

        def check(name, board, tools, cutoff0, cutoff1, common=None,
                  extra=(), error=None):
            nonlocal passed,rejected
            flags=[f"-DMOTHERBOARD=DEVICE_TYPE_{board}",f"-DNUM_EXTRUDER={tools}",
                   f"-DCUTOFF0={cutoff0}",f"-DCUTOFF1={cutoff1}",*extra]
            if common is not None:
                flags.append(f"-DEXPECT_COMMON={common}")
            result=subprocess.run([CXX,"-std=c++11","-Wall","-Wextra","-Werror",
                                   "-D__AVR_ATmega2560__=1","-I",str(FW),*flags,
                                   "-fsyntax-only",str(profile)],capture_output=True,text=True)
            if error is None:
                assert result.returncode==0,(name,result.stderr)
                passed+=1
            else:
                assert result.returncode!=0 and error in result.stderr,(name,result.stderr)
                rejected+=1

        for board,tools in (("RF1000",1),("RF2000",2),("RF2000v2",2),("RF2000",1)):
            check(f"{board}/{tools}",board,tools,275,275,270)
        for c0,c1,common in ((245,275,240),(275,245,240),(290,275,270),
                             (275,290,270),(290,290,285),(299,299,294)):
            check(f"mixed {c0}/{c1}","RF2000",2,c0,c1,common)
        for absent in (0,74,245,300,350,65535):
            check(f"absent E1 {absent}","RF2000",1,275,absent,270)
        check("lowest valid fitted profile","RF1000",1,75,0,70,
              ("-DFACTORY_A=0","-DFACTORY_B=70"))
        check("off factory preferences","RF2000",2,245,275,240,
              ("-DFACTORY_A=0","-DFACTORY_B=0"))
        for cutoff in (0,4,5,74,300,350,65535):
            check(f"invalid E0 {cutoff}","RF1000",1,cutoff,275,
                  error="Invalid E0 hotend temperature domain")
            check(f"invalid E1 {cutoff}","RF2000",2,275,cutoff,
                  error="Invalid E1 hotend temperature domain")
        for label,value in (("A",-1),("A",33),("A",69),("A",271),("B",271),("B",65535)):
            check(f"invalid factory {label} {value}","RF2000",2,275,275,
                  extra=(f"-DFACTORY_{label}={value}",),
                  error=f"Preheat {label} hotend factory target exceeds the fitted profile domain")
        check("mixed invalid former stock preference","RF2000",2,245,275,
              extra=("-DFACTORY_B=270",),
              error="Preheat B hotend factory target exceeds the fitted profile domain")
        check("low profile invalid factory fallback","RF1000",1,75,0,
              error="Preheat A hotend factory target exceeds the fitted profile domain")
        check("selectable minimum below active floor","RF1000",1,275,0,
              extra=("-DSELECTABLE_MIN=32",),
              error="Hotend selectable minimum must permit active heating")
        print(f"Hotend limit: 65536 arithmetic encodings PASS; {passed} actual fitted configurations PASS; "
              f"{rejected} invalid profile/factory configurations rejected")


if __name__=="__main__":
    main()
