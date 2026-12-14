"""Independent execution oracle for finite one-step X/XE and eight-step X/XE chains.

This scope derives rates from declared inputs, occupancy and serviced ticks,
replays the recorded publication history, and calculates the reachable energy
at each logical boundary. No executor clock, root or period supplies an input.
It does not cover DMS reduction, stop, arbitrary repeat lengths or short humps.
"""
from bisect import bisect_right
from collections import defaultdict
from math import isqrt
import struct
import hashlib

import printline_layout as pl
import g1_eight_step as eight
from g1_queue_witness import lookahead_outcome, validate_tail_publication
from g1_stream_linked import make_manifest, CASES
from g1_period_scope import declared_oracle, x_pair_expectation


def one(items):
    a, = items
    return a


def raw_grid(snapshot):
    return struct.unpack_from('<II', bytes.fromhex(snapshot['immutableHex']), 38)


def slot_energy(profile, entry, reserve):
    """One logical step, full rate, independent reach/stop intersection."""
    ceiling=profile['maximumRate']**2
    acceleration=profile['acceleration']
    drop=2*acceleration
    assert 0<=entry<=ceiling and 0<=reserve<=ceiling and acceleration>0
    low,high=max(0,entry-drop),min(ceiling,entry+drop,reserve)
    assert low<=high, 'unreachable stopping reserve'
    r0,r1=isqrt(entry),isqrt(high)
    d=r0+r1 or isqrt(min(ceiling,acceleration))
    assert d>0
    period=(32000000+d-1)//d
    return dict(ordinal=1,remainingBefore=1,entryRate=r0,exitEnergy=reserve,
                clock=dict(ticks=high,steps=(ceiling+drop-1)//drop,peak=r1,epochs=0),
                period=period,profile=profile,periodStoreExpected=True)


def contract(row, root, layout):
    case=row['case']
    multistep = case in eight.CASES
    assert (multistep or case in ('x-quarter-96','xe-quarter-96')) and row['inputs']==CASES[case]
    e_steps = 4 if case in eight.XE else 0
    mixed = case in eight.RATIOS
    advance = bool(row['inputs'].get('advanceMs'))
    barriers = ({33,45,73,81,89} if advance else {33,45,89}) if mixed else set()
    steps = eight.N if multistep else 1
    oracle=declared_oracle(root,row['board'])
    manifest,expected=make_manifest(oracle['initial'],CASES[case])
    initial=row['initialPlanner']
    for key,value in oracle['initial'].items():
        assert initial[key]==value, ('declared initial state',key)
    wire=b''.join(manifest.frames)
    assert row['inputFrameSha256']==hashlib.sha256(wire).hexdigest() and row['inputBytes']==len(wire)
    p=row['actualPlanner'];fg=row['actualForeground']
    # A full ring covers >100k interrupt masks. Check disjointness first,
    # then resolve the unique containing interval by predecessor search.
    masks=fg['observedIclearIntervals']
    assert all(a<b for a,b in masks) and all(a[1]<=b[0] for a,b in zip(masks,masks[1:]))
    mask_starts=[a for a,b in masks]
    def mask_at(t):
        j=bisect_right(mask_starts,t)-1
        assert j>=0 and t<masks[j][1]
        return masks[j]
    assert p['lookaheadSchema']=='pair-snapshot-commit-v1'
    assert p['repeatSchema']=='shared-slot-logical-generations-v1'
    assert p['gridSchema']=='live-suffix-generation-mask-v1'
    assert [r['line'] for r in p['logicalCommits']]==list(range(1,129 if multistep else 97))
    for commit,spec in zip(p['logicalCommits'],expected):
        assert commit['endpointXYZ']==spec['endpointXYZ'] and commit['published']==bool(spec['primarySteps'])
        assert commit['extrusionPlannerHex']==spec['ePlannerHex'] and commit['moveTargetHex']==spec['moveTargetHex']
    expected={s['line']:s for s in expected if s['primarySteps']}
    order=tuple(expected)
    all_states={s['generation']:s for s in p['generations']}
    states={g:s for g,s in all_states.items() if g>0}
    pubs={s['generation']:s for s in p['publications']}
    acts={s['generation']:s for s in p['activations'] if s['generation']>0}
    assert list(states)==list(pubs)==list(acts)==list(order)
    assert len(pubs)==len(p['publications']) and len(all_states)==len(p['generations'])
    counts=p['countEvents'];stamps=[e['cycle'] for e in counts]
    assert stamps==sorted(set(stamps)) and stamps[0]==0
    assert all(0<=e['count']<=pl.QUEUE_CAPACITY for e in counts)
    count_at=lambda t: counts[bisect_right(stamps,t)-1]['count']
    calls=defaultdict(list)
    for c in p['completedCalls']:calls[c['line'],c['kind']].append(c)
    rates = eight.projections(row,calls,count_at) if multistep else None
    occ={};nominal={}
    for g,spec in expected.items():
        s=states[g];assert s['expected']==spec
        axis=spec['primaryAxis'];assert axis in ((0,) if multistep else (0,3)) and spec['primarySteps']==steps
        if mixed:
            e=eight.RATIO_E[g-1]
            assert spec['deltaSigned']==[8,0,0,e]
            assert spec['leadGain']==(max(0,e)*4096//25 if advance else 0)
        elif e_steps:
            assert spec['deltaSigned']==[8,0,0,4]
            assert spec['leadGain']==(655 if eight.XE[case]['advanceMs'] else 0)
        else:
            assert spec['deltaSigned']==[steps*int(i==axis) for i in range(4)]
        prep=one(calls[g,'PrintLine::prepareQueueMove('])
        ex=one(calls[g,'ExtrusionPlanner::prepareSteps(']);geo=one(calls[g,'PrintLine::setSegmentGeometry('])
        checked=one(calls[g,'MotionPlanner::prepareCheckedMove('])
        assert prep['start']<ex['start']<ex['end']<geo['start']<geo['end']<checked['start']<checked['end']<s['publicationCycle']<prep['end']
        q=count_at(ex['end'])
        assert q>0
        for e in counts:
            if ex['end']<e['cycle']<=geo['start']:
                # Only the ratio oracle above checks every intermediate
                # projection. Keep the original fixed-depth domain intact.
                if mixed:
                    assert e['kind']=='retire' and 0<e['count']<q
                else:
                    assert e['count']==q
        assert count_at(prep['start'])==prep['countAtEntry']
        occ[g]=q
        maximum=(rates[g]['maximum'] if multistep else
                 oracle['pacing']['x' if axis==0 else 'e'][q]['maximum'])
        acc=oracle['derivation']['xAcceleration'] if axis==0 else oracle['eAcceleration']
        for snapshot in (s['publication'],s['latest'],acts[g]):
            assert snapshot['maximumRate']==maximum and snapshot['acceleration']==acc
            assert snapshot['deltaSigned']==spec['deltaSigned'] and snapshot['primaryAxis']==axis
            assert snapshot['leadGain']==spec['leadGain'] and snapshot['remaining']==steps
        assert s['publicationCycle']==pubs[g]['cycle']<s['activationCycle']==acts[g]['cycle']<s['retirementCycle']
        assert s['consumed']==steps and s['nominal']==spec['deltaSigned']
        nominal[g]=dict(maximumRate=maximum,acceleration=acc)
    repeats={r['line']:r for r in p['repeatTransactions']}
    assert len(repeats)==len(p['repeatTransactions']) and repeats
    first_to_second={r['generation']:g for g,r in repeats.items()}
    assert len(first_to_second)==len(repeats)
    assert not set(first_to_second)&set(repeats)
    shared=tuple((a,b) for a,b in zip(order,order[1:]) if first_to_second.get(a)==b)
    assert len(shared)==len(repeats)
    # All real publication and mutation events in chronological order. A
    # shared descriptor has one incarnation and two logical owners.
    # Rebuild the physical ring ledger, including the three declared carry-ins.
    assert tuple(g for g in all_states if g<0)==(-3,-2,-1)
    assert [all_states[g]['slot'] for g in (-3,-2,-1)]==[0,1,2]
    retire={r['generation']:r for r in p['retirements']}
    assert list(retire)==list(all_states) and len(retire)==len(p['retirements'])
    for g,r in retire.items():
        assert r['cycle']==all_states[g]['retirementCycle'] and r['slot']==all_states[g]['slot']
        assert r.get('sharedSlotRetained',False)==(g in first_to_second)
    count=3;ring=[-3,-2,-1];write=3
    ring_changes=[(pubs[g]['cycle'],'publish',g) for g in order if g not in repeats]
    ring_changes += [(r['cycle'],'retire',g) for g,r in retire.items() if g not in first_to_second]
    ledger=[dict(cycle=0,count=3,kind='declared-prefix')]
    for t,kind,g in sorted(ring_changes):
        if kind=='publish':
            assert all_states[g]['slot']==write
            assert write not in {all_states[h]['slot'] for h in ring}
            assert pubs[g]['countBefore']==count and pubs[g]['writeIndex']==(write+1)%pl.QUEUE_CAPACITY
            ring.append(g);write=(write+1)%pl.QUEUE_CAPACITY;count+=1
        else:
            first=ring.pop(0);assert first_to_second.get(first,first)==g
            count-=1;assert retire[g]['countAfter']==count
        ledger.append(dict(cycle=t,count=count,kind=kind))
    assert not ring and count==0 and counts==ledger
    transactions=[];seen={};active={};pair_count=0;grid_count=0
    for g in order:
        if g not in repeats:transactions.append((pubs[g]['cycle'],'publish',g,pubs[g]))
    for rec in p['oldTailTransactions']:transactions.append((rec['end'],'pair',rec['generation'],rec))
    for rec in p['repeatTransactions']:transactions.append((rec['end'],'repeat',rec['generation'],rec))
    for rec in p['gridTransactions']:transactions.append((rec['stores'][-1]['cycle'],'grid',rec['generation'],rec))
    transactions.sort();assert len({r[0] for r in transactions})==len(transactions)
    pair_by_line={r['line']:r for r in p['oldTailTransactions']};assert len(pair_by_line)==len(p['oldTailTransactions'])
    # Review both pair guards, including non-admission. Compute the common
    # X pair rates independently of the observed planner endpoints.
    for g in order:
        call=one(calls[g,'MotionPlanner::updateLookahead(']);rec=call['lookahead']
        if mixed:
            assert rec['advanceEnabled'] is advance
        out=lookahead_outcome(rec,advance if mixed else None)
        assert out==rec['outcome'] and call['callerRestored'] is True
        assert rec['bindings']==layout['pairPublication']
        assert count_at(call['start'])==call['countAtEntry']
        raw=one([r for r in fg['completedCalls'][rec['bindings']['selection']['function']] if r['start']==call['start']])
        assert raw['end']==call['end'] and raw['planner']=={k:v for k,v in call.items() if k not in ('start','end','callerRestored','ownBodyCycles','inclusiveBodyCycles')}
        for k in ('selection','commit'):
            sample=rec[k]
            if sample is not None:
                assert sample['binding']==layout['pairPublication'][k]
                assert sample['pc']==sample['binding']['readPc'] and sample['address']==sample['binding']['countAddress']
                assert sample['interruptsEnabled'] is False
                assert call['start']<sample['cycle']<call['end'] and count_at(sample['cycle'])==sample['value']
                mask_at(sample['cycle'])
        if multistep:
            # The signed-E series admits the declared compatible pairs.
            # A change in printing/travel ownership can require a real stop.
            assert (rec['publication'] is not None)==(g!=1 and g not in barriers)
            if g in barriers:
                assert out==dict(admitted=False, reason='incompatible-pair')
            draft = repeats[g]['draft'] if g in repeats else states[g]['publication']
            assert draft == dict(rec['newestAfter'],joinFlags=rec['newestAfter']['joinFlags']|128)
            eight.check_geometry(draft,rates[g],expected[g]['leadGain'])
        if rec['publication'] is None:
            assert g not in pair_by_line and rec['newestAfter']['startRate']==0
        else:
            t=rec['publication'];a=t['generation'];assert pair_by_line[g]==t
            validate_tail_publication(t,rec,[mask_at(t['start'])])
            assert a in expected and expected[a]['primaryAxis']==expected[g]['primaryAxis']==0
            want=(eight.pair(rates[a],rates[g]) if multistep else x_pair_expectation(oracle,occ[a],occ[g]))
            assert t['after']['endRate']==want['exitRate']
            assert rec['newestAfter']['startRate']==want['entryRate']
        draft=dict(rec['newestAfter'],joinFlags=rec['newestAfter']['joinFlags']|128)
        if g in repeats:assert repeats[g]['draft']==draft
        else:assert states[g]['publication']==draft
    def live(g,t):
        s=states[g];second=first_to_second.get(g)
        return s['publicationCycle']<t<states[second or g]['retirementCycle']
    def stores(rec,values,sites):
        ss=rec['stores'];cycles=[x['cycle'] for x in ss]
        assert len(ss)==len(values) and set(x['offset'] for x in ss)==set(values)
        assert cycles==sorted(set(cycles))
        a,b=mask_at(cycles[0])
        assert cycles[-1]<b
        assert a==rec['maskStart']
        for s in ss:
            assert (s['old'],s['value'])==values[s['offset']] and s['interruptsEnabled'] is False
            assert s['pc'] in sites
            assert s['address']==int(rec['before']['address'],16)+s['offset']
            assert any(a<=s['cycle']<b for a,b in fg['foregroundSlices'])
            assert not any(i['start']<=s['cycle']<i['end'] for i in row['irqSpans'])
    def protected(rec,cycle,depth):
        slot=rec['slot'];n=rec['count'];read,write=rec['readIndex'],rec['writeIndex']
        assert n==count_at(cycle) and n>=3+depth
        assert (read+n)%pl.QUEUE_CAPACITY==write
        assert (slot-read)%pl.QUEUE_CAPACITY==n-1-depth>=2
        assert all(count_at(s['cycle'])==n for s in rec['stores'])
        live_slots={all_states[h]['slot']:h for h in all_states if h not in repeats
                    and all_states[h]['publicationCycle']<cycle<all_states[first_to_second.get(h,h)]['retirementCycle']}
        assert len(live_slots)==n and set(live_slots)=={(read+i)%pl.QUEUE_CAPACITY for i in range(n)}
        assert live_slots[slot]==rec['generation']
    for cycle,kind,g,r in transactions:
        if kind=='publish':
            assert g not in seen and r['countAfter']==r['countBefore']+1==count_at(cycle)
            snap=states[g]['publication'];assert not snap['flags']&96 and not snap['joinFlags']&64
            assert all(r[k]==v for k,v in snap.items())
            seen[g]=snap
        else:
            assert g in seen and r['before']==seen[g] and cycle<states[g]['activationCycle']
            snap=seen[g];slot=snap['slot']
            if kind=='pair':
                pair_count+=1
                assert r['countAtCommit']>=3
                after=r['after'];assert after==dict(snap,endRate=after['endRate'],joinFlags=snap['joinFlags']|2)
            elif kind=='repeat':
                second=r['line'];assert second not in seen and first_to_second[g]==second
                protected(r,cycle,0);assert slot==r['slot'] and r['writeIndex']==(slot+1)%pl.QUEUE_CAPACITY
                assert snap['flags']==0 and snap['endRate']>0 and snap['joinFlags']&128
                draft=r['draft'];assert draft['flags']==0 and draft['startRate']>0 and draft['endRate']==0
                assert draft['immutableHex']==snap['immutableHex'] and not (draft['joinFlags']^snap['joinFlags'])&~2
                assert draft['remaining']==snap['remaining']==steps and draft['primaryAxis']==0
                values={pl.V_END:(snap['endRate']&255,0),pl.V_END+1:(snap['endRate']>>8,0),0:(snap['joinFlags'],snap['joinFlags']&~2),1:(0,32)}
                repeat_layout=layout['repeatPublication']
                assert r['guardPc']==repeat_layout['guardPc'] and count_at(r['start'])==r['count']
                a,b=mask_at(r['start'])
                assert a==r['maskStart']<=r['start']<r['end']<b
                stores(r,values,repeat_layout['storePcs'])
                assert r['stores'][-1]['offset']==1 and r['start']<r['stores'][0]['cycle']
                after=dict(snap,endRate=0,joinFlags=snap['joinFlags']&~2,flags=32)
                assert r['after']==after==states[second]['publication']
                assert states[second]['repeatOf']==g and pubs[second]['countBefore']==pubs[second]['countAfter']==r['count']
                assert pubs[second]['cycle']==cycle and states[second]['slot']==slot
                seen[second]=after;active[g]=second
            else:
                grid_count+=1; suffix=r['suffix'];depth=len(suffix)-1
                assert depth>=1;protected(r,cycle,depth)
                assert suffix[0]==[slot,[g,active.get(g)]]
                limits=[];credit=0;prev=nominal[g]['maximumRate'];gain=None;previous=snap
                for i,(idx,(h,j)) in enumerate(suffix[1:],1):
                    assert idx==(slot+i)%pl.QUEUE_CAPACITY and h in seen and live(h,cycle)
                    assert seen[h]['slot']==idx and j==active.get(h)
                    assert states[h]['activationCycle']>cycle
                    successor=seen[h]
                    assert previous['primaryAxis']==successor['primaryAxis']==0
                    if mixed:
                        assert previous['deltaSigned'][:3]==successor['deltaSigned'][:3]==[8,0,0]
                        x,y=previous['deltaSigned'][3],successor['deltaSigned'][3]
                        assert (x>0)==(y>0) and (x<0)==(y<0)
                        # Even using the smaller E calibration, the common
                        # rate cannot exhaust the admitted E jump budget.
                        assert abs(x-y)*min(prev,nominal[h]['maximumRate'])/(8*256) < 12-3/256
                    else:
                        assert previous['deltaSigned']==successor['deltaSigned']==[steps,0,0,e_steps]
                    assert previous['direction']==successor['direction']
                    assert previous['joinFlags']&successor['joinFlags']&128
                    assert not (previous['joinFlags']^successor['joinFlags'])&24
                    assert bool(previous['leadGain'])==bool(successor['leadGain'])
                    assert previous['endRate']>0 and successor['startRate']>0
                    previous=successor
                    m=nominal[h]['maximumRate'];limits.append(credit+min(prev,m)**2)
                    step_credit=min(1<<30,2*nominal[h]['acceleration']*steps*(2 if j is not None else 1))
                    if gain is None:gain=step_credit
                    credit+=step_credit;prev=m
                reserve=min(credit,*limits);assert reserve>0
                oldbytes=bytes.fromhex(snap['immutableHex']);newbytes=struct.pack('<II',reserve,gain)
                if depth>1:
                    assert snap['joinFlags']&64 and raw_grid(snap)[1]==gain
                    newbytes=newbytes[:4]+oldbytes[42:46]
                if snap['joinFlags']&64:assert reserve>raw_grid(snap)[0]
                values={0:(snap['joinFlags'],snap['joinFlags']|64)}
                for i in range(4 if depth>1 else 8):values[40+i]=(oldbytes[38+i],newbytes[i])
                stores(r,values,layout['gridPublication']['storePcs']);after=dict(snap,joinFlags=snap['joinFlags']|64,immutableHex=(oldbytes[:38]+newbytes+oldbytes[46:]).hex())
                assert r['after']==after
            seen[g]=after
            if g in active:seen[active[g]]=after
    assert pair_count==len(pair_by_line) and grid_count==len(p['gridTransactions'])
    # Complete census of suffix calls/recorded transactions; this does not
    # independently establish optimality or absence of an omitted legal pass.
    grid_calls=[c for c in p['completedCalls'] if c['kind']=='MoveQueue::extendLookahead(']
    assert [c['line'] for c in grid_calls]==list(order)
    n=0
    for c in grid_calls:
        tx=[r for r in p['gridTransactions'] if r['line']==c['line']]
        assert c['gridBefore']==n and c['gridCount']==len(tx)
        for r in tx:
            assert r['callStart']==c['start'] and c['start']<r['stores'][0]['cycle']<=r['stores'][-1]['cycle']<c['end']
        n+=len(tx)
    assert n==grid_count and seen=={g:s['latest'] for g,s in states.items()}
    assert p['foregroundStoreCounts']['repeat']==4*len(shared)
    assert p['foregroundStoreCounts'].get('grid',0)==sum(len(r['stores']) for r in p['gridTransactions'])
    profiles={};slots={};joins=[];grid_joins=[];reserves={};entry=0
    for i,g in enumerate(order):
        d=seen[g];nxt=order[i+1] if i+1<len(order) else None
        profile=dict(nominal[g],startRate=d['startRate'],endRate=d['endRate']);profiles[g]=dict(primarySteps=steps,profile=profile)
        ceiling=profile['maximumRate']**2
        grid=bool(d['joinFlags']&64);outer=raw_grid(d)[0] if grid else 0
        if g in first_to_second:
            assert (g,nxt) in shared and d['flags']==32
            reserve=min(ceiling,outer+2*profile['acceleration']*steps)
            joins.append((g,nxt));reserves[g]=reserve
        elif grid or d['endRate']:
            assert nxt is not None and seen[nxt]['startRate']>0
            assert states[nxt]['publicationCycle']<states[g]['activationCycle']
            reserve=outer if grid else d['endRate']**2
            joins.append((g,nxt))
            if grid:grid_joins.append((g,nxt));reserves[g]=reserve
        else:reserve=0
        slots[g]=(eight.slots(profile,entry,reserve) if multistep else (slot_energy(profile,entry,reserve),))
        w=slots[g][-1]
        if reserve:
            assert w['clock']['ticks']>0
            if g in reserves:entry=w['clock']['ticks']
            else:entry=(seen[nxt]['startRate']*min(w['clock']['peak'],d['endRate'])//d['endRate'])**2
        else:assert w['clock']['ticks']==0;entry=0
    assert entry==0
    return dict(case=case,generations=order,xGenerations=tuple(g for g in order if expected[g]['primaryAxis']==0),profiles=profiles,
                slots=slots,joins=tuple(joins),sharedSlotJoins=shared,shortGridJoins=tuple(grid_joins),shortExitReserves=reserves)


def verify(row, root, layout):
    from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits
    c=contract(row,root,layout)
    energy=_verify_slot_boundaries(row,c)
    timer=_verify_slot_timer_commits(row,c,layout)
    return dict(contract=c,energy=energy,timer=timer)


def negative_controls(row, root, layout, verified):
    """Reject isolated corruptions of the real finite report and restore it."""
    from copy import deepcopy
    from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits
    tests=[]
    c=verified['contract'];a,b=c['sharedSlotJoins'][0]
    def reject(name,action):
        try:action()
        except (AssertionError,ValueError,KeyError):tests.append(name)
        else:raise AssertionError(('accepted bad shared-slot observation',name))
    def changed(name,mutate,consumer):
        bad=deepcopy(row);mutate(bad);reject(name,lambda:consumer(bad))
    def repeat(r):return r['actualPlanner']['repeatTransactions'][0]
    def handoff(r):return one([e for e in r['newGenerationEnergyBoundaries']['records']
                              if e['before']['generation']==a and e['after']['generation']==b])
    def report(r):return contract(r,root,layout)
    def boundaries(r):return _verify_slot_boundaries(r,c)
    def timer(r):return _verify_slot_timer_commits(r,c,layout)
    changed('missing repeat byte',lambda r:repeat(r)['stores'].pop(),report)
    changed('repeat wrong old byte',lambda r:repeat(r)['stores'][0].__setitem__('old',repeat(r)['stores'][0]['old']^1),report)
    changed('repeat wrong gate',lambda r:repeat(r).__setitem__('guardPc',0),report)
    changed('repeat protected occupancy',lambda r:repeat(r).__setitem__('count',2),report)
    changed('repeat missing transaction',lambda r:r['actualPlanner']['repeatTransactions'].pop(),report)
    changed('wrong shared-slot retirement',lambda r:handoff(r)['retirements'][0].__setitem__('sharedSlotRetained',False),boundaries)
    changed('shared slot count changed',lambda r:handoff(r)['after'].__setitem__('count',handoff(r)['before']['count']-1),boundaries)
    changed('repeat-done flag missing',lambda r:handoff(r)['after']['profile'].__setitem__('flags',32),boundaries)
    changed('wrong second entry root',lambda r:handoff(r)['after'].__setitem__('queuedRate',0),boundaries)
    changed('wrong second exit reserve',lambda r:handoff(r)['after'].__setitem__('queuedExitEnergy',handoff(r)['after']['queuedExitEnergy']^1),boundaries)
    changed('wrong second energy',lambda r:handoff(r)['after']['clock'].__setitem__('ticks',handoff(r)['after']['clock']['ticks']^1),boundaries)
    changed('wrong second period',lambda r:handoff(r)['after'].__setitem__('stepIntervalTicks',handoff(r)['after']['stepIntervalTicks']+1),boundaries)
    changed('missing second period publication',lambda r:handoff(r)['timerCommit']['periodPublications'].clear(),timer)
    changed('period assigned to first half',lambda r:handoff(r)['timerCommit']['periodPublications'][0].__setitem__('generation',a),timer)
    # The high-rate repeat transfers an energy which is not an integer square.
    candidates=[(a,b) for a,b in c['sharedSlotJoins'] if c['slots'][a][0]['clock']['ticks']!=c['slots'][a][0]['clock']['peak']**2]
    assert candidates
    assert verify(row,root,layout)==verified
    return tests


def main():
    import argparse,json
    from pathlib import Path
    from g1_heterogeneous_scope import BOARDS, bind_declared_sources
    from g1_period_scope import load_timer_image, review_pacing_source, digest
    root=Path(__file__).resolve().parents[2]
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--reports',nargs=8,type=Path,required=True)
    ap.add_argument('--evidence',type=Path,required=True)
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();args.output.unlink(missing_ok=True)
    producers=('g1_stream_linked.py','g1_manifest.py','g1_queue_witness.py','grid_publication.py',
               'g1_helper_profile.py','g1_activity_witness.py','foreground_fixture.py','g1_energy_witness.py')
    source_hashes={name:digest(root/'tools/task0032'/name) for name in producers}
    source_review=review_pacing_source(root)
    results=[];seen=set();tested=set()
    for path in args.reports:
        d=json.loads(path.read_text());row=one(d['rows']);board,case=row['board'],row['case']
        assert (board,case) not in seen;seen.add((board,case));tested.add(d['testedMerge'])
        assert d['observerSourceSha256']==source_hashes and d['releaseProof'] is row['releaseProof'] is False
        image=load_timer_image(d,root,args.evidence,args.archive,grid=True,shared=True)
        staged=bind_declared_sources(root,args.archive,board,grid=True)
        verified=verify(row,root,image['layout'])
        negatives=negative_controls(row,root,image['layout'],verified) if board=='RF1000' else []
        c=verified['contract']
        retained=[(a,b,c['slots'][a][0]['clock']['ticks'],c['slots'][a][0]['clock']['peak']) for a,b in c['sharedSlotJoins']]
        results.append(dict(board=board,case=case,reportBytes=path.stat().st_size,reportSha256=digest(path),
                            image=image['binding'],staged=staged,verification=verified,negativeControls=negatives,
                            sharedTransfers=retained))
        print('Shared-slot energy verified',board,case,len(c['generations']),len(retained),len(negatives),flush=True)
    assert seen=={(board,case) for board in BOARDS for case in ('x-quarter-96','xe-quarter-96')} and len(tested)==1
    assert source_hashes=={name:digest(root/'tools/task0032'/name) for name in producers}
    args.output.write_text(json.dumps(dict(testedMerge=tested.pop(),archiveSha256=digest(args.archive),
        sourceReview=source_review,producerSourceSha256=source_hashes,consumerSha256=digest(__file__),results=results,
        scope='Complete finite one-step X/XE logical energy and raw timer ledger; admitted topology only; no long repeats, short humps, reduction, stop or general service proof',releaseProof=False),indent=2)+'\n')


if __name__=='__main__':
    main()
