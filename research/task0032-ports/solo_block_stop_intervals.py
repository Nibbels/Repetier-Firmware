"""Both outcomes at X 4937, with arbitrary positive waiting time between the two zero calls."""
from pathlib import Path
import sys
import solo_block_intervals as model
import solo_block_visibility as visibility
from solo_block_finish import records
from solo_block_splice import joined,pause_limit
from solo_block_intervals_check import build,confirm,config,traces,G

# Zero-based event index. The outgoing zero only occurs on a stop.
PIVOT=5504


def prepare(d,timing):
    x,grid=visibility.squared(d)
    _,rows=visibility.construct(d)
    visibility.base.compare(d,x,rows)
    assert [pos for pos,slot,g,v in grid if not v] in ([0,6392],[0,4937,4937,6392])
    assert all(abs(a[-1]-b[-1])<=G for a,b in zip(grid,grid[1:]))
    samples,history=build(d,timing,[(v,g) for pos,slot,g,v in grid])
    zeros=[i for i,(v,g,dt) in enumerate(samples) if v==0]
    if len(samples)==7128:
        assert zeros==[0,PIVOT,PIVOT+1,7127]
    else:
        assert len(samples)==7127 and zeros==[0,7126]
    return samples,history


def drain_witness(d,path):
    # Three actual reverse pulses after entering drain. One unit has
    # already waited through the last X interval with opposite direction.
    samples,history=path
    assert history[-1]==((0,-3,-1),(51024,2930,2930),0)
    assert samples[-1]==(0,150,2930)
    assert history[-2]==((2,-1,1),(48094,),G)
    start=next(t for t,pc,*_ in d['eLog']['entries'] if pc==0x2eeb0)
    assert [(t-start,sign) for t,sign,up,n in d['extruder'] if t>=start and up]==[
        (176,-1),(2778,-1),(5341,-1)]


def pause(rows,states,timing):
    # Both zero calls publish the same zero target. The outgoing call
    # opens two units with matching direction. No base or drain intervenes.
    (a,lo,hi),(b,following,_) = rows[PIVOT:PIVOT+2]
    first,block=timing['first'],timing['block']
    complete=first+block
    assert a==(0,0,147) and b==(0,0,150)
    assert (lo,hi)==(1796,1769925) and following>complete
    assert states=={(2,0,-1):(-1,(),G,G)}
    onset=model.publish(states,a,first,G)
    assert onset=={(0,-2,-1):(first,(0,0),0,0)}
    assert pause_limit(onset,first,block)==complete


def controls(timing):
    first,block=timing['first'],timing['block']
    def invalid(states):
        try:
            pause_limit(states,first,block)
        except AssertionError:
            return
        raise AssertionError(('accepted damaged stop',states))
    invalid({(0,-1,1):(-1,(0,),0,0)})  # held singleton
    invalid({(1,-2,-1):(first,(0,0),0,0)})  # next zero would change lead
    invalid({(0,-2,-1):(-1,(0,0),0,0)})  # missing service deadline


def audit(label,paths,timing):
    samples,histories=zip(*paths)
    rows=list(model.bounds(samples))
    stopped=len(rows)==7128
    for slope in (G,None):
        verify=confirm(histories)
        def observe(i,states):
            verify(i,states)
            if stopped and i==PIVOT:
                pause(rows,states,timing)
            if stopped and i==PIVOT+2:
                assert states=={(0,0,-1):(-1,(),0,0)}
        result=model.solve(rows,timing,observe,slope=slope)
        assert result['base']==734
        print(label,len(paths),slope,result,flush=True)
        if stopped:
            # One interval is enough for all positive delays. A second zero
            # never rearms the timer. The combined interval is at least
            # 1 + following > F+B, so the exact length cannot affect
            # the remaining state, extremal age or pending balance.
            compressed=rows.copy()
            a,b=rows[PIVOT:PIVOT+2]
            compressed[PIVOT:PIVOT+2]=[(a[0],1+b[1],1+b[1])]
            short=model.solve(compressed,timing,slope=slope)
            assert result==dict(short,events=7128)
        yield result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply OBJDUMP original-build half-build block-root gap-root supply-root booking.json phase-root')
    objdump,original,half,block,gap,supply,booking,folder=(Path(x).resolve() for x in sys.argv[1:])
    paths={}
    feeds={}
    for name,image in [('reference',original),('half',half)]:
        timing=config(objdump,image,name,booking)[-1]
        for key,d in traces(name,block/name,gap/name,supply/name):
            paths[name,key]=prepare(d,timing)
            feeds[name,key]=d['blockFeed']
        if name=='reference':
            for key,d in records(folder):
                assert (name,key) not in paths
                paths[name,key]=prepare(d,timing)
                if key=='join1':
                    drain_witness(d,paths[name,key])
                feeds[name,key]=d['blockFeed']
        print(name,len(paths),'cumulative fixed checks',flush=True)
    stopped={k:v for k,v in paths.items() if len(v[0])==7128}
    assert set(stopped)=={('reference',x) for x in ('join1','joinA0','wait400')}|{('half','wait400')}
    through={k:v for k,v in paths.items() if k not in stopped}
    assert len(through)==40 and sum(len(v[0]) for v in paths.values())==313592
    groups={
        'joined-F5880': [v for k,v in through.items() if k[0]=='reference' and feeds[k]==5880],
        'joined-all': list(through.values()),
        'stopped-F5880': [v for k,v in stopped.items() if k[0]=='reference'],
        'stopped-all': list(stopped.values()),
    }
    for label,group in groups.items():
        tight,free=audit(label,group,timing)
        assert tight['age']<=free['age'] and set(tight['residual'])<=set(free['residual'])
        assert free['pending'][0]<=tight['pending'][0] and tight['pending'][1]<=free['pending'][1]
    controls(timing)
    for label,subset,expected in (
        ('F5880',groups['joined-F5880']+groups['stopped-F5880'],[165,86]),
        ('all',list(paths.values()),[2448,856]),
    ):
        for pooled in (False,True):
            result=joined(subset,timing,pooled)
            assert result['paths']==expected
            assert result['pending']==([-5,4] if pooled else [-3,4])
            assert result['residual']==[-3,-2,-1,0] and result['drain']==31862
            print(label,len(subset),'pooled',pooled,result,flush=True)
    print('44 fixed runs, 8 mixed and 4 G1 envelopes, 3 rejected changes, releaseProof=False')
