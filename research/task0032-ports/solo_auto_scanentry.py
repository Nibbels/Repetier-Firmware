"""X44 #2995, scan admission, sensor observations and short Z retries.

Apply to the verified RX checkpoint under the solo_tx_dms_zstage and
solo_tx_reentry_clock conditions. No assumption that Idle drains the queue.
"""
from functools import cache, partial
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch

import solo_auto_build as builds
import solo_auto_joint as joint
import solo_auto_revoke as revoke
import solo_auto_fault as fault
import solo_auto_faultclock as faultclock
import solo_native_stack as fg
from solo_auto_uart import chain, clock, dms, m, prices, reject_changes

FIRST = {0x15686: 167, 0x29b16: 169}


def anchors(ins):
    op = partial(dms.axes.op, ins)
    assert [op(p) for p in (0x1ebce, 0x1ebd2, 0x1ebd6, 0x1ebd8, 0x1ebdc,
                             0x1ebe0, 0x1ebe2, 0x1ebe4, 0x1ebec, 0x1ebf0)] == [
        ('lds','r24, 0x0438'), ('and','r24, r24'), ('ldi','r24, 0x03'),
        ('sts','0x0438, r24'), ('lds','r24, 0x0439'), ('andi','r24, 0xe3'),
        ('ori','r24, 0x03'), ('sts','0x0439, r24'), ('lds','r24, 0x043c'),
        ('cpi','r24, 0x03')]
    assert [op(p) for p in (0x9912, 0x9916, 0x992e, 0x9930, 0x9be4, 0x9be8, 0x9bec, 0x9bee)] == [
        ('lds','r24, 0x043c'), ('cpi','r24, 0x04'), ('ldi','r24, 0x01'),
        ('sts','0x0438, r24'), ('lds','r25, 0x0438'), ('cpi','r25, 0x01'),
        ('ldi','r25, 0x02'), ('sts','0x0438, r25')]
    assert [op(p) for p in (0x7920, 0x7924, 0x7942, 0x7944, 0x948c, 0x9490, 0x94b2, 0x94b4)] == [
        ('lds','r24, 0x043c'), ('cpi','r24, 0x01'), ('ldi','r24, 0x02'),
        ('sts','0x043c, r24'), ('lds','r18, 0x043c'), ('cpi','r18, 0x02'),
        ('ldi','r24, 0x03'), ('sts','0x043c, r24')]
    assert [op(p) for p in (0x9102, 0x9106, 0x910a, 0x910c, 0x9114, 0x9118)] == [
        ('lds','r18, 0x0439'), ('lds','r25, 0x0439'), ('andi','r25, 0xfe'),
        ('sts','0x0439, r25'), ('sbrs','r18, 0'), ('sts','0x0438, r1')]
    assert [op(p) for p in (0x2dc70, 0x2dc82, 0x2dc88, 0x2dc8a, 0xe6d4)] == [
        ('ldi','r23, 0x02'), ('cp','r12, r22'), ('cpc','r15, r25'),
        ('brge','.+2'), ('ldi','r17, 0x01')]


