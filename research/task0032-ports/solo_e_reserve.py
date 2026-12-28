"""X44 #2995, finite E admission. Clean 1b16d032 checkout and Arduino ZIP.

No pulse, arrival, spacing or progress bound. Count executed G1 lines,
including repetitions, in an uninterrupted Advance-enabled queue epoch.
"""
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import networkx as nx

import solo_block_geometry as blocks
import solo_tx_phase as phase
import solo_tx_slots as tx

CAP = 16383
RETRY = 0x2dcd4


def profiles():
    inputs, mixed, bases = blocks.geometry()
    for feed in blocks.serial.FEEDS:
        blocks.wire(feed, inputs, *blocks.serial.commands(feed))
    assert len(bases) == 734
    yield "mixed", [(n, d, g) for _, n, d, _, _, g in mixed], (6392, 734)

    f = blocks.f
    end, e, carry = 1432, 0., 0.
    short = []
    for i, packet in enumerate(blocks.serial.stream.packets()[:256], 1):
        a,b,line,g,x,target,feed = struct.unpack("<HHHHfff", packet[:-2])
        assert (a,b,line,g,x,target,feed) == (0x11cd,0,14+i,1,f(i/5),f(i/80),5880)
        assert blocks.serial.stream.encoded(packet[:-2]) == packet
        to = int(f(x*f(152.38))+.5)
        n = abs(to-end)
        wanted = f(f(target-e)*280)
        amount = int(wanted+carry+.5)
        carry = f(f(wanted-amount)+carry)
        assert -.5 <= carry < .5 and amount in (3,4)
        assert n in ((1402,) if i==1 else (30,31)) and wanted > 1
        gain = int(f(f(wanted/n)*f(20*f(65.536))))
        short.append((n,amount,gain))
        end, e = to, target
    yield "short", short, (9174,896)


