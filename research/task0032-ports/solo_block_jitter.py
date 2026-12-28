"""Ordered publication intervals for the mixed X44 blocks under the conditional E contract."""
from hashlib import sha256
from itertools import chain
import json
from pathlib import Path
import sys
from solo_block_serial_check import serial,config,replay_owner,raster
from solo_block_supply_check import PIN,WAITS
from solo_block_gap_check import GAPS,PIN as GAP_PIN
from solo_block_wait import longest
from solo_gain_feedback import cross,eligible,rearm,step

ZERO=(0,0,0)


def merge(group,key,due,opened):
    # Merge only equal lead, signed residual and motor direction.
    # Absolute due times retain their original clock even across a no-op.
    assert len(opened)==abs(key[1]) and bool(due)==eligible(*key[1:])
    if key in group:
        last,other=group[key]
        due=max(due,last)
        opened=tuple(map(min,opened,other))
    group[key]=(due,opened)


def publish(states,product,t,j,first):
    result={}
    for old,(due,ages) in states.items():
        new=step(old,product)
        p,q=old[1],new[1]
        if rearm(old,new,True):
            due=t+j+first if eligible(*new[1:]) else 0
        # The physical E position does not move during a publication.
        # Shrinking a target drops the furthest units first.
        common=min(abs(p),abs(q)) if p*q>0 else 0
        opened=ages[:common]+(t-j,)*(abs(q)-common)
        merge(result,new,due,opened)
    return result


def interval(after,t,b,j,block):
    assert b>t and j>=0
    result={}
    for key,(due,ages) in after.items():
        lead,p,m=key
        if not due:
            merge(result,key,0,ages)
            continue
        assert due>=t-j
        sign=1 if p>0 else -1
        if due>=b-j:
            merge(result,key,due,ages)
            # Direction may have changed without a pulse.
            if sign!=m:
                merge(result,(lead,p,sign),due,ages)
        # Longest possible duration, ignoring inherited cooldown.
        setup=2560 if sign!=m else 0
        for n in range(1,len(ages)+1):
            if setup+2304*(n-1)>=b-t+2*j:
                break
            q=p-n*sign
            latest=min(b+j,due+(n-1)*block)
            if not q or latest+block>=b-j:
                merge(result,(lead,q,sign),latest+block if q else 0,ages[n:])
    assert result
    return result


def inputs(d):
    log=d['eLog']
    drain=next(t for t,pc,*_ in log['entries'] if pc==0x2eeb0)
    calls=[r for r in log['entries'] if r[1]==0x2ee78 and r[-1]==17]
    updates=[(t,None,None) for t,pc,*_ in log['writes'] if pc==0x2d454]
    assert len(updates)==734
    for rate,lock,action in zip(d['rates'],d['locked'],calls,strict=True):
        t,speed,ptr,gain=rate
        u,saldo,lead=lock
        at,_,target,mask,irq=action
        assert t<u<at and not mask
        updates.append((at+22,speed*gain,(lead,saldo-65536 if saldo>=32768 else saldo,target)))
    updates.sort(key=lambda r:r[0])
    assert updates[-1][0]<drain and updates[-1][1]==0
    return updates,drain


def actual_path(events,updates,drain):
    # Derive the outstanding signed positions independently from the motor,
    # including no-op calls which do not write either signed word.
    target=base=motor=direction=i=0
    history={}
    for t,product,actual in [*updates,(drain,None,None)]:
        while i<len(events) and events[i][0]<t:
            at,kind,value=events[i]
            if kind=='step':
                motor+=value
            elif kind=='dir':
                direction=value
            else:
                target+=value
                base+=int(kind=='base')
            sign=1 if target>motor else -1
            history={(sign,pos):history.get((sign,pos),at)
                     for pos in range(motor+sign,target+sign,sign)}
            i+=1
        real=target-base,target-motor,direction
        if actual is not None:
            assert real[:2]==actual[:2] and step(real,product)[0]==actual[2]
        yield real,tuple(history.values())
    assert all(kind in ('step','dir') for at,kind,value in events[i:] if at>=drain)


