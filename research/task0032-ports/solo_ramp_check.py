"""Reconcile complete #2995 Solo ramp traces with helper results and IRQ intervals."""
from bisect import bisect_left, bisect_right
from collections import Counter
from math import isqrt
import json
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile
from unittest.mock import patch

import solo_e_check as demand
import solo_first
import solo_endpoint_print_check as printed
import solo_timer_entries as entry
from solo_ramp import packets


class Clock:
    def __init__(self,rows):
        entry.entries(rows,306)
        self.calls=rows['17']
        self.begin=[s for _,s,e in self.calls]
        self.extra=sorted((s,e,int(v)) for v,j in rows.items() if v!='17' for _,s,*_,e in j)
        self.when=[s for s,e,v in self.extra]

    def irq(self,t):
        i=bisect_right(self.begin,t)-1
        assert i>=0 and self.calls[i][1]<=t<self.calls[i][2]
        return i

    def own(self,t,end):
        i=self.irq(t)
        assert t<end<=self.calls[i][2]
        a,b=bisect_left(self.when,t),bisect_left(self.when,end)
        assert not a or self.extra[a-1][1]<=t
        assert not b or self.extra[b-1][1]<=end
        return end-t-sum(v-u for u,v,_ in self.extra[a:b])


def total(xs):
    return [len(xs),min(xs),median(xs),max(xs),sum(xs)] if xs else []


