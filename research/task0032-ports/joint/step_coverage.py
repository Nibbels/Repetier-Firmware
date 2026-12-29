"""X44 #2995, intersect first-offer STEP and THIRD bounds with all prior pairs."""
from concurrent.futures import ProcessPoolExecutor
from functools import reduce
from hashlib import sha256
from operator import or_
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import (step_accept, step_capacity_plain, step_capacity_clip, step_peers, step_prior_top,
                   step_terminal, step_third, step_third_z,
                   step_third_clock as clock, step_third_wire as wire)

r = step_accept.run
p,g,w = r.p,r.ready_grid,r.step_wire
NAMES = ('step_accept','step_capacity_plain','step_coverage','step_peers','step_terminal',
         'step_third','step_third_clock','step_third_wire','step_capacity_clip',
         'step_prior_top','step_third_z')
OTHER = ('solo_adc_idle','solo_adc_queue','solo_tx_strain_retry','solo_tx_strain_revoke')
SITES = {(g.s.THIRD,q) for q in step_third.SITES}|{(g.s.STEP,q) for q in step_peers.PEERS}|{r.KEY}


def sources():
    paths = [HERE/(n+'.py') for n in NAMES]+[HERE.parent/(n+'.py') for n in OTHER]
    return {path.name:p.run.digest(path) for path in paths}


def union(masks):
    return reduce(or_,masks,0)


def totals(pairs):
    """Count each pair once, each pair/phase once and each phase once."""
    assert all(0<=mask and not mask & ~g.COMMON for mask in pairs.values())
    return [sum(bool(x) for x in pairs.values()),sum(x.bit_count() for x in pairs.values()),
            union(pairs.values()).bit_count()]


def simultaneously(tx,rx,age,peer,records):
    """Use bitwise union across E directions, retaining the relative TOV3 shift."""
    due = r.step_capacity.bounds()['zero'][2]
    prices = []
    for old,row in zip(due,records,strict=True):
        assert row['old']==old
        mask = 0
        maximum = 0
        for phase in range(64):
            shift = 1+g.s.A if peer else 0
            fg = w.grant.cap(tx,old,(phase-shift)%64)
            d = (step_peers.deadline(tx,old,fg) if peer else w.check_orders(tx,fg,old))[0]
            current = w.histories(rx,age,d)&w.grant.residue_mask(phase)
            if current:
                maximum = max(maximum,d)
                assert not current&mask
                mask |= current
        assert row['open']==mask.bit_count() and row['extra']==maximum
        prices.append(mask)
    return union(prices)


def projection(previous,tx,rx,age,heater,peers,third):
    """No earlier A in the current Timer1. Refuse missing evidence for any PC."""
    assert set(previous)==SITES and len(previous)==21
    assert (rx,age) in w.AGES and tx==heater['tx']==peers['tx']
    assert heater['noSimultaneousRetry']==peers['noSimultaneousRetry']==0
    assert set(peers['peers'])==set(map(hex,step_peers.PEERS))
    assert {q for q,values in peers['peers'].items() if values[-1]}=={'0xe436'}
    assert set(third['sites'])==set(map(hex,step_third.SITES))
    assert set(third['bounds'])==set(map(hex,wire.ALL))
    assert third['aFlag']==list(clock.at_step(tx))
    before = {k:union(v.values())&g.possible(k[0],age) for k,v in previous.items()}
    selections = [third['aFlag'][1]+1]
    active = {}
    capacity = {}
    for key,mask in sorted(before.items()):
        pc,q = key
        if pc==g.s.STEP:
            if q in (step_peers.PRE,r.KEY[1]):
                peer = q==step_peers.PRE
                source = peers if peer else heater
                check, = (row for row in source['conditions'] if (row['rx'],row['age'])==(rx,age))
                selections.extend(k['requireSelection'] for k in check['due'])
                active[key] = mask & simultaneously(tx,rx,age,peer,check['due'])
            continue
        assert pc==g.s.THIRD
        if q not in wire.ALL:
            continue
        possible = mask & ~g.s.phase.visible(2,third['earliestB']-1)
        if q==wire.DMS:
            assert set(third['bounds'][hex(q)]['branches'])<=set(('zero','marked'))
            active[key] = possible
        else:
            assert q in clock.SITES
            active[key] = capacity[key] = possible & clock.histories(rx,age)
    def with_age(top):
        return {key:v & clock.unresolved(rx,age,top=top,z_age=0) for key,v in capacity.items()}
    assert totals(before)[:2]==([16,120128] if age==1206 else [20,139247] if tx==84 else [19,139135])
    assert max(selections)==tx+956
    assert totals(active)[0]==6 and totals(capacity)[0]==3
    assert not any(with_age(930).values())
    assert all(not bits&~before[k] for k,bits in active.items())
    details = [[*map(hex,k),mask.bit_count(),active.get(k,0).bit_count(),
                capacity.get(k,0).bit_count()] for k,mask in sorted(before.items())]
    return dict(rx=rx,age=age,before=totals(before),open=totals(active),withCapacity=totals(capacity),
                withAgeAndCapacity={str(t):totals(with_age(t)) for t in (313,930)},
                pairs=details,withCapacitySelection=selections[0],selection=max(selections),
                thirdByte=max(x['thirdByte'] for x in third['bounds'].values()),
                withCapacityByte=max(x['zOnly'] or 0 for x in third['bounds'].values()))


