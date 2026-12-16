"""Run python3 /path/to/mesh_reserve_audit.py /path/to/main295.zip --replay on the #2929 artifact.
Run in an empty scratch directory. Data and optional replays go in the current directory.
"""
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict, Counter
from hashlib import sha256
from bisect import bisect_left
import json, sys, subprocess, fnmatch

root=Path.cwd()
boards=['RF1000','RF2000','RF2000v2','RF2000-X44']
def rows(path):
    return json.loads((root/path).read_bytes())
def extract(z):
    digest=sha256()
    board=data=None
    with z.open('task0032/linked-advance-debt.json') as f:
        for line in f:
            digest.update(line)
            if data is not None:
                if line.startswith(b'      ]'):
                    (root/(board+'.'+key)).write_bytes(data+b']')
                    data=None
                else:
                    data.extend(line)
            elif line.startswith(b'    "RF'):
                board=line.split(b'"')[1].decode()
                assert board in boards
            elif board and line.startswith(b'      "mesh') and line.rstrip().endswith(b'['):
                key=line.split(b'"')[1].decode()
                assert key.isalnum()
                data=bytearray(b'[')
    assert digest.hexdigest()=='f29960696a42f80f2b5711b477f83f35fabd8db286ac3e96acd8883f355be6b0'
def replay(z):
    ev=root/'evidence'
    src=root/'src'
    keep=['task0032/mesh-live-source.zip','summary.json','task0032/irq-cpu.json','task0032/linked-transport.json','*/symbols.txt','*/disassembly.txt','*/build/Repetier.ino.elf','*/build/Repetier.ino.hex','*/build/sketch/*']
    z.extractall(ev,[p for p in z.namelist() if any(fnmatch.fnmatchcase(p,g) for g in keep)])
    archive=ev/keep[0]
    assert sha256(archive.read_bytes()).hexdigest()=='fdbc64cdb1260396f4111a070747e0d31cdce14160c0cd3e97b1a05be933dc29'
    with ZipFile(archive) as s:s.extractall(src)
    manifest=rows('src/mesh-live-source-manifest.json')
    assert manifest['testedMerge']=='5d4b3a188efc128fde2696e277eb536787b5f308'
    for name,digest in manifest['files'].items():assert sha256((src/name).read_bytes()).hexdigest()==digest
    for b in boards:
        for order in ['early','late']:
            out=root/('8.'+b+('.late' if order=='late' else '')+'.json')
            subprocess.run([sys.executable,'-B',src/'tools/task0032/mesh_live_diagnostic.py','--board',b,'--evidence',ev,'--short-reserve','8','--control-order',order,'--out',out],check=True)
            if not any(d['controlReadTies'] for d in rows(out)):break
def reserve(d):
    x=d['actualXRises'];periods=d['expectedPeriods'];begin=d['firstStartCycle'];pub=d['lastPublicationCycle']
    n=bisect_left(x,begin)
    assert n==d['completedAtStart'] and len(x)==len(periods)==d['completedSlots']
    assert all(v-u>=p for u,v,p in zip(x,x[1:],periods[1:]))
    assert len(d['actualERises'])==d['physicalERises'] and not d['hardwareDOR'] and not d['firmwareLossFlags']
    assert d['actualRx']['udrReads']==d['actualRx']['offeredFrames']==60
    tr=d['eepromTransactions'];stores=d['offsetStores']
    assert [r['value'] for r in tr[-1]['received']]==[t['value'] for t in tr[0]['transmitted'][2:]]
    assert len(stores)==14 and tr[-1]['stopComplete']<stores[0]['cycle']<stores[-1]['cycle']==pub
    lower=sum(periods[n+1:])-(pub-begin)
    observed=x[-1]-pub
    assert lower==d['derivedRemainingReserveLowerAfterObservedService']
    assert observed==d['observedLastXMinusPublicationCycles']
    assert d['reserveCase']==('exhausted' if observed<0 else 'sufficient' if lower>0 else 'unproved')
    assert (d['observedQueueEmptyCycle']<pub)==(observed<0)
    k=len(d['segments'])-3
    assert [s[0] for s in d['segments']]==[128,128]+[1]*k+[4]
    groups[k].append((lower,observed,x[n-1]+sum(periods[n:])-pub,d['queueAtStart']['count'],len(x)-n))
def active(row,kind):
    d=row['actualMeshLiveService']; read=d['readback']; stores=d['ramStores']
    assert [r['value'] for r in read['received']]==d['program']['data']
    assert read['stopComplete']<stores[0]['cycle']<stores[-1]['cycle']==d['lastPublicationCycle']
    if kind=='Powered':
        assert row['cmpPhysicalRises']==0 and d['poweredLease']['grants']
        stats['powered-only']+=1
        return
    assert d['zeroDemandThermalCall']
    pair=kind=='ContinuousPair'
    a=d['continuousPair' if pair else 'activeCmp']; pulses=a['physicalZPulses']
    z=a['initialTarget']
    if pair:
        assert a['eepromPrograms']==1 and a['additionalUpPrograms']==0
        assert pulses[5]['fall']<a['upOffsetStores'][0]['cycle']<a['upOffsetStores'][-1]['cycle']<a['upTargetCycle']<pulses[6]['rise']
        signs=[1]*6+[-1]*6
    else:
        signs=[1]*6 if z==173 else [-1]*7
    target=next(t for t in a['targets'] if t['target']!=z)
    assert stores[-1]['cycle']<target['cycle']<pulses[0]['rise']
    assert [p['sign'] for p in pulses]==signs and len(pulses)==row['cmpPhysicalRises']
    prev=0
    for p in pulses:
        z+=p['sign']
        assert prev<p['rise']<p['fall'] and p['applied']==z
        prev=p['fall']
    assert z==a['finalTarget']
    stats[(kind, a['initialTarget'], z, len(signs))]+=1
if not __debug__:raise SystemExit('Python assertions required')
if len(sys.argv)>1:
    assert sha256(Path(sys.argv[1]).read_bytes()).hexdigest()=='85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
    with ZipFile(sys.argv[1]) as z:
        extract(z)
        if '--replay' in sys.argv:replay(z)
stats=Counter();groups=defaultdict(list)
for b in boards:
    for d in rows(b+'.meshShortReserveCases'):reserve(d)
    f='8.'+b
    if (root/(f+'.json')).exists():
        early=rows(f+'.json')
        for d in early:reserve(d)
        if any(d['controlReadTies'] for d in early):
            for d in rows(f+'.late.json'):reserve(d)
    for k in ['ActiveCmp','ContinuousPair','Powered']:
        for d in rows(b+'.mesh'+k+'Cases'):active(d,k)
if '--replay' in sys.argv:
    assert {k:len(v) for k,v in groups.items()}=={4:6,6:6,7:6,8:6}
    assert min(min(v[0] for v in groups[k]) for k in (7,8))==56
    assert min(v[0] for v in groups[8])==11688
print('extra, count, lower, last X, projected from previous X, queue count, remaining steps')
for k,g in sorted(groups.items()):print(k,len(g),[(min(v),max(v)) for v in zip(*g)])
print(stats)
