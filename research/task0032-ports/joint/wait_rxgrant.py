"""X44 #2995. No foreground positive-duty CLI between temperature ticks.

Start at the outer loop, with no pending tick, no panel action or reset.
Keep CALL continuations even for stopped or non-returning callees.
"""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfront as front

d,ack,fault = front.d,front.ack,front.fault
duty = d.duty
MANAGE,TICK,TEST = 0x2b740,0x70da,0xe406
TUNE = {0x393e8,0x3a026,0x3ad80}
ZERO = {0x2b04c,0x2b28c}
SERVICES = {0x8fee,0x9ed4,0x1f5ee,0x1fee0,0x3635c}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x70d2,'push r28','lds r28, 0x04d0','and r28, r28','breq .+8',
        'sts 0x04d0, r1','call 0x2b740','mov r24, r28','pop r28','ret ')
    row(0x15c10,'call 0x38e14')
    row(0xbdf6,'call 0xaba8')
    row(0xab1a,'call 0x2b168')
    row(0x2b232,'call 0x2aff0')
    for p in ZERO:
        row(p-4,'ldi r22, 0x00','ld r24, y','call 0xe3de')
    row(duty.DUTY,*(f'push r{n}' for n in (*range(9,18),28,29,1,1)),
        'in r28, 0x3d','in r29, 0x3e','cpi r24, 0x02','brcc .+20',
        'movw r14, r20','mov r11, r22','mov r17, r24','cpse r22, r1',
        'rjmp .+38','in r16, 0x3f','cli ','call 0xdc1e','out 0x3f, r16')
    row(0xe436,'in r10, 0x3f','cli ')


def restrict(graph,roots,skip):
    """Use the zero-duty edge only after checking every remaining caller."""
    ins,g,r,c = graph
    assert g[TICK]=={0x70dc,0x70e4} and g[TEST]=={0xe408,0xe40a}
    edges = g|{TICK:{0x70e4}}
    cold = ack.paths((ins,edges,r,c),roots,skip)
    assert not {0x70dc,0x70e0,MANAGE,duty.PID}&cold
    assert r[duty.DUTY]&cold==ZERO
    assert front.HEAT in cold  # Control without the argument restriction.
    safe = ack.paths((ins,edges|{TEST:{0xe40a}},r,c),roots,skip)
    assert not {0xe408,front.HEAT,duty.ARM}&safe
    assert {TEST,0xe40c,0xe40e,0xdc1e,0xe414,*ZERO}<=safe
    return cold,safe


def linked(ins,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x70d4:'r28, 0x04d1',TICK:'.+4',0x70e0:'0x2b742',
        0x2b048:'r22, 0x01',0x2b288:'r22, 0x01',0x2b28a:'r22, y',
        0xe400:'r22, r20',TEST:'r24, r1',0xe408:'.+36'})
    assert r[MANAGE]=={0x70e0} and r[0x38e14]=={0x15c10} and r[0x70d2]==SERVICES
    duty.chain(r,0x70d2,0x70d4,0x70d8,TICK,0x70dc,0x70e0)
    assert r[duty.DUTY]==set(duty.OFF)|{duty.PID}|TUNE
    assert all(c[p]==duty.DUTY for p in r[duty.DUTY])
    for p in ZERO:
        duty.chain(r,p-4,p-2,p)
    duty.chain(r,*range(duty.DUTY,TEST+2,2))
    assert g[0xe3fe]=={0xe400,0xe414} and g[0xe408]=={0xe430}
    graph = ins,g,r,c
    assert d.HEAD==0x36304 and d.ACTION==0x15700 and front.HEAT==0xe438
    broad = d.reach(graph,d.HEAD,{d.ACTION})
    assert len(broad)==75762 and {d.MACHINE,*d.ENTRY.values(),*SERVICES,front.HEAT}<=broad
    assert r[duty.DUTY]&broad==set(duty.OFF)|{duty.PID}
    assert {p for p in broad if ins[p][1] in ('ijmp','eijmp','icall','eicall')}=={0x70ca}
    cold,safe = restrict(graph,{d.HEAD},{d.ACTION})
    # Restoring panel actions exposes tuning without requiring a fresh tick.
    panel = d.reach((ins,g|{TICK:{0x70e4}},r,c),d.HEAD,set())
    assert {0x15c10,0x38e14,*TUNE}<=panel
    assert front.routes(ins,g,r,c)==39736
    skip = ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    _,profile = restrict(graph,{d.HEAD,*d.ENTRY.values()},skip)
    m104 = d.reach(graph,d.ENTRY[104],skip)
    assert {0xbdf6,0xaba8,0xab1a,0x2b168,0x2b232,0x2aff0}<=m104
    assert r[duty.DUTY]&m104==ZERO and 0x70d2 not in m104
    assert profile<=safe and (len(cold),len(safe),len(profile))==(72298,71972,35779)
    return dict(build=2995,outer=len(broad),tickZero=len(cold),zeroDuty=len(safe),
                ascii=len(profile),m104Callers=sorted(map(hex,ZERO)),excluded=hex(front.HEAT),
                conditional=True,tickTimingProved=False,physicalAcceptance=False)


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        with patch.object(fault,'check_graph',lambda *args:args):
            ins,_,g,r,c = fault.prepare(archive,root)
        return linked(ins,g,r,c)


if __name__=='__main__':
    print('WAIT_RXGRANT',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
