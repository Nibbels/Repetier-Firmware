"""X44 #2997/#1433 watchdog caller at 0x36194, all four-byte markers.

Arguments: 2997.zip 1433.zip. This is a local decision proof, conditional
on stable inputs and normal returns. Use solo_pair_audit_watchdog.py for
full linked execution of the WDRF case including the callees.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from solo_pair_audit import CPU, CAUSE, COOKIE, MARK, images, raw

LIVE = bytes.fromhex('516c9ad3')
FIRST = (0x361a4,0x361a6,0x361aa,0x361ae)
SECOND = (0x36524,0x36526,0x36528,0x3652a)
CHECK, END = 0x36194,0x361e8
LATCH, STOP = 0x2b562,0x2773e


def compare_byte(cpu, pc, index, value, flags, second):
    # Both chains begin with their own CPI. The first preserves the
    # marker registers. The second may destroy only the consumed byte.
    cpu.pc = pc
    cpu.c,cpu.z = flags
    cpu.r[:] = [None]*32
    cpu.r[index+24] = value
    if index and not second:
        assert raw.word(cpu.flash,pc) & 0xf0f0 == 0xe0f0  # LDI r31
        cpu.step()
        assert raw.word(cpu.flash,cpu.pc) & 0xfc00 == 0x0400  # CPC
    else:
        assert raw.word(cpu.flash,pc) >> 12 == (4 if index else 3)  # SBCI or CPI
    cpu.step()
    if not second:
        assert cpu.r[index+24] == value
    assert cpu.pc == pc + (4 if index and not second else 2)
    return cpu.c,cpu.z


def classes(flash):
    # The only state flowing from one byte to the next within either
    # comparison is carry and cumulative equality. Track both in parallel.
    cpu = CPU(flash,0)
    states = {(False,False,False,False):(1,b'')}
    transitions = 0
    for i in range(4):
        next_states = {}
        for flags,(count,prefix) in states.items():
            for value in range(256):
                first = compare_byte(cpu,FIRST[i],i,value,flags[:2],False)
                second = compare_byte(cpu,SECOND[i],i,value,flags[2:],True)
                key = first+second
                witness = prefix+bytes([value])
                # Once equality has failed, no suffix can restore it.
                assert first[1] == ((not i or flags[1]) and value == LIVE[i])
                assert second[1] == ((not i or flags[3]) and value == MARK[i])
                n,example = next_states.get(key,(0,witness))
                next_states[key] = n+count,example
                transitions += 1
        states = next_states
        assert sum(count for count,_ in states.values()) == 256**(i+1)
    assert sorted(n for (c,z,d,w),(n,b) in states.items() if z or w) == [1,1]
    return states,transitions


def caller(flash, marker, cause):
    cpu = CPU(flash,0)
    cpu.pc = CHECK
    cpu.r[1] = 0
    cpu.mem[CAUSE] = cause
    cpu.mem[COOKIE:COOKIE+4] = marker
    calls = []
    result = 0
    last = None
    while cpu.pc != END:
        pc = cpu.pc
        assert cpu.steps < 40
        x = raw.word(flash,pc)
        if pc < FIRST[0]:
            i = (pc-CHECK)//4
            assert pc == CHECK+4*i and 0 <= i < 4
            assert x == 0x9000 + ((24+i)<<4) and raw.word(flash,pc+2) == COOKIE+i
        elif pc in (0x361b2,0x3652c):
            # Neither carry nor a marker register is inspected later.
            assert x == 0xf009
        elif pc in (0x361b6,0x361be,0x361c6):
            assert x == 0x9180 and raw.word(flash,pc+2) == CAUSE
        elif pc in (0x361ba,0x361c2,0x361ca):
            assert last == pc-4 and x in (0xff80,0xff83,0xfd83)
        elif pc in (0x361ce,0x36530):
            assert x & 0xf0f0 == 0xe080
        elif pc in (0x361d0,0x361d4):
            assert x & 0xfe0e == 0x940e
            calls.append(raw.direct(flash,pc))
            if pc == 0x361d0:
                result = cpu.r[24]
            # Observe the ABI call, then assume a normal return and r1=0.
            cpu.pc += 4
            cpu.r[24] = None
            continue
        elif 0x361d8 <= pc < END:
            assert x == 0x9210
        elif not (FIRST[0] <= pc < 0x361b2 or SECOND[0] <= pc < 0x3652c):
            assert x >> 12 == 12  # RJMP
        last = pc
        cpu.step()
    expected = 9 if cause & 8 or marker == MARK else 11 if marker == LIVE and not cause & 1 else 0
    assert result == expected and calls == ([LATCH,STOP] if expected else [])
    assert cpu.stores == list(enumerate(bytes(4),COOKIE)) and not any(cpu.mem[COOKIE:COOKIE+4])
    return result


def verify(flash):
    states,transitions = classes(flash)
    totals = Counter()
    for cause in range(32):
        for count,marker in states.values():
            totals[caller(flash,marker,cause)] += count
    assert totals == {9:16*(2**32+1),11:8,0:16*(2**32-1)-8}
    assert sum(totals.values()) == 32*2**32
    return len(states),transitions,totals


def controls(flash):
    for pc in (CHECK+2,FIRST[0],FIRST[1],SECOND[0],SECOND[2],
               0x361ba,0x361c2,0x361ce,0x361d2,0x361d6,0x361de):
        trial = bytearray(flash)
        trial[pc] ^= 1
        try:
            verify(trial)
        except AssertionError:
            continue
        raise AssertionError(('accepted change at',hex(pc)))


def run(arduino,native):
    results = []
    for path,(flash,_) in zip((arduino,native),images(arduino,native),strict=True):
        with ZipFile(path) as z:
            symbols = z.read(raw.BOARD+'/symbols.txt').decode().splitlines()
            for row in ('0002b562 0000003e T ThermalEmergency::latchSystemFault(ThermalEmergency::Cause)',
                        '0002773e 00000050 T Printer::stopForThermalFault()',
                        '008017d6 00000004 B heaterResetCookie',
                        '008017d5 00000001 B heaterWatchdogResetCause'):
                assert symbols.count(row) == 1
        result = verify(flash)
        controls(flash)
        print(path.name,*result,'11 controls',flush=True)
        results.append(result)
    assert results[0] == results[1]
    print('X44 32 reset masks, 2^32 markers, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
