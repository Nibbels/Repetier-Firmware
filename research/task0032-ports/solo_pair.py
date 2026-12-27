"""RF2000-X44 #2994. Early COMPA, COMPB and overflow before RX1.

Usage: python3 solo_pair.py CHECKOUT OBSERVER CI2994_ZIP
Use after joint_timer.py, solo_short.py and solo_early.py. Keep all their
conditional foreground, continuous backlog and single fresh Timer1 premises.
The clocks here are bounds for one service per competitor. No inference of
ongoing service ages, key state, duty, flash timing or actual print speed.

The 233-cycle A bound assumes no enabled pending heater-compare fault
at the A test and a pulse interval of 1..254. The 188-cycle bound also
requires no pulse, with no second A in the window. For B retain the
healthy lease and direct-motion exclusions of adc_phase. The released
key filter includes its key count, last action and braking conditions.
The PWM index, ADC count and tick counters describe B service order,
not the ordering of arbitrated services at RX1.
"""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import adc_phase
import joint_timer
import rx_chain
import solo_admission
import solo_nested_tx
import solo_early as early
from solo_compare import BOARD, CI_SHA, COMMIT, TOOL_SHA, verify
from joint_dated import ELF

EVENTS = "1c6b28cafe7dfa0eda533e9fae3375481f184e24e49a248a1e4aa7b2c5c28c34"
FAN, RETRY, LOW_MUX, RAIL, FIRST_LIVE = 256, 512, 1024, 2048, 4096
KEYS = adc_phase.OUTSIDE


def linked(ins, cost, target, compa, overflow):
    """Enumerate both arms, including infeasible combinations, except
    the fixed eight-pass pulse delay. No nested interrupt in either ISR.
    """
    from pwm_sample_state import edge_cycles, SKIP, operands

    assert ins[compa + 0x17e][1] == "ldi" and operands(ins[compa + 0x17e][2]) == ("r18", "0x08")
    assert ins[compa + 0x180][1:] == ("dec", "r18") and ins[compa + 0x182][1] == "brne"
    assert target(ins[compa + 0x182][2]) == compa + 0x180
    assert ins[compa + 0x30][1] == "breq" and target(ins[compa + 0x30][2]) == compa + 0x4c
    assert ins[compa + 0x178][1] == "sbi" and operands(ins[compa + 0x178][2]) == ("0x02", "4")
    # Interval read in the already closed pulse path, immediately compared
    # to 255 before the chunk split. A valid I=36 cannot reach compa + 0x1c8.
    for i in range(4):
        op, args = ins[compa + 0x188 + 4*i][1:]
        assert op == "lds" and operands(args) == (f"r{20+i}", f"0x{0xa3a+i:04x}")
        assert ins[compa + 0x1be + 2*i][1] == ("cpc" if i else "cpi")
        assert operands(ins[compa + 0x1be + 2*i][2]) == (f"r{20+i}", "r1" if i else "0xff")
    assert ins[compa + 0x1c6][1] == "brcs" and target(ins[compa + 0x1c6][2]) == compa + 0x1d0
    # Remainder increases by 3. BRCC selects the correction arm for
    # old fractions 122..124, subtracting 125 modulo 256 via +134.
    assert operands(ins[overflow + 0x26][2]) == ("r19", "0x04a8")
    assert operands(ins[overflow + 0x2a][2]) == ("r18", "0x03")
    assert ins[overflow + 0x2c][1:] == ("add", "r18, r19")
    assert operands(ins[overflow + 0x2e][2]) == ("r18", "0x7d")
    assert ins[overflow + 0x30][1] == "brcc" and target(ins[overflow + 0x30][2]) == overflow + 0x62
    assert operands(ins[overflow + 0x62][2]) == ("r18", "0x86")
    assert ins[overflow + 0x64][1:] == ("add", "r18, r19")
    assert operands(ins[overflow + 0x38][2]) == ("0x04a8", "r18")
    # The normal empty pending-step branch disables further A service.
    assert ins[compa + 0x154][1] == "sbiw" and operands(ins[compa + 0x154][2]) == ("r24", "0x00")
    assert ins[compa + 0x156][1] == "brne" and target(ins[compa + 0x156][2]) == compa + 0x15a
    assert ins[compa + 0x158][1] == "rjmp" and target(ins[compa + 0x158][2]) == compa + 0x226
    assert ins[compa + 0x22a][1] == "andi" and operands(ins[compa + 0x22a][2]) == ("r24", "0xfd")
    assert ins[compa + 0x22c][1] == "sts" and operands(ins[compa + 0x22c][2]) == ("0x006e", "r24")
    marks = {compa + 0x32: 1, compa + 0x178: 2, compa + 0x1c8: 4, overflow + 0x62: 8, compa + 0x158: 16}

    @cache
    def path(pc, count=8):
        size, op, args = ins[pc]
        follow = pc + size
        if op == "reti":
            return {0: cost(op)}
        if op == "rjmp":
            choices = (target(args),)
        elif op.startswith("br"):
            choices = (follow, target(args))
            if pc == compa + 0x182:
                count -= 1
                choices = (choices[count > 0],)
        elif op in SKIP:
            choices = (follow, follow + ins[follow][0])
        else:
            assert op not in ("jmp", "ret", "call", "icall", "rcall", "ijmp", "eijmp")
            choices = (follow,)
        result = {}
        for child in choices:
            charge = edge_cycles(ins, cost, target, (pc,), (child,))
            for mask, clocks in path(child, count).items():
                m = mask | marks.get(pc, 0)
                result[m] = max(result.get(m, 0), charge + clocks)
        return result

    def times(pc):
        return {m: t + rx_chain.ENTRY for m, t in path(pc).items()}

    a, o = times(compa), times(overflow)
    assert a == {1: 202, 3: 247, 7: 250, 0: 188, 2: 233, 6: 236, 16: 147, 17: 161}
    assert o == {0: 82, 8: 87}
    print("PAIR_A_O", a, o, "releaseProof=False", flush=True)


