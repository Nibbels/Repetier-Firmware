"""N58 under the credit_x assumptions, using two regular Timer1 and the TX queue."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from parallel.d import credit_x, next_ack, solo6, x_prior

FRAME=640
HOST='62e749a896fd553afe502a267d3a09a636a48d23f1ec7b76bc1a7bd1299dbf87'
USB='15a89b0fb674f4eeec3dfa03201947f51d89a97ff2ab6a6880647c7333b5deb9'


def timing(p0,p1,regular,mask,rx):
    """Eight ends in the nominal case, at most four not paid in full."""
    plain=x_prior.earlier(p0,p1,regular,mask)
    early=8*FRAME+mask
    late=plain['nominal']-4*rx
    return dict(first=plain['one'],clamp=plain['clamped'],sticky=plain['sticky'],
                early=early,late=late,
                second=max(plain['clamped'],plain['sticky'],early,late))


def service(remaining,curve,flight,ends=15,b_flags=2,needed=3):
    """If fewer writes occur, bound all stretches containing foreground work."""
    if any(type(n) is not int or n<0 for n in (remaining,flight,ends,b_flags,needed)):
        raise ValueError('bad interrupt count or cost')
    if not needed or len(curve)<21 or any(a>b for a,b in zip(curve,curve[1:])):
        raise ValueError('bad target or foreground curve')
    # One RETI for every additional selection costs at least entry + RETI.
    returns=ends+b_flags+2+remaining//(8+5)
    openings=returns+needed
    fragments=needed+max(0,(openings-1)//20)
    cap=needed*FRAME+fragments*(curve[20]+flight)
    return dict(returns=returns,openings=openings,fragments=fragments,cap=cap)


def stock(published,ring,hardware):
    """Use only the count *after* LF58, all publications complete by R."""
    if not (type(published) is int and published>=0 and type(ring) is int and
            0<=ring<=63 and type(hardware) is int and 0<=hardware<=2):
        raise ValueError('bad transmitter state')
    return published-ring-hardware


def prove(prior,fg,paired,window):
    price=paired['services']
    regular,tx=prior['regular'],min(prior['writes'])
    assert (regular,tx,price['rxPublish'])==(285,74,82)
    cut=timing(3001,3001,regular,prior['masked'],price['rxPublish'])
    limit=window['work'][67]['last']
    need,n,phase=window['work'][67]['need'][0]
    assert (limit,need,n,phase)==(11252,7377,18,372)
    minimum=need-2*regular-3*tx
    assert (minimum,cut['second'])==(6585,6403)
    assert max(cut['first'],cut['second'])<minimum
    # n <= 16, g >= 68 and binding credits all fail the contrary hypothesis.
    assert credit_x.budget(16*FRAME)[0]<minimum
    assert window['work'][68]['need'][0][0]<=minimum+regular
    assert max(stock(84,r,h) for r in range(16) for h in range(3))==84
    active=[(r,h) for r in range(16) for h in range(3) if stock(84,r,h)<=67]
    assert active==[(15,2)] and stock(72,2,2)>=68
    latest=limit-2*FRAME-1
    assert (latest,(latest-1)//4096)==(9971,2)
    extra=need-1-minimum-2*regular
    bound=service(extra,fg['curves'][0],prior['priced']['maxInFlightInstructionCycles'],
                  n-3,(latest-1)//4096)
    assert extra==221 and bound['cap']==6420 and bound['cap']<minimum
    return dict(sha=paired['sha'],conditional=True,releaseProof=False,runHistory=False,
                regular=regular,tx=tx,cut=cut,latest=latest,extra=extra,service=bound,
                fg=minimum,marginAt6704=6704-minimum)


def run(source,arduino,native,credit,paired,prior,fg):
    if not __debug__:
        raise ValueError('enable assertions')
    if sha256(Path('joint_start.py').read_bytes()).hexdigest()!=HOST:
        raise ValueError('expected research base UART model')
    if sha256((source/'Repetier/UsbSerial.cpp').read_bytes()).hexdigest()!=USB:
        raise ValueError('expected X44 serial source')
    window=credit_x.run(credit,paired,prior)
    ack=next_ack.run(source,paired,arduino,native)
    with ZipFile(arduino) as z:
        header=z.read(next_ack.x_pair.BOARD+'/build/sketch/UsbSerial.h')
        assert b'transmitBufferSize = 64;' in header
        assert b'transmitCapacity = transmitBufferSize - 1;' in header
    earlier=json.loads(prior.read_bytes())
    assert earlier['writes']==[total for write,total in ack['costs'][26] if write]
    front=solo6.read(fg,solo6.PINS[1])
    return prove(earlier,front,json.loads(paired.read_bytes()),window)


if __name__=='__main__':
    if len(sys.argv)!=8:
        raise SystemExit('SOURCE 3006.zip 1442.zip credit_bound.txt 3006.json prior.json fg.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