def qualify(args):
    record,split,caps,model,prior = args
    name,tx,first = record[0][:3]
    assert (name,first)==('recent',1) and tx in (74,84)
    assert model['model']==prior['model']==[name,tx,first]
    proof = p.pwmprice.Proof(p.zmove_select.Proof(caps))
    plain = p.pwmprice.Proof(p.pwmprice.timer.Proof(caps))
    result = dict(model=model['model'])
    for case,label in zip(record,p.e.pending.LABELS,strict=True):
        assert case[:3]==(name,tx,first) and not model[label]['firstReady']['withA']
        assert prior[label]['atIN']['open']==0
        previous = g.requirements(case,split,caps,model[label])
        peers = step_peers.qualify(proof,case,split)
        third = wire.qualify(plain,case,split)
        rows = [projection(previous,tx,*a,prior[label]['wire'],peers,third) for a in w.AGES]
        result[label] = dict(peers=peers,third=third,ages=rows)
    return result


def clocks(root,archive):
    results = []
    def inspect(graph,start,ins,irq,*_):
        params = graph,start,ins,irq,archive
        row = dict(terminal=step_terminal.linked(*params),peers=step_peers.linked(*params),
                   third=step_third.linked(*params),clock=clock.linked(ins,irq,archive),
                   plain=step_capacity_plain.linked(*params),clip=step_capacity_clip.linked(*params),
                   top=step_prior_top.linked(*params),z=step_third_z.linked(*params))
        results.append(row)
    r.step_clock.prior.solo_tx_phase.run(root,archive,follow=inspect)
    row, = results
    saved = sys.path[:]
    try:
        sys.path.insert(0,str(r.support(root)))
        row['plain']['profiles'] = step_capacity_plain.profiles()
        r.support(root)
    finally:
        sys.path[:] = saved
    return row


def validate(row):
    assert row['z']==step_third_z.bounds() and tuple(clock.SITES)==step_third_z.SITES
    assert row['z']['ageWithA']==-127 and row['z']['withA']==639
    assert 313<=row['top']['active']==798<930<=row['top']['top']==932
    assert row['top']['advance']==963
    assert row['clip']['bounds']['XYZ']==[[3,811800,11],[6,8388608,12]]
    assert row['terminal']['terminalWrites']==[1,2]
    assert set(row['terminal']['predecessors'])=={hex(q) for _,q in SITES}
    assert row['peers']==dict(pwmSpan=3575,clock=1491,afterA=945,early=169,
                              comparison=[866,856],releaseProof=False)
    assert row['third']==dict(**step_third.limits(),sites=list(map(hex,step_third.SITES)),
                              dms=[219,233],releaseProof=False)
    assert row['foreground']==dict(pcs=2084,indirect=96,dms=3277)
    assert all(row['clock'][k]==v for k,v in clock.limits().items())
    assert row['plain']['profiles']==dict(mixed=dict(bases=734,ends=240,margin=dict(next=425,end=547)),
                                          short=dict(bases=896,ends=256,margin=dict(next=952,end=1504)))


def compute(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    scripts = sources()
    raw = step_accept.accept(*paths,jobs=jobs,refresh=refresh)
    heater = step_accept.checked(raw,r.sources())
    data = r.accept.checked(r.accept.accept(*paths,jobs=jobs),p.sources())
    g.setup(data)
    (cases,split,caps),prior = p.resume.prepare(*paths,jobs=jobs)
    assert prior['checkpoint']==p.e.pending.DIGEST
    models = {tuple(m['model']):m for m in data['models']}
    selected = {tuple(m['model']):m for m in heater['models'] if m['model'][0]=='recent'}
    assert sorted(selected)==[('recent',74,1),('recent',84,1)]
    tasks = [(cases[k],split,caps,models[k],selected[k]) for k in sorted(selected)]
    source,archive = paths[0],paths[2]
    if jobs==1:
        row = clocks(source,archive)
        row['foreground'] = step_third.crosscheck(source,archive)
        rows = list(map(qualify,tasks))
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks)+2)) as pool:
            graph = pool.submit(clocks,source,archive)
            foreground = pool.submit(step_third.crosscheck,source,archive)
            rows = list(pool.map(qualify,tasks))
            row = graph.result()
            row['foreground'] = foreground.result()
    validate(row)
    if scripts!=sources() or raw!=step_accept.accept(*paths,jobs=jobs):
        raise ValueError('Different inputs or checks after run')
    data = dict(scripts=scripts,linked=row,models=rows,parent=step_accept.RESULT,
                conditional=True,firstGapOnly=True,firstReady=True,independentChecks=True,
                physicalAcceptance=False,runHistory=False,releaseProof=False)
    encoded = p.cache.encode(data)+b'\n'
    print('STEP_COVERAGE',sha256(encoded).hexdigest(),'releaseProof=False')
    return encoded


if __name__=='__main__':
    p.e.main(compute)
