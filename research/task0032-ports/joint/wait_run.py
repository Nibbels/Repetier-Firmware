"""X44 #2995, actual Z wait, timer distances and foreground shutdown."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import wait_counter, wait_cut, wait_deadline, wait_fault, wait_grant, wait_level
from joint import wait_mesh, wait_mesh_gate, wait_mesh_local, wait_prefix, wait_resume
from joint import wait_scope, wait_short, wait_stop, wait_terminal, wait_window, wait_wire
from joint import zqueue_check as queue

p = queue.run.p
require = queue.require
PARENT = queue.run.accept
PROBES = ('counter','cut','deadline','fault','grant','level','mesh','mesh_gate','mesh_local',
          'prefix','resume','run','scope','short','stop','terminal','window','wire')


def sources():
    names = ['wait_'+key for key in PROBES]
    names.extend(('booking','faults','grant_clock','heatwait_duty','heatwait_marker','later_again',
                  'timer','timer_warm','zpath_retry','zqueue_check'))
    files = [HERE/(n+'.py') for n in names]
    files.extend(HERE.parent/(n+'.py') for n in ('solo_tx_phase','solo_tx_slots','solo_tx_timer_compare',
                 'solo_tx_cmp_wait','solo_tx_dms_tail','solo_auto_uart','solo_auto_fault'))
    return {f.name:p.run.digest(f) for f in files}


def profiles(root):
    values = dict(mesh=wait_mesh.check(root),gate=wait_mesh_gate.check(root),
                  local=wait_mesh_local.check(root))
    require(all(v['conditional'] and v['releaseProof'] is False for v in values.values()),
            'Unexpected BedMesh scope')
    require(p.run.digest(root/'tools/task0032/avr_peripherals.py')==wait_counter.TIMER,
            'Different normal timer model')
    return values


def linked(root,archive):
    wait_level.zpath_retry.nominal(root)
    result = []
    def inspect(g,start,ins,irq,*_):
        args = g,start,ins,irq
        data = dict(fault=wait_fault.linked(*args),resume=wait_resume.linked(*args,archive),
                    level=wait_level.linked(*args,archive=archive),
                    prefix=wait_prefix.linked(*args,archive),
                    deadline=wait_deadline.linked(*args,archive=archive),grant=wait_grant.linked(*args),
                    stop=wait_stop.linked(*args,archive=archive),
                    terminal=wait_terminal.linked(*args,archive=archive))
        result.append(data)
    wait_deadline.solo_tx_phase.run(root,archive,follow=inspect)
    proof, = result
    assert proof['deadline']['withoutFallback']==618 and proof['fault']['maxReturn']==364
    return proof


def inputs(paths,jobs,refresh=False):
    _,parent,_ = queue.accept(*paths,jobs=jobs,refresh=refresh)
    path = paths[4]/(PARENT.RESULT+'.progress.json')
    require(path.stat().st_size<=1<<20,'Oversized progress report')
    return parent,PARENT.checked(path.read_bytes(),p.sources())


def broad(case,split,pairs):
    return dict(bounds=wait_fault.audit(case,split,pairs),
                residual=wait_window.residual(case,split),
                wire=wait_wire.audit(case),spacing=wait_wire.alternatives(case),
                cut=wait_cut.audit(case,split),stop=wait_stop.audit(case,split),
                terminal=wait_terminal.audit(case,split),fallback=wait_terminal.fallback(case))


def collect(data,progress,parent,grant,shorter):
    cases,split,_ = data
    tests = {str(m['model'][1]):broad(cases[tuple(m['model'])][0],split,
                                      m['regular']['timerBounds']['byPair'])
             for m in progress['models'] if m['model'][0]=='broad' and m['model'][2]==1}
    windows = wait_window.combine(progress,grant,{k:r['bounds'] for k,r in tests.items()},parent)
    scope = wait_scope.rows(data,progress,grant,shorter,windows)
    for row in windows:
        name,tx,_ = row['model']
        if name=='broad':
            trial = tests[str(tx)]
            pcs = {q for pc,q in row['remaining']}
            assert pcs==set(trial['wire'])==set(trial['residual']['byForeground'])
            assert trial['spacing']['one']['phases']==wait_window.COMMON
            assert trial['cut']['maxCLI']==trial['stop']['limits']['due']
            assert 'bedZeroValid' in trial['stop']['both']['due']
            assert set(map(hex,wait_stop.STOPS))|{hex(wait_cut.IN)}<pcs
            trial['afterStopAndIN'] = sorted(pcs-set(map(hex,wait_stop.STOPS))-{hex(wait_cut.IN)})
            assert trial['afterStopAndIN']==['0x1168a','0x27812']
        print('WAIT_MODEL',row['model'],row['prior'],row['waitingAndFaultBounds'])
    return dict(models=windows,scope=scope,broad=tests,grants=grant,short=shorter,
                clocks=wait_counter.analyze(progress),warm=wait_level.curves(progress))


def compute(*paths,jobs=4,refresh=False):
    require(__debug__ and 1<=jobs<=12,'Use active assertions and 1 to 12 workers')
    scripts = sources()
    parent,progress = inputs(paths,jobs,refresh)
    data,_ = p.resume.prepare(*paths,jobs=jobs)
    root,archive = paths[0],paths[2]
    tasks = dict(linked=(linked,root,archive),short=(wait_short.rows,data,progress),
                 grant=(wait_grant.rows,data,progress),states=(wait_counter.clocks,root),
                 cut=(wait_cut.check,archive,root),profile=(profiles,root))
    if jobs==1:
        checks = {k:fn(*args) for k,(fn,*args) in tasks.items()}
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks))) as pool:
            futures = {k:pool.submit(fn,*args) for k,(fn,*args) in tasks.items()}
            checks = {k:v.result() for k,v in futures.items()}
    assert checks['states']==4194304 and checks['cut']['loss']==wait_cut.LOSS
    report = collect(data,progress,parent,checks.pop('grant'),checks.pop('short'))
    window = wait_window.prefix(checks['linked']['prefix'])
    require((parent,progress)==inputs(paths,jobs) and scripts==sources(),'Changed wait inputs')
    record = dict(conditional=True,firstGapOnly=True,independentChecks=True,releaseProof=False,
                  runHistory=False,physicalAcceptance=False,scripts=scripts,parent=queue.RESULT,
                  progress=PARENT.RESULT,pulse=wait_window.pulse(),prefix=window,**checks,**report)
    raw = p.cache.encode(record)+b'\n'
    print('WAIT_RX',sha256(raw).hexdigest(),'releaseProof=False')
    return raw


if __name__=='__main__':
    p.e.main(compute)
