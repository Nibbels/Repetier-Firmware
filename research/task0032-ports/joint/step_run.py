"""Reproduce the X44 #2995 STEP / positive heater grant on checked inputs."""
from concurrent.futures import ProcessPoolExecutor
from functools import reduce
from hashlib import sha256
from operator import or_
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import (accept, ready_grid, step_capacity, step_capacity_flow,
                   step_clock, step_gate, step_grant, step_grant_entry, step_retry, step_wire)

p,f = accept.p,ready_grid.f
KEY = step_retry.KEY
NAMES = ('ready_grid','step_capacity','step_capacity_flow','step_clock','step_gate',
         'step_grant','step_grant_entry','step_retry','step_run','step_wire')
GEOMETRY = ('solo_endpoint_binary','solo_block_edges','solo_block_geometry','solo_block_serial','solo_booking','solo_e_density',
            'solo_e_reserve')


FIXTURES = dict(mixed_refill='dde64416e708cb94249f047a10eefb0d0473f53ff30d0c565cbd2666ee3c28b9',
                trace_replay='1b3c8a7d6eed138bb91038b3d7bef55946cb473547c7f74b5264a4e1dd0255b0',
                trace_profile='2c43a98c44720fdff3ecdf2d58e96e25eaa954ae8ebd3d8e8648519b03a0c4ae')


def support(root):
    folder = root/'research/task0044-lookahead'
    for name,digest in FIXTURES.items():
        path = folder/(name+'.py')
        if p.run.digest(path)!=digest or (name in sys.modules and
                Path(sys.modules[name].__file__).resolve()!=path.resolve()):
            raise ValueError('Different profile input or module')
    return folder


def sources():
    paths = [HERE/(name+'.py') for name in NAMES]
    paths.extend(HERE.parent/(name+'.py') for name in GEOMETRY)
    return {path.name:p.run.digest(path) for path in paths}


def clocks(root,archive):
    step_clock.prior.nominal(root)
    results = []
    def inspect(g,start,ins,irq,*_):
        params = g,start,ins,irq,archive
        row = dict(clock=step_clock.linked(*params),entry=step_grant_entry.linked(*params),
                   retry=step_retry.linked(*params),grant=step_grant.linked(ins,irq),
                   capacity=step_capacity.linked(*params),flow=step_capacity_flow.linked(*params))
        results.append(row)
    step_clock.prior.solo_tx_phase.run(root,archive,follow=inspect)
    row, = results
    row['shared'] = p.grant_sensor.shared(root)
    prior = sys.path[:]
    try:
        sys.path.insert(0,str(support(root)))
        row['flow']['profiles'] = step_capacity_flow.profiles()
        support(root)
    finally:
        sys.path[:] = prior
    validate(row)
    return row


def validate(row):
    assert row['shared']==1024
    assert row['entry']==dict(first=196,clear=170,terminal=0)
    assert row['clock']==step_clock.limits()
    assert max(row['clock']['clock'].values())==step_retry.CLOCK==1612
    assert row['entry']['first']<=row['clock']['entry']
    assert row['retry']==dict(entry=[172,198,169,170,167],age=212,flag=209,capacity=[271,285],
                              markedCapacity=255,top=778,general=20134,releaseProof=False)
    assert row['grant']==dict(first=[153,165],suffix=[357,351],latched=109,secondBy=14)
    assert row['capacity']==dict(**step_capacity.bounds(),comparison=[670,649],releaseProof=False)
    flow = row['flow']
    assert flow['pulse']==208 and flow['work']==6458
    assert [r['upper'] for r in flow['limits']]==[5,5,6,5]
    assert flow['profiles']==dict(mixed=[[6,0],[7,0]],short=[[6,0],[6,0]],alternating=[6,16])
    # q and -q-L are bounded by 16 even in the alternating control.
    assert 16<=16384-2 and -16383-16>=-32767+2


def curve(row):
    return [list(point) for point in f.sufficient(f.corners(row))]


def qualify(args):
    record,split,caps,model = args
    name,tx,first = record[0][:3]
    assert first==1 and model['model']==[name,tx,first]
    proof = p.pwmprice.Proof(p.zmove_select.Proof(caps))
    result = dict(model=model['model'])
    for label,case in zip(p.e.pending.LABELS,record,strict=True):
        assert case[:3]==(name,tx,first)
        data = model[label]
        pairs = ready_grid.requirements(case,split,caps,data)
        original = pairs[KEY]
        assert reduce(or_,original.values(),0)==ready_grid.COMMON==case[3][KEY]
        case = p.grant_clock.restrict(case)
        bad = step_retry.general(proof,case,split)
        assert f.dominates(original,bad)
        output = dict(previous=curve(original),general=curve(bad),
                      generalOpen=reduce(or_,bad.values(),0).bit_count())
        if name=='recent':
            assert not data['firstReady']['withA']
            output['atIN'] = step_grant.qualify(proof,case,split)
            output['wire'] = step_wire.qualify(proof,case,split)
            rows = []
            for rx,age in step_wire.AGES:
                active = {pc:ready_grid.possible(pc,age) for pc in ready_grid.SITES}
                other = {k:v for k,v in pairs.items() if k!=KEY}
                rest = ready_grid.partition(other,active)
                masks = [reduce(or_,v.values(),0)&active[k[0]] for k,v in other.items()]
                counts = [sum(bool(x) for x in masks),sum(x.bit_count() for x in masks)]
                current = next(r for r in data['firstReady']['anyOrder'] if r[0]==age)
                assert counts[0]+1<=current[-2] and all(x is not None for x,n in rest)
                rows.append(dict(rx=rx,age=age,others=counts,otherSelections=rest))
            output['withoutSimultaneousRetry'] = rows
        result[label] = output
    return result


def compute(*paths,jobs=4,refresh=False):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    support(paths[0])
    scripts = sources()
    raw = accept.accept(*paths,jobs=jobs,refresh=refresh)
    report = accept.checked(raw,p.sources())
    ready_grid.setup(report)
    work = [m for m in report['models'] if m['model'][2]==1]
    assert len(work)==4
    data,prior = p.resume.prepare(*paths,jobs=jobs)
    assert prior['checkpoint']==p.e.pending.DIGEST
    cases,split,caps = data
    tasks = [(cases[tuple(m['model'])],split,caps,m) for m in work]
    if jobs==1:
        linked = clocks(paths[0],paths[2])
        rows = list(map(qualify,tasks))
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks)+1)) as pool:
            graph = pool.submit(clocks,paths[0],paths[2])
            rows = list(pool.map(qualify,tasks))
            linked = graph.result()
    validate(linked)
    support(paths[0])
    if scripts!=sources() or raw!=accept.accept(*paths,jobs=jobs):
        raise ValueError('Inputs changed during verification')
    output = dict(scripts=scripts,progress=accept.RESULT,projection=p.resume.DIGEST,
                  pair=list(map(hex,KEY)),models=rows,linked=linked,conditional=True,
                  firstGapOnly=True,independentChecks=True,physicalAcceptance=False,
                  runHistory=False,releaseProof=False)
    raw = p.cache.encode(output)+b'\n'
    print('STEP_RUN',sha256(raw).hexdigest(),'releaseProof=False')
    return raw


if __name__=='__main__':
    p.e.main(compute)
