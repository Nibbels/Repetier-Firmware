#!/usr/bin/env python3
"""Check physical signal identities, pin values and absence of legacy aliases."""
import os
from pathlib import Path
import re
import subprocess

FW = Path(__file__).resolve().parents[1] / "Repetier"
CXX = os.environ.get("CXX", "c++")

# Independent expected physical map (pre-cleanup RF1000/RF2000 pinout).
def pairs(s):
    return {name: int(n) for name, n in (word.split("=") for word in s.split())}

common = pairs("""
X4_PIN=10 X8_PIN=9 X19_PIN=25 X24_PIN=27
X5_ADC_CHANNEL=13 X6_ADC_CHANNEL=14 X9_ADC_CHANNEL=15
USART0_RX_PIN=0 USART0_TX_PIN=1 TWI_SDA_PIN=20 TWI_SCL_PIN=21
X_STEP_PIN=54 X_DIR_PIN=55 X_ENABLE_PIN=38 Y_STEP_PIN=60 Y_DIR_PIN=61
Y_ENABLE_PIN=56 Z_DIR_PIN=48 Z_ENABLE_PIN=62 Z_MIN_PIN=31
EXT0_STEP_PIN=26 EXT0_DIR_PIN=28 EXT0_ENABLE_PIN=24
X_SCS_PIN=49 X_STALL_PIN=41 Y_SCS_PIN=47 Y_STALL_PIN=40 Z_STALL_PIN=39
O0_SCS_PIN=43 O0_STALL_PIN=95 O1_SCS_PIN=84 O1_STALL_PIN=96
DRV_FAULT=97 DRV_RESET1=90 DRV_SCLK=93 DRV_SDATO=92 DRV_SDATI=94
ENABLE_KEY_E1=80 ENABLE_KEY_E2=81 ENABLE_KEY_E3=82 ENABLE_KEY_E4=83
ENABLE_KEY_E5=85 ENABLE_KEY_E6=86 ENABLE_KEY_1=4 ENABLE_KEY_4=11 ENABLE_KEY_5=42
UI_DISPLAY_RS_PIN=63 UI_DISPLAY_ENABLE_PIN=65 UI_DISPLAY_D4_PIN=59 UI_DISPLAY_D5_PIN=64
UI_DISPLAY_D0_PIN=-1 UI_DISPLAY_D1_PIN=-1 UI_DISPLAY_D2_PIN=-1 UI_DISPLAY_D3_PIN=-1
RESERVE_DIGITAL_PIN_PJ0=15 RESERVE_DIGITAL_PIN_PJ1=14 RESERVE_DIGITAL_PIN_PD3=18
""")
rf1000 = pairs("""
THERMAL_ALARM_PIN=23 X_MIN_PIN=3 Y_MIN_PIN=2 Z_STEP_PIN=46
LED_PIN=13 WATCHDOG_PIN=37 X10_PIN=8 Z_SCS_PIN=45
ENABLE_KEY_2=5 ENABLE_KEY_3=6 UI_DISPLAY_D6_PIN=44 UI_DISPLAY_D7_PIN=66
OUTPUT_230V_PIN=-1 X42_PIN=-1 X44_PIN=-1 X45_PIN=-1
RESERVE_DIGITAL_PIN_PC2=35 RESERVE_DIGITAL_PIN_PC4=33 RESERVE_DIGITAL_PIN_PC5=32
RESERVE_DIGITAL_PIN_PD2=19 RESERVE_ANALOG_PIN_PF3=3 RESERVE_ANALOG_PIN_PF4=4
""")
rf2000 = pairs("""
THERMAL_ALARM_PIN=5 X_MIN_PIN=35 Y_MIN_PIN=37 Z_STEP_PIN=57 Z_MAX_PIN=16
LED_PIN=-1 WATCHDOG_PIN=29 X10_PIN=91 X35_ADC_CHANNEL=12 Z_SCS_PIN=12
ENABLE_KEY_2=13 ENABLE_KEY_3=17 UI_DISPLAY_D6_PIN=23 UI_DISPLAY_D7_PIN=98
OUTPUT_230V_PIN=3 X42_PIN=33 X44_PIN=32 X45_PIN=58 X43_R_PIN=6 X43_G_PIN=7 X43_B_PIN=8
RESERVE_DIGITAL_PIN_PE4=2
""")
e1 = pairs("EXT1_STEP_PIN=36 EXT1_DIR_PIN=34 EXT1_ENABLE_PIN=30")
roles = {"FAN_BOARD_PIN", "EXT0_EXTRUDER_COOLER_PIN", "EXT1_EXTRUDER_COOLER_PIN"}
retired = set("""FAN_PIN CASE_LIGHT_PIN CASE_FAN_PIN HEATER_0_PIN HEATER_1_PIN HEATER_2_PIN
EXT0_HEATER_PIN EXT1_HEATER_PIN HEATED_BED_HEATER_PIN EXT0_TEMPSENSOR_PIN EXT1_TEMPSENSOR_PIN
HEATED_BED_SENSOR_PIN TEMP_0_PIN TEMP_1_PIN TEMP_2_PIN TEMP_3_PIN
FET1 FET2 FET3 RGB_LIGHT_R_PIN RGB_LIGHT_G_PIN RGB_LIGHT_B_PIN X20_PIN DEBUG_TEST_J0_PIN
E0_STEP_PIN E0_DIR_PIN E0_ENABLE_PIN E1_STEP_PIN E1_DIR_PIN E1_ENABLE_PIN""".split())
declared = set(re.findall(r"^#define[ \t]+(\w+)[ \t]+", (FW/"Pins.h").read_text(), re.M))