def machine(g, c, span, *, guard=True, reset=True):
    """Fixed point for (observation, dirty bit, Z stage).

    Outside the publication slice allow arbitrary interleavings of the
    checked writes. Replay its actual branch graph for writes of stage 3.
    Even a revoke before every instruction in that slice is permitted.
    """
    def revoke(state):
        o, _, z = state
        return (3 if o else 0, 1, 2 if z == 3 else z)

    def valid(state):
        o, _, z = state
        assert not o or z != 3

    def publish(state):
        todo, done = [(0x9102,state,None,None)], set()
        while todo:
            pc, current, dirty, stage = todo.pop()
            if (pc,current,dirty,stage) in done:
                continue
            done.add((pc,current,dirty,stage))
            valid(current)
            for before in {current, revoke(current)}:
                o,d,z = before
                old = d if pc == 0x9102 else dirty
                saved = z if pc == 0x948c else stage
                if pc == 0x910c:
                    d = 0
                elif pc == 0x9118 and reset:
                    o = 0
                elif pc == 0x9150:
                    z = 0
                elif pc == 0x91c6:
                    z = 1
                elif pc == 0x94b4:
                    yield o,d,3
                    continue
                elif c.get(pc) == 0x1ebce:
                    o,d,z = revoke(before)
                valid((o,d,z))
                for q in g[pc] & span:
                    if pc == 0x9114 and q != (0x9118 if old else 0x9116):
                        continue
                    if pc == 0x9492 and saved != 2:
                        continue
                    todo.append((q,(o,d,z),old,saved))

    states, todo = set(), [(0,0,1)]
    while todo:
        state = todo.pop()
        if state in states:
            continue
        states.add(state)
        valid(state)
        o,d,z = state
        todo.extend(((0,d,z), (o,d,4), revoke(state)))
        if not o and (z == 4 or not guard):
            todo.append((1,d,z))
        if o == 1:
            todo.append((2,d,z))
        if z == 1:
            todo.append((o,d,2))
        # Foreground reset or publication preceded by a revoke.
        revoked = revoke(state)[0]
        todo.extend(((revoked,1,0),(revoked,1,1)))
        # Every service may leave the slice after the dirty sample.
        todo.append((0 if d and reset else o,0,z))
        todo.extend(publish(state))
    assert all(not o or d or z == 4 for o,d,z in states)
    return states


