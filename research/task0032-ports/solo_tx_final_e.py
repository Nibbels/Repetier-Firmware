"""X44 #2995, bound the first COMPA by the final E state.
Same three inputs as solo_tx_revoke. Conditions in solo_tx_final_e.md.
"""
from functools import cache
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_revoke as revoke
import solo_tx_heater as heater

PAIRS = ((0x28454, 0xe436), (0x28454, 0xe438), (0x2ca4e, 0xe438))


def service(ins, cost, target):
    from pwm_sample_state import edge_cycles, SKIP
    from rx_chain import ENTRY
    op = lambda pc: revoke.drain.idle.operation(ins, pc)
    # last_slot() already verifies the zero lead argument and subtraction.
    revoke.drain.idle.last_slot(ins, target)
    assert [op(p) for p in (0x2ee90, 0x2ee94, 0x2ee98, 0x2ee9a, 0x2ee9c, 0x2eea0)] == [
        ("lds", "r24, 0x0a35"), ("lds", "r25, 0x0a36"), ("add", "r24, r20"),
        ("adc", "r25, r21"), ("sts", "0x0a36, r25"), ("sts", "0x0a35, r24")]
    assert [op(p) for p in (0xd966, 0xd968, 0xd96a, 0xd96c)] == [
        ("cpi", "r24, 0xff"), ("cpc", "r25, r1"), ("cpc", "r26, r1"), ("cpc", "r27, r1")]
    assert ins[0xd96e][1] == "brcs"
    assert [op(p) for p in (0xdab8, 0xdabc, 0xdac0, 0xdac2, 0xdac6, 0xdaca)] == [
        ("lds", "r19, 0x0a44"), ("and", "r19, r19"), ("adiw", "r24, 0x01"),
        ("sbiw", "r24, 0x03"), ("lds", "r24, 0x0a43"), ("and", "r24, r24")]
    assert all(ins[p][1] == "breq" and target(ins[p][2]) == q
               for p, q in ((0xdabe, 0xdace), (0xdacc, 0xdaf2)))
    assert ins[0xdac4][1] == "brcc" and target(ins[0xdac4][2]) == 0xdace
    assert {q for q in range(-32768, 32768) if q and (q+1) % 65536 < 3} == {-1, 1}

    # Regular COMPA. No heater expiry, inhibit or machine fault. I=36.
    normal = {0xd8fc: 0xd918, 0xd92c: 0xd930, 0xd934: 0xd938,
              0xd93c: 0xd940, 0xd946: 0xd948}

    def bound(gates):
        gates = normal | gates

        @cache
        def walk(p):
            assert p != 0xda44
            width, name, args = ins[p]
            nxt = p+width
            if name == "reti":
                return cost(name)
            if name == "rjmp":
                choices = [target(args)]
            elif name.startswith("br"):
                choices = [nxt, target(args)]
            elif name in SKIP:
                choices = [nxt, nxt+ins[nxt][0]]
            else:
                assert name not in ("jmp", "ret", "call", "rcall", "icall", "ijmp", "eijmp")
                choices = [nxt]
            return max(edge_cycles(ins, cost, target, (p,), (q,))+walk(q)
                       for q in choices if gates.get(p, q) == q)

        return ENTRY+walk(0xd8cc)

    cool = bound({0xd95e: 0xd962, 0xd96e: 0xd978})
    zero = bound({0xd95e: 0xd960, 0xda22: 0xda24})
    opposite = {0xd95e: 0xd960, 0xda22: 0xda26, 0xda34: 0xda36}
    one = bound(opposite | {0xdabe: 0xdac0, 0xdac4: 0xdac6, 0xdacc: 0xdaf2})
    turn = bound(opposite | {0xdacc: 0xdaf2})
    any_turn = bound(opposite)
    result = (zero, cool, one, turn, any_turn)
    assert result == (147, 158, 170, 185, 188)
    print("TX_FINAL_E_COST", result, flush=True)
    return result


def qualify(model, heating, split, costs):
    # A single A and at most three RX. B/O flags are too late to take
    # any of these four openings. Do not rely on a later RX gap.
    def check(name, fg, tx, a):
        limits, reads = [], []
        for p, q in PAIRS:
            seqs = list(revoke.sequences(model, p, fg[q]))
            high = [max(tx+s[n+1]+n*82 for s in seqs) for n in range(3)]
            bounds = [x+a for x in high]
            assert all(x+33 < (n+2)*640 for n, x in enumerate(bounds))
            assert max(bounds) < 1486 and bounds[-1]+82 < 1920
            limits.append(min(1246-high[0], 1485-high[2]))
            reads.append(bounds[0]+33)
        print("TX_FINAL_E", name, tx, a, limits, reads, "releaseProof=False", flush=True)
        return tuple(limits), max(reads)

    def merged(accept):
        entries = [r for key, group in split.items() if accept(*key) for r in group]
        return {q: tuple(map(max, zip(*(r[q] for r in entries), strict=True)))
                for q in (0xe436, 0xe438)}

    zero, cool, one, turn, any_turn = costs
    normal = heating[2]
    single = merged(lambda channel, hot, bed, sole: sole)
    nozzle = merged(lambda channel, hot, bed, sole: sole and channel == 0)
    cold_bed = merged(lambda channel, hot, bed, sole: sole and not bed)
    assert [row[0xe438][0] for row in (normal, single, nozzle, cold_bed)] == [520, 516, 505, 492]
    assert check("balanced", normal, 84, zero) == ((162, 161, 158), 1268)
    assert check("cooldown", normal, 84, cool) == ((162, 161, 158), 1279)
    assert check("one_hotend", nozzle, 84, one) == ((177, 176, 173), 1276)
    assert check("one_clear", single, 74, one) == ((176, 175, 172), 1277)
    assert check("reverse_cold_bed", cold_bed, 84, turn) == ((190, 189, 186), 1278)
    assert check("reverse_clear", cold_bed, 74, any_turn) == ((200, 199, 196), 1271)


def run(root, observer, archive):
    original = heater.rows
    samples = []

    def inspect(ins, contexts, closed, sites, cost, target, cumulative, *, warm=None):
        data = original(ins, contexts, closed, sites, cost, target, cumulative, warm=warm, split=True)
        samples.append((data[3], service(ins, cost, target)))
        return data[:3]

    def collect(model, heating, prices, tables):
        sample, = samples
        qualify(model, heating, *sample)

    with patch.object(heater, "rows", inspect):
        revoke.run(root, observer, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