def measure(d,timing,j,events):
    first,block,last=(timing[k] for k in ('first','block','drain'))
    assert (first,block,last)==(19585,6666,18530)
    updates,drain=inputs(d)
    states={ZERO:(0,())}
    actual_states=actual_path(events,updates,drain)
    check=cross(timing,updates,drain,True) if not j else None
    age=0
    low=high=left=right=ambiguous=0
    def track(positions,end,final=False):
        nonlocal age
        for key,(due,opened) in positions.items():
            for n,at in enumerate(opened):
                bound=end+j
                if final:
                    bound+=last+n*block
                elif due:
                    bound=min(bound,due+n*block)
                assert bound>=at
                age=max(age,bound-at)
    for i,(t,q,actual) in enumerate(updates):
        end=updates[i+1][0] if i+1<len(updates) else drain
        key,opened=next(actual_states)
        assert all(lo<=at for lo,at in zip(states[key][1],opened,strict=True))
        after=publish(states,q,t,j,first)
        track(after,end)
        if q is not None and len({l for l,p,m in after})>1:
            ambiguous+=1
        states=interval(after,t,end,j,block)
        if check:
            other,_=next(check)
            assert other=={k:max(0,due-end) for k,(due,_) in states.items()},i
        for l,p,m in chain(after,states):
            low=min(low,p)
            high=max(high,p)
            left=min(left,l-p)
            right=max(right,l-p)
    key,opened=next(actual_states)
    assert all(lo<=at for lo,at in zip(states[key][1],opened,strict=True))
    assert next(actual_states,None) is None
    assert all(not l for l,p,m in states)
    track(states,drain,True)
    residual=sorted({p for l,p,m in states})
    return dict(j=j,age=age,pending=[low,high],physical=[left,right],choices=ambiguous,
                residual=residual,drain=last+(max(1,max(map(abs,residual)))-1)*block)


def traces(name,block,gap,supply):
    for folder,files,pin in (
        (block,[f'f{v}' for v in serial.FEEDS],'6cc921097ef6ad723a4ce80cea5a17ff2f78d1a6ce362d5edfca66cb71c8e698'),
        (gap,[f'wait{ms}' for ms in (*GAPS,400)],GAP_PIN),
        (supply,list(WAITS),PIN[name])):
        digest=sha256()
        for key in files:
            raw=(folder/(key+'.json')).read_bytes()
            digest.update(sha256(raw).digest())
            if folder!=gap or key=='wait400':
                yield key,json.loads(raw)
        assert digest.hexdigest()==pin


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply OBJDUMP image reference|half block-dir gap-dir supply-dir booking.json')
    name=sys.argv[3]
    assert name in PIN
    objdump,build,_,block,gap,supply,booking=(Path(x).resolve() for x in sys.argv[1:])
    timing=config(objdump,build,name,booking)[-1]
    for key,d in traces(name,block,gap,supply):
        previous=None
        log,events,x=replay_owner(d,d['eLog'],timing,path=raster,amount=734,segments=256)
        assert log['longestSubsequent'][0]==longest(d)['age']
        observed=max(log['longestPaid'][0],log['longestCancelled'][0])
        for j in (0,64,640):
            row=measure(d,timing,j,events)
            for estimate,actual in (('pending','peak'),('physical','physicalMinusBase')):
                assert row[estimate][0]<=log[actual][0] and row[estimate][1]>=log[actual][1]
            assert log['status'][0] in row['residual']
            assert log['lastE']<=log['drains'][0]+row['drain']
            assert row['age']>=observed
            if previous:
                assert row['age']>=previous['age'] and row['choices']>=previous['choices']
                for field in ('pending','physical'):
                    assert row[field][0]<=previous[field][0] and row[field][1]>=previous[field][1]
                assert set(previous['residual'])<=set(row['residual'])
            print(name,key,json.dumps(row),flush=True)
            previous=row
    print(name,'14 traces, 42 envelopes, releaseProof=False')
