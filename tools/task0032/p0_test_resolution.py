"""Explicit test conflict resolution for the #279 forward composition.

The five reviewed paths are fixture migrations, not new firmware
selectors. Reject unrecognized hunks. Retain the newest P0 assertions,
including real diagnostic request, EEPROM syntax and heater lease cases.
"""
import re


def once(s, old, new):
    assert s.count(old)==1, old
    return s.replace(old,new)


def resolve_test(name, text, retired, normalize):
    # git merge-file uses these labels; no user-controlled pattern input.
    rx=re.compile(r'^<<<<<<<[^\n]*\n(.*?)^=======\n(.*?)^>>>>>>>[^\n]*\n', re.M|re.S)
    count=0
    def resolve(m):
        nonlocal count
        count+=1
        p0,candidate=m.groups()
        if name=="tests/pause-sense-offset.cpp":
            assert "namespace EEPROM {" in p0 and "leaseReplayWrite" in p0
            assert candidate.strip()=='#include "MotorWake.h"\nMotorWake motorWake;'
            return p0+candidate
        if name=="tests/task0034-g28.py":
            assert 'f"-DNUM_EXTRUDER={count}"' in p0 and '"-DRF_EEPROM_ZONE_EXPERIMENT=1"' in candidate
            assert '"-I",str(root/"Repetier")' in candidate
            return p0.replace('str(p),"-o"', '"-I",str(root/"Repetier"),str(p),"-o"')
        if name=="tests/temperature-control-replay.py":
            assert '"scheduler.inc": section(commands, "static void serviceThermalEmergency()"' in p0
            assert 'static bool serviceTransportFailure()' in candidate
            return p0.replace('section(commands, "static void serviceThermalEmergency()",',
                'section(commands, "static bool serviceTransportFailure()", "void Commands::commandLoop()")\n            + section(commands, "static void serviceThermalEmergency()",')
        if name=="tests/serial-protocol.py":
            assert "thermal-emergency" in p0 and "m206-syntax" in p0 and "decimal32-wire" in candidate
            assert "-DRF_THERMAL_EMERGENCY_EXPERIMENT=1" in candidate
            return candidate.replace('"-DRF_THERMAL_EMERGENCY_EXPERIMENT=1",','')
        assert name=="tests/serial-protocol.cpp", name
        if p0.strip()=="bool thermalLocked=false;":
            assert "transportStops=0" in candidate
            return candidate.replace("#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT\n","")
        if "UsbSerial::transmitFree()" in p0:
            # The actual UART driver below replaces the mock definitions.
            assert "UsbSerial::tryWriteSpan" in p0 and candidate.strip()=="#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT"
            return ""
        if "namespace DiagnosticHistory" in p0:
            assert "researchAfterCommit" in candidate and '#include "usb-serial-firmware.inc"' in candidate
            return p0+"}\n"+candidate.removeprefix("#endif\n")
        if p0.strip()=="++flushes;":
            assert "++flushes;UsbSerial::flush();" in candidate
            return candidate.removeprefix("#endif\n")
        if p0.strip()=="|| thermalLocked":
            assert "|| thermalLocked || transportLocked" in candidate
            return "    || thermalLocked || transportLocked\n"
        if "servicePendingOutput" not in p0 and "bool commandsBlocked()" in p0:
            assert "assert(!thermalLocked)" in p0 and "bool transportEmergency()" in candidate
            # A terminal job may never reach the ordinary pending-output
            # path. Keep the P0 assertion, also covering transport lock.
            return normalize(candidate,retired).replace("if(thermalLocked||transportLocked)return;",
                "assert(!thermalLocked && !transportLocked);")
        if p0.strip() in ("replies += value;","replies += text;"):
            assert "drainCanonicalTx();" in candidate
            return candidate.removeprefix("#endif\n")
        if not p0.strip() and "void legacyCorrupt()" in candidate:
            return candidate.replace("#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT\n","")
        if 'feed("M206 T0 P2307 S80' in p0:
            assert 'feed("M206 T0 P107 S80' in candidate
            # Retain zoned EEPROM addresses, use actual UART read/drain.
            return p0.replace("GCodeInput::readFromSerial();","canonicalRead();")
        raise AssertionError((name,p0,candidate))
    text=rx.sub(resolve,text)
    assert count>0 and "<<<<<<<" not in text
    if name=="tests/serial-protocol.cpp":
        text=once(text,"uint8_t txFree=63;\n","")
        text=once(text,"    txFree=63;\n","")
        # No mock bypass for the real ring, and no retired selector.
        assert "RF_THERMAL_EMERGENCY_EXPERIMENT" not in text
    elif name=="tests/serial-protocol.py":
        text=once(text,'#ifdef RF_THERMAL_EMERGENCY_EXPERIMENT\\nstatic bool serviceTransportFailure()', 'static bool serviceTransportFailure()')
        # The historical harness implemented these cases but omitted them
        # from this canonical invocation. Exercise all of them now.
        text=once(text, '        uart_replay=build/"uart-replay"',
            '''        for scenario in ("stage-ring","stage-fe","stage-dor","stage-upe",
                         "stage-before","stage-after","stage-m110","stage-m112",
                         "stage-text","stage-full","stage-tx","stage-thermal-first",
                         "replay-ascii","replay-gap","replay-binary","replay-retries",
                         "replay-exhausted","replay-unidentified","replay-alias","replay-partial",
                         "replay-ack","replay-ack-stall","replay-marker-loss","replay-thermal",
                         "replay-dispatch-hold","replay-ack-hold"):
            subprocess.run([str(replay),scenario],check=True,timeout=10)
        uart_replay=build/"uart-replay"''')
    elif name=="tests/temperature-control-replay.py":
        # The latest P0 fixture owns new lease/revoke/sensor tests. Its
        # existing local emergency-mode harness is not a firmware selector.
        # Resolve the extracted actual-source anchors only; do not replace
        # the temperature cases with the old fixture.
        assert "static bool serviceTransportFailure()" in text
    return text
