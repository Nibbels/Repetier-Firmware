"""Reconcile each hardware-style X44 simulation and the original linked timing inventory."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch

from solo_cruise_inventory import Local,BOARD
from solo_dispatch_run import IMAGES,ORIGIN,group
import solo_due_check as prior
from solo_due_inventory import timer0
from solo_due_floor import retained_cost
from solo_due_check import trace,controls,endpoint,checks

SITES={
    'branch':(0x17150,0x14454),
    'branchdue':(0x17150,0x14454),
    'directcheck':(0x2f26c,0x2c570),
}
RECORDS={
    'branch':'5930e2a0b7d8cf53dc5b19bc834c79a4d1aef9573e00dc9c2ed16ef082a5c2bc',
    'directcheck':'b8c68cde9f610d0bbe3db106f2821457c23cf8c6968c70c2687373c25d9ebee9',
    'branchdue':'e107baaed472d7d8bba246bea5276bf99bd568128d5aa266af7797f561817c77',
}


def inventory(checkout,folder,name):
    tools=checkout/'tools'
    for tool,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/tool).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    z=Local(folder)
    _,size,digest=IMAGES[name]
    assert sha256(z.read(BOARD+'/build/Repetier.ino.elf')[148:148+size]).hexdigest()==digest
    try:
        regular=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        assert ORIGIN[name]=='ahead' and 'queuedOnRamp=false' in str(error),error
        print(name,'regular inventory rejected',str(error)[:250],flush=True)
    else:
        t=regular[17]
        assert name=='branchdue' and t['states']==38304
        assert t['conditionalOwnCpuBudget']['closedConditionalGraph']
        assert t['conditionalOwnCpuBudget']['pathBudget']['closedConditionalPaths']
        print(name,'regular conditional inventory passed',t['states'],flush=True)

    step,scan=(0xcd30,0xd436) if name=='directcheck' else (0x24e2c,0x25532)
    asm=(folder/BOARD/'disassembly.txt').read_text()
    for pc,ins in [(step,r'14 9a\s+sbi\s+0x02, 4'),(scan-4,r'82 ff\s+sbrs\s+r24, 2'),
                   (scan,r'df b6\s+in\s+r13, 0x3f')]:
        assert re.search(rf'^\s*{pc:x}:\s+{ins}\b',asm,re.M)
    timer0(irq,z,name,step,scan)


def baseline(objdump,name,folder,records,candidate):
    parent=ORIGIN[name]
    with patch.dict(checks.EXTRA,prior.IMAGES),patch.dict(checks.SITES,prior.SITES),patch.dict(checks.RECORDS,prior.RECORDS):
        checks.sites(objdump,folder,parent)
        checks.bind(parent,[records])
    changes={'HAL.cpp'}
    if name=='directcheck':
        changes.add('PrintJob.h')
    def sources(root):
        return {p.name:sha256(p.read_bytes()).digest() for p in (root/'source/Repetier').iterdir() if p.is_file()}
    source=sources(folder)
    changed=sources(candidate)
    assert source.keys()==changed.keys()
    assert {k for k in source if source[k]!=changed[k]}==changes
    d=checks.read(records)
    result=checks.long_route(d)
    result.update(checks.intervals(d,result))
    return result


def check(objdump,folder,name,records,booking,base_folder,base_records):
    old=baseline(objdump,name,base_folder,base_records,folder)
    with patch.dict(checks.EXTRA,IMAGES),patch.dict(checks.SITES,SITES),patch.dict(checks.RECORDS,RECORDS):
        linked=checks.sites(objdump,folder,name)
        checks.bind(name,[records])
    board=folder/BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    for case in ('dry','wet','split'):
        d=checks.read(records,'ramp' if case=='wet' else case)
        assert 'tie' not in d and 'failed' not in d
        print('RAMP',json.dumps(checks.audit(d,case,1)),flush=True)
    d=checks.read(records)
    if name=='branch':
        from solo_dispatch_tie import Branch
        tied=d['tie']
        assert tied['at']==Branch.at_clock and tied['at']<tied['change']<tied['clear']<tied['next']
        assert tied['histories']==[[dict(bit=2,firstPending=tied['at'],cycle=t,reason='W1C')]
                                   for t in (tied['at'],tied['clear'])]
        print('CONVERGED',json.dumps(tied),flush=True)
    else:
        assert 'tie' not in d
    report=checks.long_route(d)
    assert report['group']==1 and report['minStep']>=1072
    report.update(checks.intervals(d,report))
    core=report['core']
    assert core['calls']==10191 and core['own']==report['entry']+report['tail']
    assert core['time']==core['own']+core['free']+sum(core['services'].values())
    assert report['ledger']==[-2,2,21,896,906]
    report['outsidePercent']=round(100*core['free']/core['time'],3)
    print('LONG',json.dumps(report),flush=True)
    print('FLOOR',json.dumps(retained_cost(d,report)),flush=True)
    prior_core=old['core']
    assert old['ledger']==report['ledger']
    delta={k:core[k]-prior_core[k] for k in ('own','free','time','speed')}
    delta['speed']=round(delta['speed'],3)
    for k in ('entry','tail'):
        delta[k]=report[k]-old[k]
    assert delta['entry']+delta['tail']==delta['own']
    print('DELTA',ORIGIN[name],name,json.dumps(delta),flush=True)
    ref=checks.read(records,'feed')
    for ms in (0,275):
        d=checks.read(records,'pause275') if ms else ref
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        summary=checks.inspect(d,ms,ref,**linked)
        print('FEED',json.dumps(summary),flush=True)
        print('RATE',json.dumps(checks.test(d,summary)),flush=True)
        result=trace(d,d['eLog'],pc,timing)
        result['controls']=controls(d,d['eLog'],pc,timing)
        print('E',json.dumps(result),flush=True)
        window=checks.scan(d)
        checks.dense(d,window)
        print('WINDOW',json.dumps(window),flush=True)


if __name__=='__main__':
    inv=len(sys.argv)==4 and sys.argv[1]=='--inventory'
    if not __debug__ or (not inv and len(sys.argv)!=7):
        raise SystemExit('Supply OBJDUMP build-dir completed-routes booking.json baseline-build baseline-routes or --inventory checkout build-dir')
    first,folder,*extra=(Path(x).resolve() for x in sys.argv[2 if inv else 1:])
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    assert name in IMAGES
    (inventory if inv else check)(first,folder,name,*extra)
    print(name,'releaseProof=False')
