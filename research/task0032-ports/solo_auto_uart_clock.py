"""X44 #2995, applyCurrentSettings following the direct WAIT return."""
from functools import partial
from pathlib import Path
import sys

import solo_auto_build as builds
from solo_auto_uart import chain,dms,m,prices

TX, CLI = 0xec26,0xa95a


def verify(code):
    def block(p,hexdata):
        body = bytes.fromhex(hexdata)
        assert code[p:p+len(body)]==body, hex(p)

    # IN, CLI, four LDS, CP and three CPC, BREQ to the SREG restore.
    block(0xa958,'cfb7 f894 80913a0a 90913b0a a0913c0a b0913d0a c816 d906 ea06 fb06 99f0')
    assert 0xa976+2*19==0xa99c
    block(0xa99c,'cfbf c114 d104')
    # Otherwise four STS and the mandatory masked resetClock call.
    # The only optional call left before OUT is startTimer, already
    # covered by the foreground no-rearm proof.
    block(0xa976,'c0923a0a d0923b0a e0923c0a f0923d0a 0e940ff6 '
                 '8091350a 9091360a 60916e00 61ff 0f94d676')
    assert 2*0xf60f==0x1ec1e and 2*0x176d6==0x2edac
    # Every branch rejoins by 1ec68. ANDI r18,0xfd clears bit 1.
    block(0x1ec1e,'80913a0a 90913b0a a0913c0a b0913d0a 8832 9105 a105 b105 c0f4 '
                  '2091420a 2223 a1f0 40913e0a 50913f0a 6091400a 7091410a 452b 462b '
                  '472b 21f4 20916e00 21ff 04c0 88e2 90e0 a0e0 b0e0 '
                  '20916e00 2d7f 20936e00 80933e0a 90933f0a a093400a b093410a 0895')
    # Keep one delayed instruction after OUT. The following CPC is also
    # open and costs one clock. Retain all later original maxima.
    first = 1+4*2+4+2+1+1
    assert first==17
    return first,first+1


def prepare(archive):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256']==m.ARCHIVE and build.parts['elf']==m.ELF
    code = build.flash[:build.text_size]
    proof = verify(code)
    for p in (0xa974,0xa988,0xa99c,0x1ec36,0x1ec6c,0x1ec70):
        try:
            verify(code[:p]+bytes([code[p]^1])+code[p+1:])
        except AssertionError:
            continue
        raise AssertionError(('accepted change',hex(p)))
    return proof


def refine(proof,case):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    key = TX,CLI
    rest = dict(pairs)
    if key not in rest:
        return rest
    assert TX in dms.NULL and costs[TX]=={0:625} and CLI not in adjusted
    row = tuple(table[CLI])
    assert row[:2]==(158,159) and proof==(17,18)
    # No earlier selection after TX inside the returning Timer1 or
    # before the resumed CLI. An earlier compare flag cannot enter after
    # the mask bit is cleared. Retain pending and active Timer1 tails.
    for cap,start in ((proof+row[2:],first),(row,2531)):
        assert not chain.check([key],rows,fees,{CLI:cap},short,{},costs,gap,pending,
            allowed=partial(prices.allowed,tx=tx,earliest=start),prefixes=inside)
    del rest[key]
    return rest


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Pass the Arduino #2995 ZIP.')
    print('RX_CLOCK',prepare(Path(sys.argv[1])),'releaseProof=False')