def sensor(ins, g, r, c):
    op = partial(dms.axes.op, ins)

    def back(end, start):
        todo, seen = [end], set()
        while todo:
            p = todo.pop()
            if p == start or p in seen:
                continue
            assert r[p]
            seen.add(p)
            todo.extend(r[p])
        assert start in {q for p in seen for q in r[p]}
        return seen

    def writes(addr):
        return {p for p in ins if ins[p][1] == 'sts' and op(p)[1].startswith(addr+',')}

    # A nonzero observation is created only at stage 4. Preparation
    # requires observation 1. Revocation can never turn idle into active.
    clear = {0x9118, 0x937a, 0x9d2c}
    assert writes('0x0438') == clear | {0x9930, 0x9bee, 0x1ebd8}
    assert all(op(p) == ('sts','0x0438, r1') for p in clear)
    for dest, test, take, n in ((0x9930,0x9912,0x991c,9), (0x9bee,0x9be4,0x9bec,4),
                                (0x1ebd8,0x1ebce,0x1ebd6,4), (0x7944,0x7920,0x7928,13),
                                (0x94b4,0x948c,0x9496,13)):
        span = back(dest,test)
        assert len(span) == n and not c.keys() & span
        assert r[take] == {test+6} and not back(dest,take) - span
        assert {k for k in span if test+6 in r[k]} == {take}
        branch = 'breq' if take in (0x991c,0x9496,0x1ebd6) else 'brne'
        assert op(test+6)[0] == branch
    assert g[0x1ebd4] == {0x1ebd6,0x1ebdc} and g[0x1ebf2] == {0x1ebf4,0x1ebfa}

    # Bit 0 in the evidence byte is sticky until the foreground consumes
    # it. The IRQ revocation sets it even when the observation is idle.
    masks = {0x90be:0xf9, 0x9126:0xe3, 0x9372:0xe3, 0x93e8:0xe3,
             0x93fa:8, 0x9434:4, 0x98ce:16}
    assert writes('0x0439') == masks.keys() | {0x910c,0x1ebe4}
    for pc, value in masks.items():
        reg = op(pc)[1].split(', ')[1]
        assert op(pc-6) == ('lds',reg+', 0x0439')
        assert op(pc-2) == ('andi' if value & 1 else 'ori',f'{reg}, 0x{value:02x}')
        assert r[pc] == {pc-2} and r[pc-2] == {pc-6}

    # Every transition to 0 or 1 directly follows revocation. A store of
    # 2 requires 1 at 7920 or 3 in the revoke helper. Only 94b4 creates 3.
    reset = {0x9150:0x914c, 0x2e8d8:0x2e8d4}
    publish = {0x91c6:0x91b0, 0x9dd8:0x9dc2, 0xd880:0xd872,
               0x1ada4:0x1ad8e, 0x1fdd4:0x1fdbe, 0x23bac:0x23b96}
    assert writes('0x043c') == reset.keys() | publish.keys() | {0x7944,0x94b4,0x990e,0x1ebf6}
    assert op(0x990c) == ('ldi','r24, 0x04') and r[0x990e] == {0x990c}
    for dest, call in (reset | publish).items():
        span = back(dest,call)
        assert c[call] == 0x1ebce and not span & c.keys()
        assert len(span) == (1 if dest in reset else 5 if dest == 0xd880 else 6)
        if dest in reset:
            assert op(dest) == ('sts','0x043c, r1')
        else:
            assert op(dest-2) == ('ldi','r24, 0x01') and r[dest] == {dest-2}

    # Invariant at the next service: if the observation is nonzero,
    # then stage 4 or dirty, and never 3. Only 910c can consume dirty.
    # A dirty sample clears the observation before any further use.
    assert g[0x9114] == {0x9116,0x9118} and g[0x9116] == {0x912a}
    assert r[0x912a] == {0x9116,0x9126}
    assert all(op(p)[0] not in ('out','sei','call') for p in back(0x9118,0x9102))
    span = back(0x94b4,0x9102)
    watch = writes('0x0438') | writes('0x0439') | writes('0x043c')
    assert len(span) == 106
    assert span & watch == {0x910c,0x9118,0x9126,0x9150,0x91c6,0x94b4}
    # A surviving observation at 912a must therefore have stage 4.
    # Both direct stage stores before 948c give 0 or 1. The subcalls
    # and interrupts can revoke, but cannot take {0,1,4} to 2 or 3.
    todo, seen = [c[p] for p in span if p in c], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        if p in c:
            todo.append(c[p])
        todo.extend(g[p])
    assert len(seen) == 1517 and seen & watch == {0x1ebd8,0x1ebe4,0x1ebf6}
    assert 0x912a in span and back(0x948c,0x912a) <= span
    assert len(r[0x1ebce]) == 41 and c[0x2b444] == 0x1ebce
    assert len(back(0x1ebfa,0x1ebce)) == 15
    assert all(0x1ebce <= q < 0x1ebfa for p in g if 0x1ebce < p <= 0x1ebfa for q in r[p])
    span.add(0x9102)
    states = machine(g,c,span)
    assert len(states) == 18 and all(not o or z != 3 for o,d,z in states)
    # Dropping either the stage-4 requirement or observation retirement
    # must make a nonzero observation with fresh stage possible.
    for opts in ({'guard':False}, {'reset':False}):
        try:
            machine(g,c,span,**opts)
        except AssertionError:
            continue
        raise AssertionError('missing sensor invariant check')


def bounds(ins, irq, g, c):
    from pwm_sample_state import edge_cycles

    def charge(start, stop, choices):
        @cache
        def walk(p):
            if p == stop:
                return 0
            if not g[p]:
                assert ins[p][1] == 'ret'
                return irq['cost']('ret')
            return (walk(c[p]) if p in c else 0) + max(
                edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,)) + walk(q)
                for q in g[p] if q == choices.get(p,q))
        return walk(start)

    # joint.first checks both masks including the post-SREG delay.
    # If idle, both revocations skip the observation store. Otherwise
    # stage != 3 and both skip the stage store. The shorter early exits
    # with no revocation are included in each of the two graph walks.
    result = {}
    for cli, stop in ((0x15686,0x14c20), (0x29b16,0x29b46)):
        assert charge(cli,stop,{}) == joint.first(ins,irq,cli,tight=False) == joint.CALLERS[cli]
        limits = (charge(cli,stop,{0x1ebd4:0x1ebdc}), charge(cli,stop,{0x1ebf2:0x1ebfa}))
        assert limits == (FIRST[cli],)*2
        result[cli] = max(limits)
    return result