def classes(z, tools, observer, q, *, shift=0, overflow=0x251cc, returns=None):
    """Keep the original event proof, then separate X24 and retry from
    the other released-key exclusions. Price only full RETI paths.
    """
    from pwm_sample_state import operands
    compa, compb, sync = 0x8688 + shift, 0x8c4e + shift, 0x7efa + shift
    compare = tools / "task0039-compare-builds.py"
    verify(compare, TOOL_SHA)
    flash = runpy.run_path(str(compare))["decode_hex"](z.read(BOARD+"/build/Repetier.ino.hex"))
    assert [flash[0x1a37+i] for i in range(3)] == [13, 15, 12]
    base = BOARD + "/build/sketch/"
    for name, markers in (
        ("FirmwareMain.cpp", ("TCNT0 = 0;", "OCR0B = 64;", "TIMSK0 = _BV(TOIE0);",
                              "TCCR0B = _BV(CS01) | _BV(CS00);")),
        ("HAL.h", ("#define PWM_OCR OCR0B",)),
        ("HAL.cpp", ("PWM_OCR += 64;", "static uint8_t compensationCountdown=62;",
                     "static bool longCompensationPeriod=false;",
                     "compensationCountdown=longCompensationPeriod?63:62;",
                     "pwm_count_heater += heaterPwmStep;", "if (pwm_count_heater & 4)",
                     "constexpr uint8_t heaterPwmStep = 2;", "if (++counter10Periodical >= 39)",
                     "counter100Periodical >= 391")),
        ("AvrClock.cpp", ("volatile uint8_t remainder;", "uint8_t f = remainder + 3;")),
    ):
        source = z.read(base+name).decode()
        assert all(m in source for m in markers)
    symbols = z.read(BOARD+"/symbols.txt").decode()
    for tag in (f"{compa:08x} 00000232 T __vector_21", f"{overflow:08x} 0000006e T __vector_23",
                f"{compb:08x} 0000054c T __vector_22",
                "008004a8 00000001 b (anonymous namespace)::remainder", "00001a37 00000003 T "):
        assert tag in symbols
    assert any(line.startswith("00001a37 00000003 T ") and "temperatureAdcChannels" in line
               for line in symbols.splitlines())
    irq = runpy.run_path(str(tools/"task0034/irq-mask-cfg.py"))
    original = adc_phase.prices
    extra = {}
    verify(observer/"task0032-wait-events.py", EVENTS)

    def visit(analyze, *args):
        def observe(z, board, g, root, ins, cost, target, report, *, stream, profile):
            linked(ins, cost, target, compa, overflow)
            for pc, op, args in ((compb + 0x56, "in", ("r24", "0x28")),
                                 (compb + 0x58, "subi", ("r24", "0xc0")),
                                 (compb + 0x5a, "out", ("0x28", "r24")),
                                 (compb + 0xf4, "subi", ("r24", "0xfe")),
                                 (compb + 0x2b4, "sbrs", ("r24", "2"))):
                assert ins[pc][1] == op and operands(ins[pc][2]) == args
            # Next ADC index is in 0..2 by the valid-owner assumption.
            # LPM from 0x1a37+index always loads a byte with bit 3 set.
            assert operands(ins[compb + 0x284][2]) == ("r30", "0xc9")
            assert operands(ins[compb + 0x286][2]) == ("r31", "0xe5")
            assert ins[compb + 0x288][1:] == ("lpm", "r30, Z")
            assert ins[compb + 0x28e][1:] == ("sbrs", "r30, 3")
            assert ins[compb + 0x290][1] == "rjmp" and ins[compb + 0x292][1] == "ori"

            # ADC rail test: unsigned(raw - 1) < 4091 branches past
            # compb + 0x1e2. Do not remove the rail arm from the base table.
            assert ins[compb + 0x1d6][1:] == ("movw", "r18, r14")
            assert operands(ins[compb + 0x1d8][2]) == ("r18", "0x01")
            assert ins[compb + 0x1da][1:] == ("sbc", "r19, r1")
            assert operands(ins[compb + 0x1dc][2]) == ("r18", "0xfb")
            assert operands(ins[compb + 0x1de][2]) == ("r19", "0x0f")
            assert ins[compb + 0x1e0][1] == "brcs" and target(ins[compb + 0x1e0][2]) == compb + 0x1e8
            assert {r for r in range(4093) if (r-1) % 65536 < 0xffb} == set(range(1,4092))

            # Actual first-channel continuity arm of the sync routine.
            # Do not infer this from an earlier grant or pin voltage.
            assert ins[sync + 0x3e][1] == "sbis" and operands(ins[sync + 0x3e][2]) == ("0x18", "1")
            assert ins[sync + 0x40][1] == "rjmp" and target(ins[sync + 0x40][2]) == sync + 0x6e
            assert {p[0] for u in g if u[0] == sync + 0x40 for p in g.pred[u]} == {sync + 0x3e}

            def tags(*values):
                result = stream["sites"](*values)
                assert result[compb + 0x10a] == result[compb - 0x2a] == KEYS and compb + 0x290 not in result
                assert compb + 0x1e2 not in result and sync + 0x40 not in result
                return result | {compb + 0x10a: FAN, compb - 0x2a: RETRY, compb + 0x290: LOW_MUX,
                                 compb + 0x1e2: RAIL, sync + 0x40: FIRST_LIVE}

            tables = analyze(z, board, g, root, ins, cost, target, report,
                             stream={"sites": tags}, profile=extra)
            hot = max(t for (m, n), t in extra.items()
                      if not m & (KEYS | FAN | RETRY | LOW_MUX) and n == 1 and m & 63 == 62)
            solo_nested_tx.linked(ins, cost, target, hot)
            # Restore every previously merged class for the original
            # assertions, including the low-MUX arm of the abstract graph.
            for (m, n), clocks in extra.items():
                key = (m & 255) | (KEYS if m & (FAN | RETRY) else 0), n
                profile[key] = max(profile.get(key, 0), clocks)
            return tables
        return original(observe, *args)

    price = rx_chain.pwm_prices(observer, irq["event_costs"], q["22"], BOARD, irq["target"], {}, [], {})
    exclusion = irq["timer1_exclusion"]

    def inspect(graph, root, ins):
        result = exclusion(graph, root, ins)
        if returns is not None:
            assert result == q["17"]["selfMask"] and len(graph) == q["17"]["states"]
            assert root[0] == 0x9376 + shift
            returns(graph, ins, irq, solo_nested_tx.POINTS)
        return result

    with patch.multiple(adc_phase, prices=visit, **joint_timer.relocated(shift)), \
            patch.dict(irq["inventory"].__globals__, event_costs=price, timer1_exclusion=inspect):
        irq["inventory"](z, BOARD, constant_pwm=True)
    return extra


