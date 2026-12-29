"""Combine the X44 RX order checks without changing the prior transfer model."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import solo_auto_run as base
from joint import booking, carry, faultflags, faults, late, plane, timer, timer_phase, txready, txring

from joint import heatwait, late_clock, timer_warm

front, cache = base.frontier, base.cache


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    names = ('run','booking','timer','timer_wait','txready','txring','faults','faultflags','plane','carry','late','timer_phase',
             'heatwait','late_clock','timer_warm')
    return {name+'.py':digest(HERE/(name+'.py')) for name in names}


def before(path,binding):
    data = json.loads(path.read_bytes())
    assert data['schema']==3 and data['independentChecks'] is True
    assert data['runHistory'] is data['releaseProof'] is False
    assert data['base']==binding and data['linked']==base.audit.key(binding)
    assert data['scripts']==base.fingerprints()
    index = txready.models(path)
    assert set(index)==cache.CASES
    return {tuple(row['model']):row for row in data['models']},index


def fewer(left,right):
    assert all(bits and not bits & ~right[key] for key,bits in left.items())


def qualify(args):
    record,split,prior,clock,fp,booking_limits,tails = args
    identity = list(record[0][:3])
    name,tx,first = identity
    assert identity==prior['model']
    output = dict(model=identity)
    results = []
    for label,case in (('regular',record[0]),('conditionalZ15',base.z_clocks(record[1]))):
        masks,report = front.summarize(case,split,evaluate=base.heat.rectangles)
        assert cache.encode(report)==cache.encode(prior[label]['timerBounds'])
        fewer(masks,case[3])
        # Each step owns its original credit. Never subtract the same
        # joint saving twice, or reopen a bit settled at an earlier pass.
        reduced = fp.restrict(base.audit.replace(case,masks))
        new,bounds = front.summarize(reduced,split,verify=True,evaluate=clock.rectangles)
        fewer(new,masks)
        results.append(new)
        groups = base.dominance.summarize(bounds,first)
        settled = [[hex(pc),hex(p)] for pc,p in sorted(masks.keys()-new.keys())]
        out = dict(open=base.uart.counts(new),closed=settled,timerBounds=bounds,
                   timingGroups=groups,priorOpen=prior[label]['open'])
        if first==1:
            if name=='broad':
                out['faults'] = fp.check(reduced,split,clock.rectangles)
            residual = txready.residual(bounds['byPair'])
            assert all(int(r[0],16)==booking.STEP and int(r[1],16) in
                       (booking.GRANT,booking.STOP) for r in residual)
            ready = booking.check(reduced,split,booking_limits)
            ready['beforeBooking'] = [row[:2] for row in residual]
            assert all(pair in ready['beforeBooking'] for pair in ready['withoutAgeBound'])
            out['conditionalReadyTX'] = ready
            if label=='regular':
                out['conditionalBusyUDR'] = late.check(base.audit.replace(reduced,new),split)
                out['conditionalPlanar'] = plane.qualify(reduced,split,tails,clock)
        output[label] = out
    fewer(results[1],results[0])
    return output


def linked_costs(root,archive):
    with ZipFile(archive) as z:
        flash = z.read(late_clock.raw.BOARD+'/build/Repetier.ino.elf')[148:247464]
    service = late_clock.interrupts(flash)
    limits = []
    def linked(g,start,ins,irq,*args):
        txring.marker.verify(ins,irq['target'])
        audit = timer_phase.Audit(archive)
        slots = plane.slots.bounds(g,start,ins,irq)
        audit.graph(g,start,ins,irq,slots)
        timer_phase.uart.wait.bounds(g,start,ins,irq,slots,archive,observe=audit)
        assert audit.ready
        timer_warm.linked(g,start,ins,irq,*args)
        late_clock.history(g,start,ins,irq,service)
        late.prefix(g,start,ins,irq,*args)
        limits.append((booking.prepare(g,start,ins,irq,*args),plane.prepare(g,start,ins,irq)))
    txready.phase.run(root,archive,follow=linked)
    result, = limits
    return result


def read_cases(root,observer,archive,native,directory,binding,rows):
    txring.check(archive,native,rows)
    cases,split,bound,_ = cache.prepare(root,observer,archive,directory)
    assert binding==bound
    records,_ = base.audit.prepare(cases,binding,root,archive,directory)
    params = (base.pause.prepare(archive),base.wait.prepare(root,archive),
              base.drain.prepare(archive,root),base.reset.prepare(archive),
              base.joint.prepare(root,archive),base.ret.prepare(archive),
              base.guard.prepare(archive,root),base.entry.prepare(archive,root))
    records = {k:base.next_cases(v,*params,False) for k,v in records.items()}
    fp = faults.prepare(archive,root)
    clock = timer.prepare(archive,root,observer)
    return records,split,timer_warm.Proof(clock.caps),fp


def run(root,observer,archive,native,directory,reference,jobs=4):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = [archive,native,reference]
    hashes,scripts = list(map(digest,inputs)),sources()
    assert tuple(hashes[:2])==txring.inv.DURABLE
    binding = cache.inputs(root,observer,archive)
    prior,rows = before(reference,binding)
    if jobs==1:
        flags = faultflags.check(archive)
        queued = heatwait.check(archive,root)
        booking_limits,tails = linked_costs(root,archive)
        records,split,clock,fp = read_cases(root,observer,archive,native,directory,binding,rows)
    else:
        with ProcessPoolExecutor(min(jobs,4)) as pool:
            slot = pool.submit(faultflags.check,archive)
            heat = pool.submit(heatwait.check,archive,root)
            prices = pool.submit(linked_costs,root,archive)
            state = pool.submit(read_cases,root,observer,archive,native,directory,binding,rows)
            records,split,clock,fp = state.result()
            booking_limits,tails = prices.result()
            flags = slot.result()
            queued = heat.result()
    assert flags['blocked'] is False and flags['slots']==40
    assert queued["queuedHeatWait"]==["M116"] and queued["releaseProof"] is False
    tasks = [(records[k],split,prior[k],clock,fp,booking_limits,tails)
             for k in sorted(records,key=lambda k:(k[2],k))]
    if jobs==1:
        result = list(map(qualify,tasks))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            result = list(pool.map(qualify,tasks))
    result.sort(key=lambda r:r['model'])
    assert len(result)==len(cache.CASES)
    for row in result:
        print('JOINT_RX',*row['model'],row['regular']['open'],row['conditionalZ15']['open'])
    assert hashes==list(map(digest,inputs)) and scripts==sources()
    assert binding==cache.inputs(root,observer,archive)
    assert before(reference,binding)[0]==prior
    return dict(schema=2,heatWait=queued,models=result,scripts=scripts,inputs=hashes,referenceBuild=cache.SOURCE,
                entry=carry.check(),slots=flags,jointOrderChecks=True,physicalAcceptance=False,runHistory=False,releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root','observer','arduino','native','cache','reference'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    paths = [getattr(args,n).resolve() for n in ('root','observer','arduino','native','cache','reference')]
    dest = args.report.resolve()
    if dest in paths or dest.suffix!='.json':
        parser.error('Choose a separate .json output')
    data = run(*paths,args.jobs)
    cache.atomic(dest,cache.encode(data)+b'\n')
    print('JOINT_REPORT',digest(dest),'releaseProof=False')


if __name__=='__main__':
    main()