def retry(ins, irq):
    # Reuse the checked AGE/FLAG/E prices and entry cuts from
    # solo_tx_reentry_clock. At 2dc8a even an unsplit AGE retry has
    # signed(512 - base) > zero-extended phase >= 0. Hence adding any
    # 16-bit TOP plus one cannot saturate at the next entry.
    clock.anchors(ins,irq)
    for low, high in ((1,0xfeff),(0xff00,0x7fffffff)):
        assert -2**31 <= 512-high <= 512-low <= 511
        assert 512-low + 65535 + 1 < 0x1000000
    # Unsplit AGE <=382 and no saturation saves three. Split AGE <=386
    # and additionally no second match saves two. FLAG <=381, E <=285.
    return 386 - max(382-3, 386-3-2, 381, 285)


def profiles(original, cut, row, active, returns, pending, gap, *, first_zero_gap=None):
    assert first_zero_gap is None and (active[0],pending[0]) == (172,204)
    for seq in original(row,active,returns,pending,gap):
        for i, (f,t) in enumerate(zip(row,seq,strict=True)):
            if f != t:
                assert t-f in (172,204)
                seq = seq[:i] + tuple(x-cut for x in seq[i:])
                break
        yield seq


class Proof:
    def __init__(self, curves, cut):
        assert curves == FIRST and cut == 5
        self.curves, self.cut = curves, cut

    def refine(self, case):
        _,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
        out = dict(pairs)
        for empty in (True,False):
            group = {k for k in pairs if (k[0] == 0x31464 and k[1] in self.curves
                                          if empty else k[0] in clock.RETRY)}
            if not group:
                continue
            caps = table | adjusted if empty else table
            curves = {}
            expected = {0x31464:{1:555}, 0xe7a8:{1:561,2:563}, 0x2d216:{0:386}}
            for pc,p in group:
                assert costs[pc] == expected[pc] and (pc in dms.NULL) == empty
                curves[p] = caps[p]
                if p in self.curves:
                    assert caps[p][0] == joint.CALLERS[p]
                    curves[p] = (self.curves[p],) + tuple(caps[p][1:])
            walk = chain.walks if empty else partial(profiles,chain.walks,self.cut)
            entry = (short,{}) if empty else fresh
            with patch.object(chain,'walks',walk):
                result = chain.check(group,rows,fees,curves,*entry,costs,gap,pending,
                    allowed=partial(prices.allowed,tx=tx,earliest=first),prefixes=inside)
            for k in group:
                out[k] &= result.get(k,0)
                if not out[k]:
                    del out[k]
        return out


def prepare(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256'] == m.ARCHIVE and build.parts['elf'] == m.ELF
    assert b'00800432 0000001a D Printer::senseOffsetControl' in build.symbols.splitlines()
    start = build.text_size + 0x438 - 0x200
    assert build.flash[start:start+5] == bytes((0,0,0,0,1))
    root = Path(root).resolve()
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(hit[1],16):(len(bytes.fromhex(hit[2])),hit[3],hit[4])
           for line in build.listing.decode().splitlines() if (hit:=re.match(pattern,line))}
    _,g,r,c = fg.graph(build.flash[:build.text_size])
    anchors(ins)
    reject_changes(anchors,ins,{0x1ebe2:'r24, 0x02',0x9916:'r24, 0x03',0x9be8:'r25, 0x00',
        0x7924:'r24, 0x02',0x9490:'r18, 0x04',0x910a:'r25, 0xff',0x9114:'r18, 1',
        0x2dc70:'r23, 0x03',0x2dc88:'r15, r24',0xe6d4:'r17, 0x02'})
    joint.anchors(ins,irq)
    sensor(ins,g,r,c)
    proof = Proof(bounds(ins,irq,g,c),retry(ins,irq))
    proof.revocations = revoke.prepare(ins,irq,g,c)
    proof.fault = fault.check_graph(ins,irq,g,r,c)
    proof.faultclock = faultclock.check_graph(ins,irq,g,r,c,build.flash[:build.text_size])
    return proof
