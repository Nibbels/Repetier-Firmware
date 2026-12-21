"""Timed X-edge sweeps with 0, 1, 2 or 4 real G1 ahead of the same path.

Pass ROOT to replay the actual source tree, e.g. 59885aba. For overlays,
pass eaace79a as ROOT and --policy reference, reordered, single, damped,
mean or slot3. The first five use pace-common. The last uses pace-floor. The
executor and test fixture are unchanged across these two commits. Each
case key extends the six standard fields with jitter seed (zero for the
original profile), prefix length in G1, then 'publication' or 'offer'.
All 80 standard cases and four deterministic jitter schedules run at every
depth and both clocks. No writes to the firmware. The first measured G1
and any prefix are already admitted before initial timer service. Positive
depths share 60 X and four E steps ending at X10 E0.015625.
The fixture treats E0 as absent. Measured moves use the same E increments.
Whole-run E reversals include that prefix. Interior metrics exclude it
and the outer fifths.

The producer holds one G1 on a full ring. No debt for missed offers.
The zero-cost host distinguishes clocks only during queue blocking.
--work-us adds fixed time before each later admission with ideal timers
running. This sensitivity control does not execute parser, wire, thermal
or interrupt contention. No release or physical qualification.
"""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import accumulate
import io
import json
from pathlib import Path
import random
import runpy
import sys
import tempfile
from unittest.mock import patch


TOOLS=Path(__file__).resolve().parent
PROBE=runpy.run_path(str(TOOLS/'task0032-pace-edges.py'))
PREFIX={0:(),1:((60,4),),2:((45,3),(15,1)),4:((12,1),(18,1),(14,1),(16,1))}
SEEDS=(311,1301,3203,4201)