def limits():
    # CPI low, SBCI high, BRLT. Check the high-byte sign XOR overflow
    # after folding the low-byte borrow into the subtraction.
    def brlt(value, low, high):
        x = (value >> 8) & 255
        y = (x - high - ((value & 255) < low)) & 255
        return bool((y ^ ((x ^ high) & (x ^ y))) & 128)

    for x in range(-32768,32768):
        assert brlt(x,0xff,0x3f) == (x <= 16382)
        assert brlt(x,0x03,0x80) == (x < -32765)
        if x:
            # Timer0 subtracts an 8-bit direction, incrementing the
            # high byte after subtraction of a negative direction.
            r18 = 1 if x > 0 else 255
            after = x - r18 + (256 if r18 & 128 else 0)
            assert abs(after) == abs(x)-1 and x*after >= 0
    # A pulse moves q toward -lead. Both endpoints include [-CAP,0].
    # Each complete base transaction widens the interval by at most two.
    lo, hi = -CAP, 0
    for _ in range(8192):
        assert -32765 <= lo <= -CAP <= 0 <= hi <= 16382
        lo, hi = lo-2, hi+2
        assert -32768 <= lo and hi+CAP <= 32767
    assert (lo,hi) == (-32767,16384) and lo < -32765 and hi > 16382

    for job, rows, expected in profiles():
        slots = count = 0
        assert len(rows) == 256 and max(g for n,d,g in rows) == 152
        assert sum(d > 0 for n, d, g in rows) == {"mixed": 240, "short": 256}[job]
        for n,d,g in rows:
            assert 0 <= d <= n and 0 <= g <= 152
            # Even at maximum uint16 speed. Rounding up requires a
            # strictly larger prior lead, so cannot raise this ceiling.
            assert (65535*g >> 16) <= 151
            error = 0
            due = []
            for j in range(n):
                error -= d
                if error < 0:
                    due.append(j)
                    error += n
                assert 0 <= error < n
            assert not error and due == [j*n//d for j in range(d)]
            slots += n
            count += len(due)
        assert (slots,count) == expected and 2*count <= 16382
        print("E_RESERVE",job,slots,count,"signedQ",(-CAP-2*count,2*count),
              "forwardQ",(-151,2*count),"forwardP",(-151,151+2*count))


def planar_tx(g, h, start, ins, irq, reject):
    """Advance active. The current G1 takes the E path, even on a slot
    without an E carry. Use the warm PWM and I=36 prices of solo_tx_inside.
    """
    from functools import cache
    from pwm_sample_state import edge_cycles
    import solo_tx_inside as inside
    import solo_tx_null as retire

    mask = irq["admission_blocked_states"](g, ins)
    tx.check(h, mask, ins, irq)
    retire.repeated(h, start, ins, irq)

    def node(pc):
        return retire.node(h, pc)

    step, first = node(0x2d216), node(0xe7a8)
    head = (nx.descendants(h, first) & nx.ancestors(h, step)) | {first, step}
    # For the three earlier PCs the active pointer must already be set.
    # Require continuation to STEP (same invocation). Neither this
    # condition nor the non-null test is needed when starting at STEP.
    assert nx.is_directed_acyclic_graph(h.subgraph(head))
    for p in (0xe7a4, 0xe7a6):
        assert ins[p][1] == "nop" and list(h[node(p)]) == [node(p+2)]
        assert node(p+2) not in mask
    assert {u[0] for u in h[node(0x2dc8e)]} == {0x2dc90, 0x2dc92}
    cuts = reject | {(0xebea, 0xec0e), (0x313d8, 0x313dc),
                     (0x2d248, 0x2d24c), (0x2dc8e, 0x2dc90)}

    @cache
    def ticks(u, left):
        if not left:
            return 0
        # The old Timer1 cannot retire or start E in this prefix.
        assert h[u] and u[0] != 0x2ee72
        after = []
        for v in h[u]:
            if (u[0], v[0]) in cuts or v[0] == 0x2d230:
                continue
            if u in head and u != step and v not in head:
                continue
            after.append(edge_cycles(ins, irq["cost"], irq["target"], u, v)
                         + ticks(v, left-int(v not in mask)))
        return max(after)

    for p, expected, total, first_a, prior in (
            (0x2d216, (59, 61, 63, 65, 67, 69, 71), 16384, 1, None),
            (0xe7a8, (175, 234, 236, 238, 240, 242, 244), 14116, 1169, 16125),
            (0xe7a6, (1, 176, 235, 237, 239, 241, 243), 14348, 1146, 16299),
            (0xe7a4, (1, 2, 177, 236, 238, 240, 242), 15108, 1088, 16299)):
        seq = tuple(ticks(node(p), n) for n in range(1, 8))
        assert seq == expected

        def phases(earliest):
            return inside.cover(seq, 0, (739, 850, 808, 808), earliest=earliest)

        bits = phases(1)
        assert bits.bit_count() == total and not inside.region(1532, 1532) & ~bits
        assert phases(first_a) == inside.FULL
        if prior is not None:
            assert phases(first_a-1).bit_count() == prior
        print("E_PLANAR_TX", hex(p), total, first_a, "releaseProof=False", flush=True)


def linked(g, start, ins, irq, *_):
    def sequence(pc, *rows):
        for row in rows:
            for expected in row.split("|"):
                name,args = tx.axes.op(ins,pc)
                if name.startswith("br") or name in ("call","rjmp"):
                    args = hex(irq["target"](ins[pc][2]))
                actual = (name+" "+args).rstrip()
                assert actual == expected.strip(), (hex(pc),actual,expected)
                pc += ins[pc][0]

    # Advance mode, signed q and each branch into the capacity failure.
    sequence(0x2dc8e, "sbrs r18, 7|rjmp 0x2d352|lds r24, 0x0a45|cpse r24, r1|rjmp 0x2d2cc")
    sequence(0x2dc9a, "lds r24, 0x0a44|cpse r24, r1|rjmp 0x2d2a8",
             "lds r24, 0x0a35|lds r25, 0x0a36|or r24, r25|brne 0x2dcb0")
    sequence(0x2d2a8, "lds r24, 0x0a35|lds r25, 0x0a36|lds r20, 0x0a37|lds r21, 0x0a38",
             "sub r24, r20|sbc r25, r21|andi r18, 0x88|cpi r18, 0x88|breq 0x2d2c4|rjmp 0x2d41c",
             "cpi r24, 0xff|sbci r25, 0x3f|brlt 0x2d2cc|rjmp 0x2dcb0|sei")
    sequence(0x2d41c, "cpi r24, 0x03|sbci r25, 0x80|brlt 0x2d424|rjmp 0x2d2cc|rjmp 0x2dcb0")
    sequence(0x2dcd0, "brlt 0x2dcd4|rjmp 0x2d2cc|ldi r22, 0x00|ldi r23, 0x02")

    # Lead publication adds exactly new - old to pending. Idle and
    # drain choose zero. The regular caller takes high16(speed*gain).
    calls = {p for p,(_,name,args) in ins.items() if name in ("call","rcall","jmp","rjmp")
             and irq["target"](args) == 0x2ee78}
    assert calls == {0xed0a,0x2eeb8,0x31314}
    for pc in (0xed06,0x2eeb4):
        sequence(pc, "ldi r25, 0x00|ldi r24, 0x00|call 0x2ee78")
    sequence(0x312b0, "movw r18, r22|lds r20, 0x0a44|and r20, r20|breq 0x3131a",
             "lds r20, 0x0a45|cpse r20, r1|rjmp 0x3131a|movw r30, r24|ldd r26, z+58|ldd r27, z+59|cli",
             "lds r24, 0x0a45|cpse r24, r1|rjmp 0x31318|lds r24, 0x0aa2|cpse r24, r1|rjmp 0x31318",
             "lds r24, 0x0809|cpse r24, r1|rjmp 0x31318")
    sequence(0x3bc44, "mul r26, r18|movw r22, r0|mul r27, r19|movw r24, r0",
             "mul r26, r19|add r23, r0|adc r24, r1|eor r1, r1|adc r25, r1",
             "mul r27, r18|add r23, r0|adc r24, r1|eor r1, r1|adc r25, r1|ret")
    sequence(0x312e2, "call 0x3bc44|movw r12, r24|eor r14, r14|eor r15, r15|movw r20, r12",
             "or r22, r23|breq 0x31312|lds r18, 0x0a37|lds r19, 0x0a38",
             "cp r12, r18|cpc r13, r19|brge 0x31312|lds r18, 0x0a35|lds r19, 0x0a36",
             "cp r1, r18|cpc r1, r19|brlt 0x31312|subi r20, 0xff|sbci r21, 0xff",
             "movw r24, r20|call 0x2ee78")
    sequence(0x2ee78, "lds r18, 0x0a37|lds r19, 0x0a38|movw r20, r24",
             "sub r20, r18|sbc r21, r19|breq 0x2eeae|sts 0x0a38, r25|sts 0x0a37, r24",
             "lds r24, 0x0a35|lds r25, 0x0a36|add r24, r20|adc r25, r21",
             "sts 0x0a36, r25|sts 0x0a35, r24")
    sequence(0xda18, "lds r24, 0x0a35|lds r25, 0x0a36|sbiw r24, 0x00|brne 0xda26|rjmp 0xdaf2",
             "ldi r18, 0x01|cp r1, r24|cpc r1, r25|brlt 0xda30|ldi r18, 0xff",
             "lds r19, 0x0a42|cpse r19, r18|rjmp 0xdab8|sub r24, r18|sbc r25, r1",
             "sbrc r18, 7|inc r25|ldi r30, 0x35|ldi r31, 0x0a|sbi 0x02, 4|std z+1, r25|st z, r24")

    # One E phase per accepted slot, starting at zero. Check all
    # direct store sites even outside of this queue class.
    def stores(a, width):
        return {p for p,(_,op,_) in ins.items() if op == "sts" and
                a <= int(tx.axes.op(ins,p)[1].split(",")[0],0) < a+width}
    assert stores(0xa44,1) == {0x27184}
    other = {0x28c4e,0x28c52,0x35b80,0x35b84,0x35b88,0x35b8c}
    assert stores(0xa35,4) == other | {0x2d44c,0x2d450,0x2d4ec,0x2d4f0,0x2ee88,0x2ee8c,0x2ee9c,0x2eea0}
    assert stores(0x694,4) == {0x2c900+4*i for i in range(4)} | {0x2d31c+4*i for i in range(4)}
    assert stores(0x798,4) == {0x2c8a8+4*i for i in range(4)}
    sequence(0x2c88e, "ldd r30, y+2|ldi r31, 0x00|adiw r30, 0x01|add r30, r30|adc r31, r31",
             "add r30, r30|adc r31, r31|add r30, r28|adc r31, r29",
             "ld r24, z|ldd r25, z+1|ldd r26, z+2|ldd r27, z+3")
    sequence(0x2d216, "cli|ldd r24, y+60|ldd r25, y+61|ldd r26, y+62|ldd r27, y+63",
             "cp r1, r24|cpc r1, r25|cpc r1, r26|cpc r1, r27|brge 0x2d230",
             "ldd r24, y+3|andi r24, 0xf0|brne 0x2d244")
    for i in range(4):
        sequence(0x2c900+4*i, f"sts 0x{0x694+i:04x}, r1")
        sequence(0x2c8a8+4*i, f"sts 0x{0x798+i:04x}, r{24+i}")
        sequence(0x2d2ce+4*i, f"lds r{12+i}, 0x{0x798+i:04x}")
        sequence(0x2d2de+4*i, f"lds r{24+i}, 0x{0x694+i:04x}")
        sequence(0x2d2ee+2*i, f"ldd r{20+i}, y+{16+i}")
        sequence(0x2d31c+4*i, f"sts 0x{0x694+i:04x}, r{24+i}")
    sequence(0x2d2f6, "sub r24, r20|sbc r25, r21|sbc r26, r22|sbc r27, r23",
             "movw r20, r24|movw r22, r26|eor r20, r20|sbrc r23, 7|inc r20",
             "eor r21, r21|eor r22, r22|eor r23, r23|mov r17, r20|and r20, r20|breq 0x2d31c",
             "add r24, r12|adc r25, r13|adc r26, r14|adc r27, r15")
    sequence(0x2d34e, "cpse r17, r1|rjmp 0x2d42c")
    sequence(0x2d42c, "ldd r24, y+3|andi r24, 0x88|mov r15, r24|ldi r24, 0x88",
             "ldi r16, 0x01|cpse r15, r24|ldi r16, 0xff|mov r0, r16|add r0, r0|sbc r17, r17")
    for pc in (0x2d440,0x2d4e0):
        sequence(pc, "lds r24, 0x0a35|lds r25, 0x0a36|add r24, r16|adc r25, r17",
                 "sts 0x0a36, r25|sts 0x0a35, r24")
    sequence(0x2d94a, "ldd r24, y+60|ldd r25, y+61|ldd r26, y+62|ldd r27, y+63",
             "sbiw r24, 0x01|sbc r26, r1|sbc r27, r1",
             "std y+60, r24|std y+61, r25|std y+62, r26|std y+63, r27")

    choices = tx.axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u,v: choices.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    assert len(h) == 30531 and not {u[0] for u in h} & other
    tx.slots.z.nested(ins,irq)
    def node(pc):
        u, = (u for u in h if u[0] == pc)
        return u
    def span(a,b):
        return nx.descendants(h,node(a)) & nx.ancestors(h,node(b))

    # From opening E arithmetic, every terminating path crosses the
    # remaining-slot decrement. No loop, no second base or ECMP visit.
    before = nx.restricted_view(h,[u for u in h if u[0] == 0x2d94a],[])
    active = nx.descendants(before,node(0x2d2cc)) | {node(0x2d2cc)}
    assert len(active) == 2906 and nx.is_directed_acyclic_graph(h.subgraph(active))
    assert all(h[u] for u in active)
    assert not any(0x2c8a8 <= u[0] <= 0x2c90c for u in active)
    for a,b in ((0x2d2cc,0x2d30e),(0x2d30e,0x2d31c),(0x2d31c,0x2d34e),
                (0x2d34e,0x2d42c),(0x2d42c,0x2d450),(0x2d450,0x2d4f0)):
        assert node(b) in active and not nx.has_path(nx.restricted_view(h,[node(a)],[]),start,node(b))
    for a,b in ((0x2d30e,0x2d34e),(0x2d43e,0x2d4f0)):
        for u in span(a,b):
            op,args = tx.axes.op(ins,u[0])
            assert args.split(",")[0] not in ("r16","r17") and op != "pop"
    assert not any(u[-1] for u in span(0x2d32e,0x2d4f0) | span(0x2d246,0x2dcb0))
    assert not any(u[-1] for u in h if 0x2ee78 <= u[0] <= 0x2eea0)

    # Delete only the three impossible failure edges. Leave each in
    # individually to test that the retry would otherwise be reachable.
    reject = {(0x2dc9e,0x2dca2),(0x2d2c8,0x2d2ca),(0x2d420,0x2d424)}
    def reached(cuts):
        cut = nx.restricted_view(h,[],[(node(a),node(b)) for a,b in cuts])
        return {u[0] for u in nx.descendants(cut,start)}
    blocked = {0x2dcb0,0x2dcd0,RETRY}
    z = tx.slots.z.RETRY
    assert not reached(reject) & blocked and z <= reached(reject)
    for edge in reject:
        assert blocked <= reached(reject-{edge})
    sequence(0x2d246, "ldd r18, y+3|sbrs r18, 6|rjmp 0x2dc8e")
    planar = reached(reject | {(0x2d248,0x2d24c)})
    assert not planar & (z|blocked) and {0x2d450,0x2d4f0,0x2d94a,0x2dbfe} <= planar
    planar_tx(g, h, start, ins, irq, reject)
    print("E_RESERVE_GRAPH",len(h),len(active),"E_reject=False planar_Z_retry=False releaseProof=False")


def run(root, archive):
    sys.path.insert(0,str(root/"research/task0044-lookahead"))
    with ZipFile(archive) as z:
        prefix = phase.BOARD+"/"
        assert "00800a35 00000011 B Printer::extrusionOutput" in z.read(prefix+"symbols.txt").decode().splitlines()
        for name in ("ExtrusionOutput.h","HAL.cpp","StepExecutor.cpp","MotionPlanner.cpp","Motion.h","Printer.cpp"):
            header,body = z.read(prefix+"build/sketch/"+name).split(b"\n",1)
            assert header.startswith(b"#line 1 ") and body == (root/"Repetier"/name).read_bytes()
    limits()
    phase.run(root, archive, follow=linked)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