def pairing():
    """Flag geometry, never a service order. Either B or O can run first."""
    # UDR read at selection+33, latest successful selection at 1246.
    # Allow flags through the full 1279 to leave a conservative guard.
    # B[n]-O[m] = 64 + (n-4*m)*4096 for the reviewed shared timer,
    # including a common prescaler offset and one-based service numbers.
    # Ages are hypotheses at first completion, no older coalescence.
    horizon, age_b, age_o = 1279, 1560, 2880
    low, high = -age_b-horizon, age_o+horizon
    assert 64-4096 < low < 64 < high < 64+4096
    assert age_b + 2535 < 4096 and age_o + 2535 < 16384
    # At paired n=4*m the OLD count never starts a heater frame.
    # The NEW count triggers a key scan only at the 204 stress seed.
    for seed in (0, 204):
        for n in range(4, 129, 4):
            assert (seed+2*(n-1)) % 256 != 0
            assert bool((seed+2*n) & 4) == (seed == 204)
    # O fraction at the start of O1. A phase shift of the compensation
    # fixture does not change this initial fraction. The 12 case requires
    # exactly 629 actual prior O services from zero, not just 629 wraps.
    assert 3*629 % 125 == 12
    carries = {}
    for initial, expected in ((0, {0, 43, 86}), (12, {27, 70, 109})):
        carry, remainder = set(), initial
        for m in range(1, 126):
            if remainder + 3 >= 125:
                carry.add(4*m % 125)
            remainder = (remainder + 3) % 125
        assert remainder == initial and carry == expected
        for phase in (0, 29, 91):
            compensation = {(-phase)%125, (62-phase)%125}
            assert carry & compensation == ({0} if initial == phase == 0 else set())
        carries[initial] = carry
    print("PAIR_GEOMETRY", low, high, "O87_Bmod125", carries, "releaseProof=False")
    return carries