def examine(d,name,timing):
    assert len(d['packets'])==len(d['acknowledgements'])==5
    assert d['case']==name and d['adc13']==107 and d['adcLost']==0
    with patch.object(solo_first,'packets',packets):
        age=solo_first.wire(d,name)
    printed.base.clocks(d)
    et,net,width=printed.motor(d)
    assert width==(31 if et else None)
    cmd=d['commands']
    assert len(cmd)==12 and all(t<u for t,u in zip(cmd,cmd[1:]))
    clock=Clock(d['rows'])
    x=[t for t,a,s,r,pc,n in d['pulses'] if t>cmd[7] and a==0 and r]
    where=[clock.irq(t) for t in x]
    samples=d['sample']
    assert len(x)==3048 and where==list(range(where[0],where[0]+3048))
    # Independent integer profile for the pinned 20 mm move. The split
    # has a full-speed junction and the exact same 1524+1524 distances.
    speed=[min(14939,isqrt(457140*min(k,3048-k))) for k in range(3049)]
    denom=[a+b for a,b in zip(speed,speed[1:])]
    ideal=[(32000000+den-1)//den for den in denom]
    first=where[0]-1
    data={'C27':[],'C28':[],'arm':[],'pair':[]}
    roots={}
    prices={}
    armed=set()
    pending={}
    periods={}
    callers={0x2cc20:0x2cc24,0x2cc28:0x2cc2c,0x2cea0:0x2cea4,0x2ce3a:0x2ce3e}
    assert all(a[0]<b[0] for a,b in zip(samples,samples[1:]))
    for t,p,value,v,depth in samples:
        assert v==17
        i=clock.irq(t)
        if p in callers or p==0x2cc84:
            kind='arm' if p==0x2cc84 else 'C27' if p in (0x2cc28,0x2ce3a) else 'C28'
            assert kind not in pending and 0<=i-first<len(x)
            pending[kind]=t,p,value
        elif p in callers.values() or p in (0x2cf98,0x2d9c0):
            kind='arm' if p in (0x2cf98,0x2d9c0) else 'C27' if p in (0x2cc2c,0x2ce3e) else 'C28'
            if kind=="arm" and kind not in pending:
                assert p==0x2d9c0 and value==periods[i-1] and i not in periods
                periods[i]=value
                continue
            assert kind in pending
            first_call,site,arg=pending.pop(kind)
            assert i==clock.irq(first_call) and (kind=='arm' or callers[site]==p)
            own=clock.own(first_call,t)
            data[kind].append((own,t-first_call))
            if kind=='C27':
                den=arg>>16
                assert i not in prices and den==denom[i-first]
                prices[i]=value
                if i in roots:
                    start=roots[i]
                    measure=clock.own(start,t)
                    assert measure<=(990 if i-first<489 else 987)
                    data['pair'].append((measure,t-start))
                assert den>0 and (32000000+den-1)//den==value,(den,value)
            elif kind=='C28':
                assert i not in roots and arg==457140*min(i-first+1,3047-i+first)
                roots[i]=first_call
                assert 0<arg<2**31 and isqrt(arg)==value>>16,(arg,value>>16)
            else:
                assert i in prices and value==prices[i] and i not in armed
                armed.add(i)
                assert value>0 and i not in periods
                periods[i]=value
    assert not pending
    assert list(periods)==list(range(first,first+3048)) and list(periods.values())==ideal
    assert set(roots)=={first+i for i in range(3048) if 0<speed[i+1]<14939}
    assert sorted(i-first for i in armed if 489<=i-first<2559)==(
        [489,1524] if name=='split' else [489])
    assert len(armed)==len(prices)==979+(name=='split') and len(roots)==len(data['pair'])==976
    assert sum(ideal)==4312912 and 0<cmd[9]<x[0]<x[-1]<cmd[10]
    # The observer also sees the common return PC on a reuse.
    # An unchanged period is valid only on the interior constant section.
    skipped=set(periods)-armed
    assert all(speed[i-first]==speed[i-first+1]==14939 for i in skipped)
    launches=[clock.irq(t)-first for t,p,*_ in samples if p==0x2ceb2]
    assert launches==([0,1524] if name=='split' else [0])
    assert all(t<cmd[10] for t,axis,s,r,*_ in d['pulses'] if t>cmd[7])
    coords=[36,28,40]
    high=[None]*3
    hits=[]
    positions=[coords.copy()]
    for t,axis,s,r,pc,n in d['pulses']:
        assert 0<=axis<=2 and (not hits or t>hits[-1]) and n==bisect_right(cmd,t)
        if r:
            assert high[axis] is None
            high[axis]=s
            coords[axis]+=1 if s else -1
        else:
            assert high[axis]==s
            high[axis]=None
        if t>=cmd[7]:
            assert (axis,s) in ((0,True),(2,False))
        hits.append(t)
        positions.append(coords.copy())
    assert high==[None]*3 and coords==[4480,0,251]
    assert [s['commands'] for s in d['states']]==[0,1,1,7,7,12,12]
    for s in d['states']:
        assert s['edges']==bisect_right(hits,s['at']) and s['xyz']==positions[s['edges']]
        assert not (s['lines'] or s['queued'] or s['e'] or s['loss'] or s['terminal'])
    for n,(t,row) in enumerate(zip(cmd,d['checkpoints'],strict=True),1):
        j=bisect_right(et,t)
        assert row==[n,t,*positions[bisect_right(hits,t)],net[j],j]
    assert d['checkpoints'][7][2:]==[1432,0,256,0,0]
    assert d['checkpoints'][-2][2:]==[4480,0,251]+([0,0] if name=='dry' else [224,468])

    def line(trace,bases):
        assert len(bases)==224
        # The split is exact in both axes. Splitting at 1524:112
        # leaves all raster indices unchanged.
        for j,t in enumerate(bases):
            k=j*3048//224
            assert k==bisect_right(x,t) and clock.irq(t)==where[k]
        return x

    if name!='dry':
        result,events,_=demand.replay_owner(d,d['eLog'],timing,path=line,amount=224,segments=1+(name=='split'))
        assert result['paid']==234 and result['maxLead']==21 and result['cancelled']==16
        assert result['peak']==[-2,2] and result['bound']['refined']==[-2,3]
        assert result['lastOwner']<cmd[10] and result['lastE']<result['drains'][0]
        assert result['lastX']<result['retire']<result['lastE']
        assert Counter(s for _,s,r,_ in d['extruder'] if r)=={1:229,-1:5}
    else:
        assert not et and not d['rows']['21']
        result=None
    deltas=[]
    for i,(l,r) in enumerate(zip(x,x[1:]),1):
        due,s,e=clock.calls[where[i]]
        own=clock.own(s,r)
        price=ideal[i]
        fields=(price,due-l-price,s-due,own,r-s-own)
        assert min(fields)>=0 and sum(fields)==r-l
        cpu=clock.own(s,e)
        deltas.append((i,r-l,*fields,cpu,e-s))
    def section(lo,hi):
        part=[row for row in deltas if lo<=row[0]<hi]
        assert len(part)==hi-max(lo,1)
        return [total(v) for v in list(zip(*part))[1:]]
    profile=[section(0,489),section(489,2559),section(2559,3048)]
    # The wall interval between equal-rate X edges differs from the
    # matched selection-to-selection window by its two end prefixes.
    left,right=where[488],where[2558]
    start,stop=clock.begin[left],clock.begin[right]
    visits=clock.calls[left:right]
    own=sum(clock.own(s,e) for _,s,e in visits)
    interior=sum(e-s for _,s,e in visits)-own
    before=x[488]-start
    after=x[2558]-stop
    irq=Counter()
    for s,e,v in clock.extra:
        if start<=s<stop:
            assert e<=stop
            irq[v]+=e-s
    background=stop-start-own-sum(irq.values())
    assert len(visits)==2070 and background>=0 and sum(irq.values())>=interior
    assert stop-start-before+after==profile[1][0][-1]
    assert own+interior>2070*1072 and (own>2070*1072)==(name!='dry')
    if name!='dry':
        # Even deleting both entire arm() bodies could not pay the
        # plateau deficit on these unchanged traces.
        assert own-2*max(own_cost for own_cost,_ in data['arm'])>2070*1072
    plateau=dict(own=own,nested=interior,interrupts=irq,foreground=background,
                 selection=stop-start,firstPrefix=before,lastPrefix=after)
    calls=clock.calls[first:where[-1]+1]
    wall=calls[-1][-1]-calls[0][1]
    cpu=sum(clock.own(s,e) for _,s,e in calls)
    assert len(calls)==3049 and all(0<a<=b for values in data.values() for a,b in values)
    assert profile[1][0][0]==2070 and profile[1][1][-1]==2070*1072
    assert min(profile[1][6][1:4])==(1021 if name=='dry' else 1229)
    assert profile[1][-1][-1]>2070*1072
    summary={k:[total([a for a,b in values]),sum(b-a for a,b in values)] for k,values in data.items()}
    return dict(name=name,wire=age,profile=profile,plateau=plateau,helpers=summary,owner=result,
                wall=wall,cpu=cpu,nested=sum(e-s for _,s,e in calls)-cpu,
                full=x[-1]-x[0],drain=cmd[-2]-x[-1])


def linked(archive):
    assert entry.bypass(archive)==306
    with ZipFile(archive) as z:
        elf=z.read(entry.BOARD+'/build/Repetier.ino.elf')
    # The return PC 0x2d9c0 has two incoming edges, one skips arm().
    for pc,words in ((0x2cea0,'0e94cf6e'),(0x2ce3a,'0f942a65'),
                     (0x2cf94,'0f944266'),(0x2d9bc,'0f944266'),(0x2dda8,'0bce')):
        data=bytes.fromhex(words)
        assert elf[148+pc:148+pc+len(data)]==data


def controls(d,timing):
    def sample(pc):
        return next(x for x in d['sample'] if x[1]==pc)
    changes=[(sample(0x2cea0),2),(sample(0x2cea4),2),(sample(0x2ce3a),2),
             (sample(0x2ce3e),2),(sample(0x2cf98),2),(sample(0x2cc84),3),
             (d['reads'][-1],2),(d['checkpoints'][-2],5),(d['extruder'][-1],0),
             (d['rows']['22'][-1],0),(d['pulses'][-1],2)]
    for row,i in changes:
        saved=row[i]
        row[i]=saved^(65536 if i==2 and row[1] in (0x2cea4,0x2ce3a) else 1)
        try:
            examine(d,'split',timing)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',row,i))
        finally:
            row[i]=saved
    return len(changes)


def main(archive,booking,folder):
    linked(archive)
    demand.endpoint.terms(booking)
    timing=json.loads(booking.read_text())['timing']
    results=[]
    for name in ('dry','wet','split'):
        d=json.loads((folder/(name+'.json')).read_text())
        results.append(examine(d,name,timing))
    negatives=controls(d,timing)
    assert [r['profile'][1][0][-1] for r in results]==[3376231,3718457,3719295]
    assert [r['full'] for r in results]==[5981334,6486958,6481927]
    assert all(r['helpers']['pair'][0]==[976,253,267,456,271385] for r in results)
    assert negatives==11
    print(json.dumps(dict(board=entry.BOARD,build=2995,releaseProof=False,
                          cases=results,negativeChecks=negatives),indent=2))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply ZIP2995 booking.json folder-with-three-traces')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
