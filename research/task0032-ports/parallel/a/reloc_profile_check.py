"""Price C27/C28 in Long with the .profile sidecar. Run reloc_math and
reloc_speed_check separately to check helper identity and cross-build equality.
Pass TRACE APP avr-objdump --pilot or --pins COMMIT SHA_A SHA_N.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path

from reloc_profile import ARM,START,INIT,STEP,speed
import reloc_speed_check as check
from solo_group_long_check import Clock,timeline


def sites(img):
    assert img.find('StepExecutor::armQueuedEnergy(')==ARM
    assert img.find('StepExecutor::initializeQueuedEnergy(')==START
    root,period=img.find('HAL::integerSqrt('),img.find('queuedEnergyPeriod(')
    for entry,target in ((0x368ca,root),(0x36864,period),(0x3664a,root),
                         (0x36652,period),(INIT-4,ARM),(STEP-4,ARM)):
        assert img.code[entry][:3]==(4,'call',(hex(target),))
    assert img.code[0x3776c][:3]==(2,'rjmp',('.-1002',))
    assert 0x3776e-1002==STEP


def measure(d,events):
    clock=Clock(d['rows'])
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==12191
    first=clock.irq(x[0])-1
    assert [clock.irq(t) for t in x]==list(range(first+1,first+1+len(x)))
    lo,hi=clock.calls[first][1],clock.calls[first+len(x)][2]
    all_cpu=timeline(d,lo,hi)
    assert all_cpu['calls']==len(x)+1
    rate=[min(14939,isqrt(457140*min(k,len(x)-k))) for k in range(len(x)+1)]
    costs={'period':[],'root':[],'pair':[],'arm':[]}
    slots=[[] for _ in x]
    assert all(a[0]<b[0] for a,b in zip(events,events[1:]))
    for row in events:
        k=clock.irq(row[0])-first
        assert 0<=k<len(x)
        slots[k].append(row)
    previous=total=0
    for k,ops in enumerate(slots):
        a,b=rate[k:k+2]
        delay=(32000000+a+b-1)//(a+b)
        total+=delay
        if k:
            assert x[k-1]+delay<=clock.calls[first+k+1][0]
        if len(ops)==1:
            assert ops[0][1:]==[STEP,previous] and delay==previous and a==b==14939
            continue
        if k==0:
            assert ops[0][1]==START
            ops=ops[1:]
        else:
            assert k==489 or a!=14939 or b!=14939
        start,*helpers,end=ops
        assert start[1]==ARM and end[1:]==[STEP if k else INIT,delay]
        costs['arm'].append(clock.own(start[0],end[0]))
        if 0<b<14939:
            r,s,*helpers=helpers
            assert r[1:]==[0x368ca,457140*min(k+1,len(x)-1-k)]
            assert s[1]==0x368ce and s[2]>>16==b
            costs['root'].append(clock.own(r[0],s[0]))
        p,q=helpers
        assert p[1]==0x36864 and p[2]>>16==a+b and q[1:]==[0x36868,delay]
        costs['period'].append(clock.own(p[0],q[0]))
        if 0<b<14939:
            pair=clock.own(r[0],q[0])
            assert pair==costs['root'][-1]+12+costs['period'][-1]
            assert pair<=(990 if a<=b else 987)
            costs['pair'].append(pair)
        previous=delay
    assert total==14114208 and len(costs['period'])==len(costs['arm'])==979
    assert len(costs['root'])==len(costs['pair'])==976
    result={k:[len(v),min(v),max(v),sum(v)] for k,v in costs.items()}
    return dict(periodSum=total,reused=len(x)-979,first=lo,last=hi,cpu=all_cpu,own=result)


def controls(d,events):
    for pc,mask in ((0x368ca,1),(0x368ce,65536),(0x36864,65536),(0x36868,1),(STEP,1)):
        row=next(v for v in events if v[1]==pc)
        row[2]^=mask
        try:
            measure(d,events)
        except AssertionError:
            continue
        else:
            raise AssertionError('accepted wrong register contents at '+hex(pc))
        finally:
            row[2]^=mask


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('paths',nargs=3,type=Path)
    mode=arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true')
    mode.add_argument('--pins',nargs=3)
    args=arg.parse_args()
    trace,app,objdump=args.paths
    kind='pilot' if args.pilot else 'native'
    meta,raw=check.read(trace,kind,args.pins)
    img,inputs,image,_=speed.site.load_image(app,objdump)
    assert inputs==meta['input'] and image==meta['image']
    sites(img)
    data=check.normalize(json.loads(raw))
    check.split(data)
    side=Path(str(trace)+'.profile').read_bytes()
    content=json.loads(side)
    assert content['trace']==meta['trace'] and content['elf']==image['ELF']
    result=measure(data,content['events'])
    controls(data,content['events'])
    events=sha256(json.dumps(content['events'],separators=(',',':')).encode()).hexdigest()
    print(json.dumps(dict(**result,side=sha256(side).hexdigest(),events=events,releaseProof=False),sort_keys=True))