def check(model, tools, cooler=None):
    cmd = [CXX, "-std=c++11", "-I", str(FW), "-D__AVR_ATmega2560__=1",
           "-DMOTHERBOARD=DEVICE_TYPE_"+model, "-DNUM_EXTRUDER="+str(tools)]
    if cooler:
        cmd.append("-DEXT0_EXTRUDER_COOLER_PIN="+cooler)
    macros = subprocess.check_output(cmd+["-E", "-dM", "-x", "c++", "-"],
        input='#include "BoardConfiguration.h"\n', text=True)
    values = dict(re.findall(r"^#define (\w+)[ \t]+(.+)$", macros, re.M))
    assert not (retired & values.keys()), (model, retired & values.keys())
    assert not any(n.startswith("ORIG_") and n.endswith("_PIN") for n in values), model
    expected = dict(common, **(rf1000 if model == "RF1000" else rf2000))
    expected.update({n: -1 if model=="RF1000" and tools==1 else p for n,p in e1.items()})
    # Every active fixed pin/ADC declaration participates; new aliases must be reviewed.
    def is_pin(n):
        return (n.endswith(("_PIN", "_ADC_CHANNEL")) or n.startswith(("RESERVE_", "ENABLE_KEY_"))
                or n in {"DRV_FAULT","DRV_RESET1","DRV_SCLK","DRV_SDATO","DRV_SDATI"})
    actual = {n: int(values[n]) for n in declared & values.keys() if is_pin(n) and n not in roles}
    assert actual == expected, (model,tools,actual.keys() ^ expected.keys(),
        [(n, expected[n],actual[n]) for n in actual.keys() & expected.keys() if actual[n]!=expected[n]])
    occupied = {}
    for n,p in actual.items():
        if p < 0: continue
        physical = p + 54 if n.endswith("_ADC_CHANNEL") or n.startswith("RESERVE_ANALOG_") else p
        assert physical not in occupied, (model,tools,n,occupied.get(physical),physical)
        occupied[physical] = n
    assert int(values["X45_IS_CASE_FAN"]) == (model!="RF1000")
    if cooler:
        assert values["EXT0_EXTRUDER_COOLER_PIN"] == cooler
        assert actual[cooler] >= 0
    print(model,tools,cooler or "stock",len(occupied),"unique physical signals PASS")

for model,tools,cooler in (("RF1000",1,None),("RF1000",2,None),
                           ("RF2000",2,None),("RF2000v2",2,None),
                           ("RF2000",1,"X44_PIN")):
    check(model,tools,cooler)