def summary(extra):
    carry = pairing()

    def row(mask, excluded, sync=0, required=0):
        # Exclude an actual retry even if the abstract graph saw no sync.
        # With one sync, only the first TOV3 test may have dispatched it.
        return tuple(max(t for (m, n), t in extra.items() if not m & (excluded | RETRY | LOW_MUX)
                         and n == sync and m & required == required and m & 63 == (mask | tick))
                     for tick in (0,16,32,48))

    masks = tuple(range(0,16,2))
    clean = {m: row(m, KEYS | FAN) for m in masks}
    assert [max(v) for v in clean.values()] == [288,356,516,584,357,425,585,653]
    assert [max(row(m, KEYS | FAN, 1)) for m in (4,6,12,14)] == [656,724,725,793]
    assert [max(row(m, KEYS)) for m in masks] == [324,392,552,620,393,461,621,689]
    assert [max(row(m, 0)) for m in masks] == [324,392,552,620,510,578,738,806]
    # Optional: previous heater phase differs from BOTH latched heater
    # bytes (a suppressed full-duty edge is not sufficient), and the
    # current scaled publication is interior, i.e. 1..4091.
    plateau = row(6, KEYS | FAN | RAIL | adc_phase.OFF_EDGE)
    assert plateau == (558,568,564,574)
    print("PAIR_B", clean, "interior_plateau_6", plateau, "releaseProof=False")

    def check(label, a, b, o=87, tx=0, g=early.FAST, gate=early.ACTIVE):
        # Existing early-A calculation and independent permutation oracle.
        prices = dict(A=a, B=b, O=o, R=86)
        bounds = early.envelope(g, gate, prices, tx, False)
        reads = early.audit(g, gate, prices, tx, False)
        assert bounds and reads and len(reads) <= len(bounds)
        assert all(t <= r for t, (r, _) in zip(reads, bounds))
        assert bounds[-1][1] < 2470  # full I=36, no restart, as in solo_early
        print("PAIR_EARLY", label, a, b, o, tx, bounds, "releaseProof=False")

    # All checks include A+B+O from the first byte. Whenever
    # there is no publication, no TOV3 snapshot restriction is needed.
    nonpub = max(max(row(m, KEYS)) for m in (0,2,8,10))
    check("nonpub_keys_free_any_X24", 250, nonpub, tx=90)
    solo_admission.bridge(nonpub)
    check("ADC_only_any_X24", 250, max(row(4, 0)))
    check("ADC_plus_key_or_comp_no_ticks", 233, max(clean[6][0], clean[12][0]))
    check("ADC_plus_key_or_comp_scan", 233, max(clean[6][2], clean[12][2]), o=82)
    check("ADC_comp_all_ticks_interior_plateau", 233, max(plateau), o=82)
    check("all_no_sync_idle", 250, max(max(v) for v in clean.values()), gate=early.IDLE)
    # Require no subsequent A in this window. A full direction delay or
    # a disarm without a restart suffices. Not an arbitrary old remainder.
    check("no_pulse_plain_short", 188, max(clean[0]), g=early.SHORT)
    check("ADC_sync_no_key_no_comp_idle", 250, max(row(4, KEYS | FAN, 1)), gate=early.IDLE)
    # A=147 requires the observed empty branch without a heater
    # compare fault. A=188 requires the no-pulse case described above.
    check("ADC_sync_empty_A", 147, max(row(4, KEYS | FAN, 1)))
    check("ADC_sync_comp_no_pulse_idle", 188, max(row(6, KEYS | FAN, 1)), gate=early.IDLE)
    # Interior, no scan or temperature tick, sync saw channel zero live.
    first = [row(mask, KEYS | FAN | RAIL, 1, FIRST_LIVE)[0] for mask in (4,6)]
    assert first == [614,682]
    check("ADC_sync_live_E0_no_pulse", 188, first[0])
    check("ADC_sync_comp_live_E0_idle", 233, first[1], gate=early.IDLE)
    solo_admission.run(max(row(4, KEYS | FAN, 1)), max(row(6, KEYS | FAN, 1)),
                       max(row(12, KEYS | FAN, 1)), first[0], max(clean[14]))
    # Confirm the limit: an active pulse, a publication, both ticks and
    # compensation still exceed this bound, even without keys or TX.
    rates = dict(A=233, B=max(clean[6]), O=82, R=86)
    assert early.envelope(early.FAST, early.ACTIVE, rates, 0, False) is None

    # Before the first listed event, seed zero excludes keys on every
    # publication. Require a conversion every B, zero initial ADC/scan/
    # temperature counters, X24 off at publication+compensation, no
    # synchronization or retry, and the indicated compensation phase.
    # No restriction on the O remainder, scaled value or heater edges.
    first = {}
    for phase in (0, 29, 91):
        first[phase] = tuple(next(n for n in range(32*tick, 32*tick*126, 32*tick)
                                  if (n+phase)%125 in (0,62)) for tick in (39,391))
    assert first == {0: (117312,325312), 29: (57408,100096), 91: (96096,100096)}
    stop = min(min(v) for v in first.values()) - 1
    assert stop == 57407
    print("PAIR_FIRST_ADC_COMP_SCAN_TEMP", first, "commonThroughB", stop, "releaseProof=False")
    check("seed0_pre_collision_ADC", 233, max(max(row(4, 0)), clean[6][0]))

    # Collapse the Cartesian product by CRT. A successful ADC conversion
    # on every B with counters originally zero gives n=32*k at publication.
    # Do NOT infer actual collisions or probabilities: these are symbolic
    # classes, each charged with A=233, no TX, X24 off, keys released and
    # no TOV3 dispatch/retry. Timer3 wrap handling has its own row above.
    from math import lcm
    size = 125 * 391 * 39
    assert lcm(32,125,391,39) == 32*size
    for initial, seed in ((0,0), (0,204), (12,0)):
        for phase in (0,29,91):
            missing = refined = total = 0
            for mod in range(125):
                o = 87 if mod in carry[initial] else 82
                mask = 4 | (8 if seed else 0) | (2 if (mod+phase)%125 in (0,62) else 0)
                lower = plateau if mask == 6 else clean[mask]
                for b, tight, count in zip(clean[mask], lower, (390*38,38,390,1), strict=True):
                    total += count
                    rates = dict(A=233, B=b, O=o, R=86)
                    if early.envelope(early.FAST, early.ACTIVE, rates, 0, False) is None:
                        missing += count
                    if early.envelope(early.FAST, early.ACTIVE, dict(rates,B=tight), 0, False) is None:
                        refined += count
            assert total == size
            expected = (36075 if not phase else 36465) if seed else (468 if not phase and not initial else 78)
            assert missing == expected, (initial, seed, phase, missing)
            assert refined == (missing if seed else int(not phase and not initial))
            print("PAIR_SYMBOLIC", initial, seed, phase, "outside", missing, "of", total,
                  "with_interior_plateau_6", refined, "releaseProof=False")


def run(root, observer, archive):
    verify(archive, CI_SHA)
    tools = root/"tools"
    sys.path[:0] = [str(tools/"task0034"), str(tools/"task0032")]
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        assert sha256(z.read(BOARD+"/build/Repetier.ino.elf")).hexdigest() == ELF
        irq = json.loads(z.read("task0032/irq-cpu.json"))
        assert irq["testedMerge"] == COMMIT
        q = irq["boards"][BOARD]
        for key, clocks in (("21",262),("23",87),("25",86),("26",90)):
            assert q[key]["interruptOpenSites"] == q[key]["unresolvedOwnCpuCycles"] == 0
            assert q[key]["ownCpuBodyCycles"] + rx_chain.ENTRY == clocks
        extra = classes(z, tools, observer/"tools", q)
        summary(extra)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
