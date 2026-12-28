"""Combine complete speed profiles at equal squared G1 boundary speeds."""
from collections import defaultdict
from solo_block_envelope import PROFILES,G
from solo_block_intervals_check import confirm
import solo_block_intervals as model


def pieces(path):
    samples,history=path
    i=0
    for end,width,count,*_,gain in PROFILES:
        stop=end==4937 and len(samples)==7128
        j=i+width+count+int(stop or end==6392)
        segment=samples[i:j]
        goal=samples[j][0] if j<len(samples) else 0
        assert segment[0][0] is not None and goal is not None
        assert all(g in (gain,None) for value,g,t in segment)
        assert sum(g is None for value,g,t in segment)==count
        assert (goal==0)==(stop or end==6392)
        if not goal:
            assert segment[-1][0]==0
        yield segment,goal,history[i:j+1]
        i=j
    assert i==len(samples)==len(history)-1


def pause_limit(opened,first,block):
    # At zero lead the next zero cannot rearm the service. In every
    # admitted state here the direction is aligned or |p| >= 2. A
    # later pulse consumes one unit, leaving the direction aligned.
    assert opened and all(l==0 and p<=-2 and left>=0
                          for (l,p,m),(left,*_) in opened.items())
    last=max(left+(abs(p)-1)*block for (l,p,m),(left,*_) in opened.items())
    end={(0,0,-1):(-1,(),0,0)}
    assert model.advance(opened,last+1,last+1,block)[0]==end
    # The upper endpoint is excluded. One tick less may retain a unit.
    assert (0,-1,-1) in model.advance(opened,last,last,block)[0]
    possible,_=model.advance(opened,1,last+1,block)
    assert model.publish(possible,(0,0,150),first,G)==possible
    return last


def joined(paths,timing,pooled=False):
    first,block,last=(timing[k] for k in ('first','block','drain'))
    latest=0
    before={0:model.ZERO}
    counts={0:(1,0)}
    edges=maximum=age=low=high=left=right=0
    layers=zip(*(pieces(p) for p in paths),strict=True)
    for layer,(end,*_) in zip(layers,PROFILES,strict=True):
        groups=defaultdict(list)
        all_times=defaultdict(list)
        for seg,goal,witness in layer:
            shape=tuple((v,g) for v,g,t in seg)
            groups[shape,goal].append((seg,witness))
            if pooled:
                for i,(v,g,t) in enumerate(seg):
                    all_times[i].append(t)
        edges+=len(groups)
        next_counts=defaultdict(lambda:[0,0])
        after=defaultdict(dict)
        for (shape,goal),matches in groups.items():
            entry=shape[0][0]
            current=before[entry]
            # A second zero call at the same X position belongs to
            # the next G1. Only this extra event changes the row length.
            for stopped,total in enumerate(counts[entry]):
                branch=int(stopped or (end==4937 and not goal))
                next_counts[goal][branch]+=total
            schedules,histories=zip(*matches)
            verify=confirm(histories)
            for i,(band,lo,hi) in enumerate(model.bounds(schedules)):
                verify(i,current)
                if pooled:
                    lo,hi=min(all_times[i]),max(all_times[i])
                opened=model.publish(current,band,first,G)
                if end==4937 and not goal and i==len(shape)-1:
                    if not pooled:
                        assert current=={(2,0,-1):(-1,(),G,G)}
                    limit=pause_limit(opened,first,block)
                    latest=max(latest,limit)
                    # All durations above limit give the same settled
                    # state and no greater age. Keep one representative.
                    lo,hi=1,limit+1
                for l,p,m in opened:
                    high=max(high,p)
                    low=min(low,p)
                    left=min(left,l-p,l)
                    right=max(right,l-p,l)
                maximum=max(maximum,len(opened))
                current,elapsed=model.advance(opened,lo,hi,block)
                age=max(age,elapsed)
            verify(i+1,current)
            for key,record in current.items():
                model.add(after[goal],key,*record)
        before,counts=after,next_counts
    assert set(before)=={0} and set(counts)=={0}
    assert all(l==0 for l,p,m in before[0])
    residual=sorted({p for l,p,m in before[0]})
    for _,ages,_,_ in before[0].values():
        for n,a in enumerate(ages):
            age=max(age,a+last+n*block)
    return dict(edges=edges,paths=counts[0],pause=latest,maxStates=maximum,pending=[low,high],
                physical=[left,right],age=age,residual=residual,
                drain=last+(max(1,max(map(abs,residual)))-1)*block)