def profiles():
    source=list(PROBE['cases']())
    assert len(source)==80
    for key,deltas in source:
        _,_,_,delay,every,pause=key
        delays=[delay+(pause if every and not i%every else 0) for i in range(1,len(deltas))]
        yield (*key,0),deltas,delays
    # One copy of each geometry, feed and Advance setting, across all seeds.
    shapes={key[:3]:v for key,v in source}
    assert len(shapes)==38
    for seed in SEEDS:
        for label,deltas in shapes.items():
            rng=random.Random(seed)
            pauses=set(rng.sample(range(1,len(deltas)),len(deltas)//48))
            delays=[rng.randint(10000,30000)+(rng.randint(90000,180000) if i in pauses else 0)
                    for i in range(1,len(deltas))]
            assert sum(v>30000 for v in delays)==len(pauses)
            yield (*label,0,0,0,seed),deltas,delays


def trials():
    cases=list(profiles())
    assert len(cases)==232
    for depth in PREFIX:
        for anchor in ('publication','offer'):
            for key,deltas,delays in cases:
                yield (*key,depth,anchor),deltas,delays


def command(key,deltas,delays,work):
    _,adv,feed=key[:3]
    depth,anchor=key[-2:]
    prefix=PREFIX[depth]
    pre=sum(n for n,_ in prefix)
    x=-pre
    e=0
    mm=PROBE['MM_PER_STEP']
    values=[1,len(deltas)+depth,0,adv,10+x*mm,10,e/256,0,0,0,depth,int(anchor=='offer'),work]
    for dx,de in prefix:
        x+=dx
        e+=de
        values.extend((10+x*mm,10,e/256,feed,x+pre))
    assert x==0 and e==(4 if depth else 0)
    for i,steps in enumerate(accumulate(deltas)):
        if i:
            values.append(delays[i-1])
        values.extend((10+steps*mm,10,e/256+steps*mm/25,feed,steps+pre))
    return ' '.join(map(str,values))+'\n'


def instrument(base):
    text=PROBE['instrument'](base)
    def replace(src,after):
        nonlocal text
        assert text.count(src)==1,src
        text=text.replace(src,after)
    replace('const unsigned staged=timedPath ? 1 : 20;',r'''
    unsigned prefix,fromOffer,workUs;
    assert(timedPath && std::scanf("%u%u%u",&prefix,&fromOffer,&workUs)==3);
    const unsigned staged=prefix+1;
    uint64_t offered=0;''')
    replace('if (!i) leadX=x-x0step;', 'if (i==prefix) leadX=x-x0step;')
    replace('const uint64_t due=elapsedCpu+uint64_t(delay)*(F_CPU/1000000);',r'''
            const uint64_t anchor=fromOffer ? offered : elapsedCpu;
            offered=std::max(elapsedCpu,anchor+uint64_t(delay)*(F_CPU/1000000));
            const uint64_t due=offered+uint64_t(workUs)*(F_CPU/1000000);''')
    replace('const unsigned calls=timer1Calls;',r'''
        const unsigned queued=ring.count();
        const unsigned calls=timer1Calls;''')
    replace('assert(calls==timer1Calls);',r'''
        assert(calls==timer1Calls);
        assert(ring.count() && (i>=staged || (queued==i && !elapsedCpu)));
        auto& last=ring.slot((ring.writeIndex()+MoveQueue::capacity-1)%MoveQueue::capacity);
        std::printf("admit %u %llu %llu %u %u %u\n",i,
                    (unsigned long long)offered,(unsigned long long)elapsedCpu,
                    queued,unsigned(ring.count()),unsigned(last.stepProfile.vMax));''')
    return text


def audit(profile,work,edges,rates,admit,timed):
    key,deltas,delays=profile
    depth,anchor=key[-2:]
    offset=60 if depth else 0
    assert len(admit)==len(deltas)+depth
    offered=published=blocked=advances=0
    for j,(offer,pub,q,after,cap) in enumerate(admit):
        assert 0<=q<40 and q<=after<=40 and cap>0
        if j<=depth:
            assert q==j and not offer and not pub
            continue
        target=(offered if anchor=='offer' else published)+16*delays[j-depth-1]
        assert offer==max(published,target)
        wait=pub-offer-16*work
        assert wait>=0 and (not wait or q==39)
        blocked+=wait
        advances+=int(offer<published+16*delays[j-depth-1])
        offered,published=offer,pub
    assert published<=timed[-1]
    measured=admit[depth:]
    depths=[r[2] for r in measured]
    assert depths[0]==depth and measured[0][4]>0
    counts=[depths.count(q) for q in range(40)]
    assert sum(counts)==len(deltas)
    # A queue drain before the last move implies a later q0 publication.
    # Only the very first move of an unprimed path starts empty by design.
    assert counts[0]==timed[3]+int(depth==0)
    if depth:
        timed[0]-=60
        timed[1]-=4
    row=PROBE['audit'](key,deltas,edges[offset:],rates[offset:],timed)
    row.update(firstLimit=measured[0][4],q0=counts[0],q1=counts[1],
               q2to9=sum(counts[2:10]),q10plus=sum(counts[10:]),
               blocked=blocked,earlierOffers=advances,
               prefixTicks=edges[offset-1] if depth else 0,
               timeAfterPrefix=timed[-1]-(edges[offset-1] if depth else 0))
    return row


def run(root,fixture,work,profiles):
    first=PROBE['execute']
    inputs=[command(*p,work) for p in profiles]
    assert len(set(inputs))==len(profiles)
    with patch.dict(first.__globals__,instrument=instrument):
        lines=io.StringIO(first(root,fixture,inputs))
    edges,rates,admit,rows=[],[],[],[]
    for line in lines:
        if line.startswith('edge '):
            seq,cycles,rate=map(int,line.split()[1:])
            assert seq==len(edges)+1
            edges.append(cycles)
            rates.append(rate)
        elif line.startswith('admit '):
            i,*entry=map(int,line.split()[1:])
            assert i==len(admit)
            admit.append(entry)
        elif line.startswith('timed '):
            timed=list(map(int,line.split()[1:]))
            rows.append(audit(profiles[len(rows)],work,edges,rates,admit,timed))
            edges,rates,admit=[],[],[]
    assert len(rows)==len(profiles) and not edges and not rates and not admit
    # Without a full-ring wait or processing time both clocks must agree.
    publication={}
    for row in rows:
        key=row['case'][:-1]
        if row['case'][-1]=='publication':
            publication[key]=row
        elif not work and not publication[key]['blocked']:
            assert row==dict(publication[key],case=row['case'])
    return rows,sha256(''.join(inputs).encode()).hexdigest()


def emit(root,fixture,work):
    planner=root/'Repetier/MotionPlanner.cpp'
    digest=sha256(planner.read_bytes()).hexdigest()
    rows,schedules=run(root,fixture,work,list(trials()))
    assert sha256(planner.read_bytes()).hexdigest()==digest
    assert len(rows)==len({r['case'] for r in rows})==1856
    print(json.dumps(dict(planner=digest,schedules=schedules,cases=len(rows),
                          workUs=work,releaseProof=False),sort_keys=True))
    for row in rows:
        print(json.dumps(row,sort_keys=True))


def replay(root,policy,work):
    assert sha256((root/'research/task0044-lookahead/trace_replay.inc').read_bytes()).hexdigest()==(
        '9369f06fe718f54496c584181c8db99d3c18cae7b7be020c90e1d1b713396de0')
    if policy=='current':
        emit(root,root,work)
        return
    base=(root/'Repetier/MotionPlanner.cpp').read_text()
    assert sha256(base.encode()).hexdigest()=='a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024'
    driver='floor' if policy=='slot3' else 'common'
    change=runpy.run_path(str(TOOLS/f'task0032-pace-{driver}.py'))['experiment']
    with tempfile.TemporaryDirectory() as workdir:
        tmp=Path(workdir)
        (tmp/'Repetier').mkdir()
        for src in (root/'Repetier').iterdir():
            dst=tmp/'Repetier'/src.name
            if src.name=='MotionPlanner.cpp':
                dst.write_text(change(base,policy))
            else:
                dst.symlink_to(src)
        emit(tmp,root,work)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--policy',default='current',
                   choices=('current','reference','reordered','single','mean','damped','slot3'))
    p.add_argument('--work-us',type=int,default=0)
    args=p.parse_args()
    assert 0<=args.work_us<=10000
    sys.dont_write_bytecode=True
    replay(args.root.resolve(),args.policy,args.work_us)
