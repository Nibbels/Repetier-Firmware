"""X44 #2995. Empty RX FIFO after X3019 and X3157 inside packets N102 and N106."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmorecut as cut, wait_rxmorex as x
from joint import wait_rxrepeatspan as r

s,v,rx,fg,grid = r.s,r.v,r.rx,r.fg,r.grid
PINS = {
    'HIGHFG':r.PINS['HIGHFG'],
    'HIGHGRID':r.PINS['HIGHGRID'],
    'MOREX':'e6a05dcce4a91d8b0779dc3f0aee20a1bdab5255d79d025df1c9b3c0d1dd30ca',
}
# Within each packet: bytes read, last X, Timer1 RETI, next T, B, O, pending OFF.
POINT = {102:(6,3019,3512,4764,5006,4942,4878),106:(12,3157,7403,8776,8862,8798,None)}
STAMP = {102:(9534725,'3653aa0f15eba27cf52fde1b046ad979f6f78cfab5a5fa4328ab446d4c054d1e'),
         106:(9927976,'1e953d9f1fad4d0793ce2c7d6a73e6f8e944dc5d1b3a857dfeabac55d5380c5d')}


def verify(n,row):
    count,step,end,t,b,o,due = POINT[n]
    first = grid.TIMES[n-91]
    at,digest = STAMP[n]
    if (row['pc'],row['sp'])!={102:(0x3ba3a,8589),106:(0x26dba,8438)}[n] or (
            row['txenabled']!=0x98 or row['samples']!=1):
        raise ValueError('Different foreground or pressure counter')
    if (row['at']!=at or not first+end<at<=first+end+5 or row['last17'][-1]!=first+end
            or row['memory']!=digest or row['irq'] or not row['enabled'] or row['skip']
            or row['fifo'] or row['sticky'] or row['reads']!=row['received']
            or row['reads']!=68+22*(n-15)+count or not row['neutral']):
        raise ValueError('Different return or UART state')
    shape = x.initial(n,step,row['queue'][-1])
    shape.pop('packet')
    shape.pop('step')
    shape.pop('repeat')
    shape.update(nextT=first+t,nextB=first+b,nextO=first+o,nextA=first+due if due else None,
                 mask=519 if due else 517)
    if any(row[key]!=value for key,value in shape.items()):
        raise ValueError('Different active motion, E credit or next flag')
    for i,field in enumerate(('descriptorNow','successor','following')):
        tag = row['n']+i
        x.validate_slot(bytes.fromhex(row[field]),tag,row['remaining'] if not i else x.plan(tag)['dx'])
    last = row['compa'][-1]
    if due:
        if (row['flags'] or last[-1]-last[1]!=r.h.step.pulse.PULSE
                or not last[-1]<at<first+due or first+due-last[1] not in range(2553,2617)
                or row['ocrA']!=((due-o)//64-1)%256 or (due-o)%64):
            raise ValueError('Missing pending disable')
    else:
        cut.p.inactive(row)
        if last[-1]>=at:
            raise ValueError('Expected completed COMPA')
    if not (at<first+min(t,b,o,count*v.FRAME) and row['top']==row['nextT']-row['last']-1
            and row['counter0']==((at-first-o)//64)%256 and not row['flags']&5
            and row['xyz']==[step-1372,0,256] and row['z']==[256,256,0,0,0]):
        raise ValueError('Different timer boundary or Z balance')
    fg.timer(row)
    assert not fg.pressure(row,fg.END)
    assert fg.window(at,first+cut.TAIL)==0
    return dict(packet=n,count=count,step=step,at=at,nextT=first+t,nextB=first+b,
                nextO=first+o,nextA=shape['nextA'])


def separate(data,point):
    n,count,at = (point[k] for k in ('packet','count','at'))
    i = 68+22*(n-15)+count
    received,reads = data['received'],data['reads']
    uart = data['rows']['25']
    if not (received[i-1][0]<at+v.C<received[i][0] and uart[i-1][-1]<at+v.C<uart[i][1]
            and reads[i-1][1]<at+v.C<reads[i][1]):
        raise ValueError('A waiting run crosses the cut')
    for vector,key in ((17,'nextT'),(22,'nextB'),(23,'nextO'),(21,'nextA')):
        times=data['rows'][str(vector)]
        prior=max(q[-1] for q in times if q[0]<at+v.C)
        following=min(q[0] for q in times if q[0]>=at+v.C)
        assert prior<at+v.C
        if key=='nextA' and point[key] is None:
            assert following>v.C+grid.TIMES[n-91]+cut.TAIL
        else:
            assert following==point[key]+v.C
    return [uart[i-1][-1]-v.C,at,received[i][0]-v.C]


def finish(traces,inputs,stamps):
    if not __debug__:
        raise ValueError('Assertions required')
    front,cal,graph=[s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs,strict=True)]
    assert front['through']==cal['through']==fg.END and cal['first']==list(grid.TIMES)
    points=[]
    for n in POINT:
        point=verify(n,stamps[STAMP[n][0]])
        a=graph['motion'][n-98]
        assert a==x.trajectory(n)
        assert a['base']==[3019 if n==102 else 3156] and max(a['base']+a['joins'])<=point['step']
        assert all(x.name(k,d)=='plain' for k in range(point['step']+1,a['stop']) for d in (0,2))
        points.append(point)
    checks=[]
    for ms,(pin,_) in v.host.actual.PINS.items():
        data=v.host.actual.load(traces/f'pause-{ms}.json',pin)
        checks.append([separate(data,p) for p in points])
    assert len(checks)==4 and all(q==checks[0] for q in checks)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                points=points,checks=checks[0],prior=PINS)


def run(traces,*inputs):
    if len(inputs)!=len(PINS)+6:
        raise ValueError('Expected three reports and the six simulator inputs')
    *_,stamps=cut.observe(inputs[len(PINS):])
    return finish(traces,inputs[:len(PINS)],stamps)


def both(postfg,highfg,highgrid,morex,traces,*args):
    """Emit the two pinned rows from one simulator history."""
    if len(args)!=6:
        raise ValueError('Six simulation inputs required')
    images={}
    def capture(at,raw):
        if at in (*cut.SOURCES,cut.prior.BASE,cut.prior.START):
            images[at]=raw
    values=cut.observe(args,capture)
    before=cut.finish(*values,images,postfg,highfg,highgrid,morex,traces)
    after=finish(traces,(highfg,highgrid,morex),values[-1])
    return before,after


if __name__=='__main__':
    args=sys.argv[1:]
    if args[:1]==['--both']:
        before,after=both(*(Path(f).resolve() for f in args[1:]))
        print('WAIT_RXMORECUT',cut.p.line(before))
    else:
        after=run(*(Path(f).resolve() for f in args))
    print('WAIT_RXSPLITEMPTY',json.dumps(after,sort_keys=True))
