"""Check an independently built idle-service candidate on the #2929 workloads.
Use archive digest and merge pinned in the workflow. Preserve the reference
tests unchanged. ADC replacement counts, tie cases and Z pulse times can
change with phase, so report those observations for the comparison.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
from hashlib import sha256
import json
import subprocess
import sys
import joint_windows as win
from tracking_2929 import measure
from ack_cost_2929 import cost
from verify_active_load import keys, common
from late_2929 import probe

ROOT=Path(__file__).parent


def execute(archive,evidence,b,case):
    driver=('active_load' if case in ('pair','partial-up') else
            'wire_2929' if case=='wire' else
            'fade_2929' if case.startswith('fade') else 'slope_load')
    dest=Path(b+'.'+case+'.json')
    subprocess.run([sys.executable,'-B',ROOT/(driver+'.py'),evidence,archive,b,case,dest],check=True)
    rows=json.loads(dest.read_bytes())
    assert rows
    return rows


def motion(row,case):
    out=common(row)
    n=64 if case.endswith('64') else 32
    p,e,s,host=(row[k] for k in ('actualPlanner','extrusion','slope','hostCredit'))
    assert len(host['acknowledgements'])==len(row['actualCommands']['executions'])==len(p['publications'])==n
    assert host['peakReservedBytes']<=127 and out['rx']==18*n
    assert out['grants']==(7 if n==64 else 5)
    assert p['signedNominalXYZ']==[688,0,0]
    assert all(r['count']>0 for r in p['countEvents'][:-1]) and p['countEvents'][-1]['count']==0
    assert e['nominalSteps']==112 and e['finalLead']==e['finalPending']==0
    assert any(v['kind']=='lead' for v in e['publications'])
    assert sum(v['delta'] for v in e['publications'] if v['kind']=='lead')==0
    assert s['initialTarget']==173
    assert p['signedPhysicalXYZ']==[688,0,sum(x['sign'] for x in s['pulses'])]
    assert s['finalTarget']==(173 if case.startswith('flat') else 164 if case.startswith('fade') else 168)
    heat=row['actualPeripherals']['actualPoweredLease']['actualOutputEdges'][0]['cycle']
    overlap=sum(max(heat,e['pulses'][0]['cycle'])<z['rise']<min(e['pulses'][-1]['cycle'],
                host['commands'][-1]['lastFrameComplete']) for z in s['pulses'])
    if case.startswith('slope'):
        assert [x['sign'] for x in s['pulses']]==[-1]*9+[1]*4
        if n==64:
            assert overlap>0 and p['coverage']['sawWrap']
    if case.startswith('flat'):
        assert not s['pulses']
    out.update(measure(row))
    out.update(extra=s.get('extra',0),reverse=sum(x['sign']<0 for x in e['pulses']),overlap=overlap,
               net=e['signedPhysicalSteps'],ack=round(row['actualCreditPacedBytesPerSecondThroughLastAck'],2),
               idleChecks=row['idleChecks'],zPulses=len(s['pulses']))
    if case.startswith('fade'):
        print('COST',row['board'],case,json.dumps(cost(row),sort_keys=True),flush=True)
    return out


def series(archive,evidence,b,group):
    cases=win.CASES if group=='regular' else ['fade','fade64']
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups=dict(zip(cases,pool.map(lambda c:execute(archive,evidence,b,c),cases)))
    checked=[]
    for case,rows in groups.items():
        for row in rows:
            info=win.analyze(row,b,case)
            checked.append(info)
            if case in ('pair','partial-up'):
                stats=keys(row,case)
            elif case!='wire':
                stats=motion(row,case)
            else:
                stats={}
            print('PASS',b,case,json.dumps(stats,sort_keys=True),flush=True)
    win.summary(b,checked)
    if group=='regular':
        for suffix in ('','64'):
            for ref in groups['flat'+suffix]:
                for actual in groups['slope'+suffix]:
                    assert actual['inputFrameSha256']==ref['inputFrameSha256']
                    get=lambda r:[(s['generation'],s['nominal']) for s in r['actualPlanner']['generations']]
                    assert get(actual)==get(ref)
                    signs=lambda r:[p['sign'] for p in r['extrusion']['pulses']]
                    print('PAIR',b,suffix or '32',signs(actual)==signs(ref),
                          actual['extrusion']['maximumObservedPending'],ref['extrusion']['maximumObservedPending'])
                    assert signs(actual)==signs(ref)
                    assert actual['extrusion']['maximumObservedPending']==ref['extrusion']['maximumObservedPending']
    else:
        for case,rows in groups.items():
            for row in rows:
                # The start is fixed using the previous run alone. Include
                # only gaps after the last ACK, when an extra line is free
                # to arrive without changing any prior transmission.
                gap=row['slope']['rxSlots']['afterAck']
                at=gap['start']+1
                last=row['hostCredit']['acknowledgements'][-1]['receivedAt']
                print('GAP',b,case,gap['duration'],at,last,flush=True)
                if at-616>last and at+40000<row['elapsedCycles']:
                    # On RF1000 the queue may be empty before the late frame.
                    # Require the four exact wait records when this occurs.
                    if str(Path(__file__).resolve().parents[1]/'task0032-point5') not in sys.path:
                        sys.path.append(str(Path(__file__).resolve().parents[1]/'task0032-point5'))
                    from warmup_observer import observe_warmups
                    with observe_warmups():
                        probe(evidence,archive,b,64 if case.endswith('64') else 32,at,None)
                else:
                    raise AssertionError('untested idle interval')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    source,zipname,sha,digest,board,mode,*args=sys.argv[1:]
    archive=Path(zipname)
    evidence=Path(source)
    assert board in win.BOARDS and sha256(archive.read_bytes()).hexdigest()==digest
    with ZipFile(archive) as z:
        a=json.loads(z.read('summary.json'))
        assert a['sha']==sha and not a['failures']
        assert z.read('summary.json')==(evidence/'summary.json').read_bytes()
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert irq['testedMerge']==sha
        assert irq['boards'][board]['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    if mode=='fixed':
        n,at=map(int,args)
        probe(evidence,archive,board,n,at,None)
    else:
        assert mode in ('regular','dynamic') and not args
        series(archive,evidence,board,mode)
