"""X44 #2995, join live Timer5 segments to the TX progress and ACK clocks."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activereplay as replay, wait_notices as time, wait_activeblock as block

from joint import wait_activepoll as poll, wait_activegap_tx as thermal

fault,marker = replay.fault,replay.marker
RENEW,TOP,FRAME = 0xefce,12500,640
SPAN = (TOP+2)*256


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
        return pc
    row(0x361f0,'sts 0x0073, r1','sts 0x0121, r1','sts 0x0120, r1','sts 0x0122, r1',
        'sts 0x0125, r1','sts 0x0124, r1','ldi r24, 0xd4','ldi r25, 0x30','sts 0x0129, r25',
        'sts 0x0128, r24','ldi r24, 0x02','out 0x1a, r24','ldi r24, 0x04','sts 0x0121, r24')
    row(0xefa4,'lds r20, 0x0124','lds r21, 0x0125','lds r18, 0x0128','lds r19, 0x0129',
        'subi r18, 0x05','sbc r19, r1','sub r18, r20','sbc r19, r21','cpi r18, 0xd0',
        'sbci r19, 0x30','brcc .+62','sbic 0x1a, 1','rjmp .+58','subi r20, 0x2c',
        'sbci r21, 0xcf','sts 0x0129, r21','sts 0x0128, r20','call 0xd294')
    row(0x8b54,'in r18, 0x3f','cli ','lds r22, 0x04a9','lds r23, 0x04aa',
        'lds r24, 0x04ab','lds r25, 0x04ac','out 0x3f, r18','ret ')
    row(0xd490,'call 0x2a04a','lds r25, 0x066a','lds r18, 0x066b','cpi r24, 0x3f',
        'brne .+6','sts 0x04e9, r1')
    row(0xd4ca,'cp r20, r18','cpc r21, r19','breq .+32','ldi r18, 0x01',
        'sts 0x04e9, r18','sts 0x04e8, r25','sts 0x04e7, r24')
    assert [op(p) for p in (0xefa0,0xefa2,0xef26,0xf000)]==[
        ('and','r24, r24'),('breq','.+92'),('cli',''),('out','0x3f, r16')]
    for addr,owners in ((0x124,{0x35a8e,0x36204}),(0x125,{0x35a8a,0x36200}),
                        (0x128,{0x36210,RENEW}),(0x129,{0x3620c,0xefca}),
                        (0x121,{0x35a7e,0x35a98,0x361f4,0x3621a})):
        assert marker.writes(op,ins,addr)==owners
    assert {p for p in ins if op(p)[0]=='out' and op(p)[1].startswith('0x1a,')}=={0x35a92,0x36216}
    for i,owner in enumerate((0xa6d6,0xa6da,0xa6de,0xa6e2,0xa6e6)):
        assert marker.writes(op,ins,time.FRAC+i)=={owner}


def progress(k):
    """At most one ordinary renewal plus k extras between complete poll observations.

    The interval includes the second tail read of the next active poll.
    A continuously nonempty ring forces a retirement on every complete
    qualifying pass once UDR is ready. Allow one pass already in progress.
    """
    if type(k) is not int or k<0:
        raise ValueError('Bad additional renewal count')
    span = poll.intervals(k)*SPAN
    # In addition to both occupied hardware registers, count a possible
    # retirement overlapping the interval boundary and one tied completion.
    retired = 4+span//FRAME
    if retired>=65536:
        raise ValueError('Cannot exclude a 16-bit alias')
    h = time.ms_upper(span)
    quiet = time.ms_upper(2*SPAN+FRAME)
    return dict(renewals=k+1,clocks=span,retired=retired,completePollMs=h,
                noRetirementMs=quiet,ageMs=h+quiet,passes=h+quiet<2000)


def ack(size,other):
    """One forced retirement per disjoint pass after initial UDR delay.

    Use the second channel even for initially busy UDR. Include a
    partial initial and final pass, plus an extra frame of slack.
    """
    if type(size) is not int or not 1<=size<=8 or type(other) is not int or not 0<=other<56:
        raise ValueError('Bad ACK or other traffic')
    # A failed write of size s requires used >= 64-s > other.
    n = 63+other-(64-size)
    age = time.ms_upper(FRAME+(n+2)*SPAN)
    return dict(maxRetired=n,ageMs=age,passes=age<2000)


def check():
    if not __debug__:
        raise ValueError('Enable assertions')
    assert (time.PERIOD,block.TAIL,block.column.FRAME)==(16384,46,640)
    assert TOP==0x30d4==65536-0xcf2c and SPAN==3200512
    for i in range(65536):
        assert (((i-5)&65535)<0x30d0)==(5<=i<=TOP)
        assert (i-0xcf2c)&65535==(i+TOP)&65535
    assert replay.bounds()['v2']['maximum']==40
    out = [progress(k) for k in range(7)]
    assert [v['passes'] for v in out]==6*[True]+[False]
    assert out[0]['ageMs']==804 and out[0]['retired']==10005
    assert ack(8,0)['ageMs']==1803 and not ack(8,1)['passes']
    return dict(progress=out,ackOtherAtMost={str(s):max(k for k in range(56) if ack(s,k)['passes'])
                                          for s in range(1,9)})


def run(root,archive):
    result = check()
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    anchors(ins)
    replay.anchors(ins)
    assert poll.RENEW==RENEW and poll.MANAGE==thermal.START
    graph = (None,g,r,c)
    poll.anchors(ins)
    poll.ticks(graph)
    poll.service(graph)
    poll.compensation(graph)
    assert {thermal.FINISH,0x3b158}==r[poll.FEED]
    assert c[thermal.FINISH]==poll.FEED
    thermal.windows(ins,irq,g,r,c)
    own = thermal.prices(ins,g,c)
    assert own['toSecond']>FRAME and block.ready(98)['possible']==97
    fault.reject_changes(anchors,ins,{0x36218:'r24, 0x03',0xefc2:'0x1a, 2',0xefc6:'r20, 0x2d',
        0x8b5c:'r23, 0x04a9',0xd498:'r18, 0x066a',0xd4ce:'.+28'})
    marker.chain(r,0xefa4,0xefa8,0xefac,0xefb0,*range(0xefb4,0xefc4,2),0xefc6,0xefc8,0xefca,RENEW)
    body = replay.reach((None,g,r,c),0xd3c2,set())
    assert {0xd3de,0xd490,0xd498,0xd51c}<=body and RENEW not in body
    img = replay.tx.w.cold_boot.linked.Image(archive,replay.tx.w.image.BOARD)
    from pwm_sample_state import edge_cycles
    rates = time.timer(img,lambda p,q:edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,)))
    assert rates==[80,85]
    return dict(archive=fault.m.ARCHIVE,**result,millisISR=rates,liveTimer5Required=True,
                passToSecond=own['toSecond'],
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVECLOCK',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
