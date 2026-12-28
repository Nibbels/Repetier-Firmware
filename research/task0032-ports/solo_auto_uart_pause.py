"""X44 #2995, split a foreground publication from the shorter exit.

Use only after the reviewed RX checks, including solo_tx_cmp_repeat
and solo_tx_scan_arm. Keep the original RETI bounds in both branches.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_auto_build as builds
import solo_native_stack as fg
from solo_auto_uart import chain, dms, m, prices

PAUSE, STOP = 0x1a0fc, 0x277a0
THERMAL = 0x27796
BEFORE = {PAUSE:(), PAUSE-2:(1,), STOP:(), STOP-2:(1,), THERMAL:(2,3)}


def verify(code, edges, reverse, calls):
    """Anchor the predicates, the writes, and the post-OUT instructions."""
    def block(p, value):
        raw = bytes.fromhex(value)
        assert code[p:p+len(raw)] == raw, hex(p)

    # IN precedes each resumed CLI. Other foreground instructions cannot
    # jump straight into it with r28 holding a different interrupt mask.
    for p in (PAUSE,STOP):
        assert reverse[p]=={p-2}
        block(p-2,'cfb7 f894')
    # Pause. BREQ skips revokeObservationLocked and both nonzero choices.
    # After OUT, count POP (delayed), POP and RET.
    block(0x1a0fe,'0e9431bd 8823 41f0 0e94e7f5 81e0 d130 09f4 82e0 80936a0a '
                  'cfbf df91 cf91 0895')
    assert edges[0x1a104]=={0x1a106,0x1a116} and edges[0x1a10e]=={0x1a110,0x1a112}

    # Stop. BREQ taken reaches IN. Otherwise POP, JMP, PUSH, PUSH, IN
    # precede the thermal CLI. Its entire seventh delay stays unmodified.
    block(THERMAL,'19f0 cf91 0d949f3b')
    block(0x2773e,'cf93 df93 cfb7 f894')
    assert edges[THERMAL]=={0x27798,STOP-2} and edges[0x2779a]=={0x2773e}
    # Early exit OUT, POP, RET, then at most two clocks in each caller.
    block(0x277bc,'cfbf cf91 0895')
    callers = {0xf0a2:'85e6',0x15af6:'f4cf',0x33142:'20e0'}
    assert reverse[0x2778e]==callers.keys()
    for p,first in callers.items():
        assert calls[p]==0x2778e and edges[p]=={p+4}
        block(p+4,first)
    # No opening in beginSenseOffsetSelection. The nested SREG saves
    # restore the already masked status. Both revocations are leaf calls.
    block(0x24710,'0fb7 f894 1fb7 f894 0e94e7f5')
    block(0x24738,'1fbf')
    block(0x24762,'0e94e7f5')
    block(0x24770,'0fbf')
    # direct==0 skips CALL. Otherwise stopDirectMove either leaves the
    # byte alone or stores one of 3, 9, 8, 10. Until the third selection:
    # OUT, CALL (delayed), PUSH, IN. No assumption about heater writes.
    block(0x277d8,'80915608 8111 0f941611 cfbf 0e944c6e')
    block(0x2222c,'80915608 9fef 980f 9330 20f4 83e0 80935608 0895 '
                  '9aef 980f 9230 30f4 8630 11f0 89e0 f5cf 88e0 f3cf '
                  '8450 8230 90f7 8ae0 eecf')
    assert edges[0x277dc]=={0x277de,0x277e2} and calls[0x277de]==0x2222c
    assert {q for q in reverse[0x2223a] if 0x2222c<=q<0x2225e}=={
        0x22238,0x2224e,0x22252,0x2225c}
    assert calls[0x277e4]==0xdc98
    block(0xdc98,'cf93 cfb7 f894')


def masked(code, edges, calls, *, short):
    """Longest paths up to each OUT, including complete masked calls.

    The only nested SREG restores are masked too. Accept only the
    instruction families present on these acyclic paths. No EEPROM wait.
    """
    cuts = {0x1a104:0x1a116,0x277dc:0x277e2} if short else {}
    exits = (0x1a116,0x277bc,0x277e2)
    def clocks(p,q,x):
        if x & 0xfe0f in (0x9000,0x9200,0x900f,0x920f) or x & 0xd200 == 0x8200:
            return 2  # LDS/STS, POP/PUSH, ST(D) Y/Z
        if x >> 12 == 12:
            return 2  # RJMP
        if x & 0xf800 == 0xf000:
            return 1 if q==p+2 else 2
        if x & 0xfc00 == 0x1000:
            return (q-p)//2  # CPSE, including a skipped 4-byte CALL
        if x in (0x94f8,0xb70f,0xb71f,0xbf1f,0xbf0f):
            return 1
        assert x >> 12 in (3,5,6,7,14) or x & 0xfc00 in (0xc00,0x2000,0x2400), hex(p)
        return 1

    @cache
    def walk(p):
        if p in exits:
            return {p:0}
        x = fg.word(code,p)
        if p in calls:
            assert x & 0xfe0e == 0x940e
            child = walk(calls[p])
            assert child.keys()=={None}
            q, = edges[p]
            return {end:5+child[None]+t for end,t in walk(q).items()}
        if not edges[p]:
            assert x==0x9508
            return {None:5}
        result = {}
        for q in edges[p]:
            if q==cuts.get(p,q):
                price = clocks(p,q,x)
                for end,tail in walk(q).items():
                    result[end] = max(result.get(end,0),price+tail)
        assert result
        return result

    a,b = walk(PAUSE),walk(STOP)
    assert a.keys()=={0x1a116} and b.keys()=={0x277bc,0x277e2}
    assert walk(0x17a62)=={None:59} and walk(0x2222c)=={None:25}
    return a[0x1a116], b[0x277bc], b[0x277e2]


def prepare(archive):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    image = builds.inspect(archive)
    assert image.info['archiveSha256']==m.ARCHIVE
    assert image.parts['elf']==m.ELF and image.parts['hex']==m.HEX
    code = image.flash[:image.text_size]
    _, edges, reverse, calls = fg.graph(code)
    verify(code,edges,reverse,calls)
    for p in (0x1a104,0x1a110,0x1a114,0x27796,0x277dc,0x22238,0x2225a,0xdc9c):
        try:
            verify(code[:p]+bytes([code[p]^1])+code[p+1:],edges,reverse,calls)
        except AssertionError:
            continue
        raise AssertionError(('accepted change',hex(p)))
    assert masked(code,edges,calls,short=False)==(105,14,224)
    a,b,c = masked(code,edges,calls,short=True)
    assert (a,b,c)==(68,14,196)
    # OUT plus one delayed instruction. Track three openings only.
    pause = (a+3,a+5,a+10)
    early = (b+3,b+8,b+10)
    stop = tuple(max(x,c+y) for x,y in zip(early,(6,8,9),strict=True))
    return {p:tuple((prefix[-1] if prefix else 0)+x
                    for x in (pause if p in (PAUSE,PAUSE-2) else stop))
            for p,prefix in BEFORE.items()}


def published(row,active,returns,pending,gap,*,before,first_zero_gap=None):
    """Exclude exactly three new regular Timer1 entry opportunities.

    Pre-CLI selections are still possible. In this application no
    admitted first reentry can return before the seventh selection.
    """
    assert first_zero_gap is None
    yield row
    for j in range(7):
        if before<=j<before+3:
            continue
        yield row[:j]+tuple(row[j]+t for t in pending[:7-j])
        if j or row[j]>=gap:
            assert all(j+n>=7 for n in returns)
            yield row[:j]+tuple(row[j]+t for t in active[:7-j])


def refine(proof,case):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    assert proof.keys()==BEFORE.keys() and proof.keys().isdisjoint(adjusted)
    rest = dict(pairs)
    for p,prefix in BEFORE.items():
        n = len(prefix)
        for empty, entry in ((True,(short,{})),(False,fresh)):
            group = {k:b for k,b in pairs.items() if k[1]==p and (k[0] in dms.NULL)==empty}
            if not group or (n==2 and not empty):
                continue
            row = tuple(table[p])
            assert row[:n]==prefix and len(row)==7
            def check(curve):
                return chain.check(group,rows,fees,{p:curve},*entry,costs,gap,pending,
                    allowed=partial(prices.allowed,tx=tx,earliest=first),prefixes=inside)
            shorter = prefix+proof[p]+row[n+3:]
            assert all(x<=y for x,y in zip(shorter,row,strict=True))
            alternatives = [check(shorter)]
            if p==THERMAL:
                alternatives.append(check((1,3,6,8,10,11,row[6])))
            with patch.object(chain,'walks',partial(published,before=n)):
                alternatives.append(check(row))
            for k,b in group.items():
                missing = 0
                for other in alternatives:
                    missing |= b & other.get(k,0)
                if missing:
                    rest[k] = missing
                else:
                    del rest[k]
    return rest


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Pass the Arduino #2995 ZIP.')
    proof = prepare(Path(sys.argv[1]))
    print('RX_PAUSE', {hex(k):v for k,v in proof.items()}, 'releaseProof=False')
