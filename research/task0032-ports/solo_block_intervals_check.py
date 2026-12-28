"""Cross-check variable-rate E envelopes against both fixed schedules and all motor traces."""
import json
from pathlib import Path
import sys
import solo_block_intervals as model
from solo_block_jitter import actual_path,config,inputs,measure,raster,replay_owner,traces
from solo_block_envelope import layout,energies,PROFILES,G,exact
from solo_block_serial import FEEDS
from solo_block_supply import WAITS


def squared(caps,stops):
    e=energies(caps,stops)[1]
    result=[]
    for i,((end,n,*_,gain),cap) in enumerate(zip(PROFILES,caps,strict=True)):
        for k in range(n+int(end in stops)):
            value=min(e[i]+G*k,e[i+1]+G*(n-k),cap**2)
            if result:
                assert abs(result[-1][0]-value)<=G
            result.append((value,gain))
    return result


def build(d,timing,grid=None):
    log,events,x=replay_owner(d,d['eLog'],timing,path=raster,amount=734,segments=256)
    updates,drain=inputs(d)
    if grid is None:
        _,stops,caps,_=layout(d)
        grid=squared(caps,stops)
        assert [model.isqrt(a) for a,g in grid]==exact(d)
    profile=iter(grid)
    samples=[]
    witnesses=[]
    energy=0
    history=actual_path(events,updates,drain)
    for i,(t,q,_) in enumerate(updates):
        end=updates[i+1][0] if i+1<len(updates) else drain
        key,opened=next(history)
        witnesses.append((key,tuple(t-x for x in opened),energy))
        if q is None:
            samples.append((None,None,end-t))
        else:
            energy,gain=next(profile)
            assert model.isqrt(energy)*gain==q
            samples.append((energy,gain,end-t))
    key,opened=next(history)
    witnesses.append((key,tuple(drain-x for x in opened),energy))
    assert next(history,None) is None and next(profile,None) is None
    prior=measure(d,timing,0,events)
    single=model.solve(model.bounds([samples]),timing,confirm([witnesses]))
    assert single['base']==734 and single['variable']==0
    for field in ('pending','age','residual','physical','drain'):
        assert single[field]==prior[field],(field,single,prior)
    assert single['age']>=max(log['longestPaid'][0],log['longestCancelled'][0])
    return samples,witnesses


def confirm(witnesses):
    def visit(i,states):
        for history in witnesses:
            key,ages,energy=history[i]
            _,upper,a,b=states[key]
            assert a<=energy<=b
            assert all(x<=y for x,y in zip(ages,upper,strict=True))
    return visit


def audit(paths,keys,timing):
    samples,histories=zip(*(paths[k] for k in keys))
    rows=list(model.bounds(samples))
    assert len(rows)==7127
    results=[]
    for slope in (G,None):
        info=model.solve(rows,timing,confirm(histories),slope=slope)
        assert info['base']==734
        results.append(info)
        print(len(keys),slope,json.dumps(info),flush=True)
    tight,free=results
    assert tight['age']<=free['age'] and set(tight['residual'])<=set(free['residual'])
    assert free['pending'][0]<=tight['pending'][0] and tight['pending'][1]<=free['pending'][1]
    return results


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply OBJDUMP original-build half-build block-root gap-root supply-root booking.json')
    objdump,original,half,block,gap,supply,booking=(Path(x).resolve() for x in sys.argv[1:])
    paths={}
    checked=0
    for name,folder in [('reference',original),('half',half)]:
        timing=config(objdump,folder,name,booking)[-1]
        for key,d in traces(name,block/name,gap/name,supply/name):
            sample=build(d,timing)
            checked+=len(sample[0])
            if key=='wait400':
                assert len(sample[0])==7128
            else:
                paths[name,key]=sample
        print(name,'fixed cases checked',checked,flush=True)
    assert checked==199558 and len(paths)==26
    audit(paths,[('reference',f'f{v}') for v in FEEDS],timing)
    for name in ('reference','half'):
        audit(paths,[(name,k) for k in ['f5880',*WAITS]],timing)
    audit(paths,list(paths),timing)
    print('28 fixed and 8 mixed envelopes, releaseProof=False')
