"""X44 CI dependencies and linked owners before and after the deposition fix.

Python 3.11+, active assertions, clean trusted firmware trees and original ZIPs.
Supply OLD_TREE OLD_ARDUINO OLD_NATIVE, optionally --candidate TREE ARDUINO NATIVE
--pins COMMIT SHA_A SHA_N and/or --tools avr-gcc.tar.bz2. No firmware execution.
"""
import argparse
from collections import Counter
from hashlib import file_digest,sha256
import json
from posixpath import normpath
from pathlib import Path
import re
import runpy
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

BASE=('c48c392c0f0d8cd2fa074e57079126c48d5ed70c',
      'a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
      '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc')
TOOL='bd8c37f6952a2130ac9ee32c53f6a660feb79bee8353c8e289eb60fdcefed91e'
X='RF2000-X44'
BOARDS={'RF1000','RF2000','RF2000v2',X}
SKETCH=X+'/build/sketch/'
REPO='/home/runner/work/Repetier-Firmware/Repetier-Firmware/'
TOOLS='/home/runner/work/_temp/avr-toolchain/'
DEPOSITION={'Repetier/StepExecutor.cpp','Repetier/ExtrusionCompensation.h'}
HOP='Repetier/PrintLayers.h'
CROSSING=DEPOSITION | {HOP,'Repetier/BedMesh.cpp','Repetier/Motion.cpp'}


def digest(body):
    return sha256(body).hexdigest()


def verify(path,expected):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==expected,path


def checkout(root,revision):
    def git(*args):
        return subprocess.check_output(['git','--no-optional-locks',*args],cwd=root).decode().strip()
    assert re.fullmatch('[a-f0-9]{40}',revision) and git('rev-parse','HEAD')==revision
    assert not git('status','--porcelain')


def archive(z,revision,native):
    assert len(z.namelist())==len(set(z.namelist()))
    report=json.loads(z.read('summary.json'))
    assert report['sha']==revision and not report['failures'] and set(report['targets'])==BOARDS
    if native:
        assert report['profile']=='native-avr-recovery'
    else:
        assert report['build_profile']=='standard-recovery' and report['host_requested']
    for board,t in report['targets'].items():
        for name,value in [('Repetier.ino.elf',t['elf_sha256']),('firmware.map',t['map_sha256']),
                           ('Repetier.ino.hex',t['image_sha256']['Repetier.ino.hex'])]:
            assert digest(z.read(board+'/build/'+name))==value
    return report


def dependencies(z,native):
    # Preserve the raw dependency rows, including token order, wrapping,
    # object targets and continuations. Replace only the board's build root.
    files={p for p in z.namelist() if p.endswith('.d')}
    assert {p[:-1]+'o' for p in files}=={p for p in z.namelist() if p.endswith('.o')}
    assert Counter(p.split('/')[0] for p in files)==dict.fromkeys(BOARDS,51 if native else 77)
    pattern=rb'/tmp/'+(b'rfx-native-' if native else b'rfx000-p0-')+rb'[a-z0-9_]{8}/'
    roots,rows,local,external={},{},{},Counter()
    for path in sorted(files):
        body=z.read(path)
        root=re.match(pattern,body).group()
        assert roots.setdefault(path.split('/')[0],root)==root
        assert body.startswith(root+path[:-1].encode()+b'o:')
        row=rows[path]=body.replace(root,b'@/')
        assert b'/tmp/' not in row
        if not path.startswith(SKETCH):
            continue
        direct=REPO+'Repetier/' if native else '@/'+SKETCH
        tools=TOOLS if native else '/home/runner/.arduino15/'
        args=row.decode().replace(chr(92)+chr(10),' ').split()[1:]
        src=path[len(SKETCH):-2]
        assert args[0]==direct+src and all(t.startswith((direct,tools)) for t in args)
        names=[t[len(direct):] for t in args if t.startswith(direct)]
        assert all('/' not in t and t not in ('','.','..') for t in names)
        assert len(names)==len(set(names))
        local[src]=names
        if native:
            external.update(x for x in args if x.startswith(tools))
    if not native:
        assert local.pop('Repetier.ino.cpp')==['Repetier.ino.cpp']
    counts=Counter(p for names in local.values() for p in names)
    assert (len(local),len(counts),counts.total())==(51,196,3669)
    assert [k for k,v in local.items() if 'FastRoot98.h' in v]==['Motion.cpp']
    for header,want in [('RF1000.h',{'RF1000':49}),('PreparedStepCadence.h',{}),('RampArithmetic.h',{})]:
        assert Counter(k.split('/')[0] for k,v in rows.items() if b'/'+header.encode() in v)==want
    assert [counts[k] for k in ('StepExecutor.cpp','PrintLayers.h','ExtrusionCompensation.h')]==[1,43,43]
    return rows,local,external


def hosts(root,z,revision):
    commands=z.read('host/commands.txt').decode().splitlines()
    tests={p.stem for p in (root/'tests').glob('*.py')}
    py=[c for c in commands if c.endswith('.py')]
    assert len(tests)==len(py)==255 and len(commands)==260
    assert set(py)=={'/usr/bin/python3 '+REPO+'tests/'+t+'.py' for t in tests}
    logs={k:z.read('host/'+k+'.txt') for k in sorted(tests)}
    assert {k for k,v in logs.items() if not v.strip()}=={
        'task0039-native-primitives','task0039-startup','gcode-acceleration','scan_settings_variant','twi-transfer'}
    assert sum(k.startswith('task0039-') for k in logs)==5
    assert logs['task0039-input-gate'].endswith(b'positive/negative paths PASS\n')
    assert logs['task0039-scan-random'].endswith(b'393216 clock samples, all 36 pairs, all mesh ranges PASS\n')
    assert b'Ran 4 tests' in logs['recovery-scan-boundary'] and logs['recovery-scan-boundary'].endswith(b'OK\n')
    inv=json.loads(logs['task0039-arduino-inventory'])
    sources=inv['sources']
    assert inv['source_sha']==revision and len(sources)==200
    assert set(sources)=={'Repetier/'+p.name for p in (root/'Repetier').iterdir()
                          if p.is_file() and p.suffix in ('.h','.cpp','.ino')}
    for name,item in sources.items():
        raw=(root/name).read_bytes()
        assert digest(raw)==item['sha256']
        generated=name.endswith('.ino')
        prefix=b'#include <Arduino.h>\n' if generated else b''
        prefix+=f'#line 1 "{REPO}{name}"\n'.encode()
        key=SKETCH+Path(name).name+('.cpp' if generated else '')
        assert z.read(key)==prefix+raw+(b'\n' if generated else b'')
    data={name:item['sha256'] for name,item in sources.items()}
    refill=json.loads(logs['task0032-refill-arrival'])
    pins=refill['sourceSha256']
    assert len(pins)==16 and DEPOSITION<=pins.keys() and pins.items()<=data.items()
    assert refill['numericalDelayedRefillTransfer'] and not refill['actualAvrExecution']
    assert refill['manifestControls']==168 and refill['counterexampleControls']==3
    assert not refill['releaseProof'] and not refill['foregroundServiceLowerBoundProven']
    name=br'paired forward/reverse cases\n' if revision==BASE[0] else b'deposition steps\n'
    assert logs['task0034-ecmp-integer-grid']==b'ECMP exact grid: 117440512 '+name
    fresh=logs['task0043-fresh-runtime']
    assert b'rejected cold starts and rechecked eligible starts PASS' in fresh
    assert b'sixteen compiled' in fresh and b'negative controls rejected PASS' in fresh
    assert b'PASS 24 ramp paths, 26186 slots, 63 joins, 9 re-arms' in logs['task0044-grid']
    assert b'1440 shared projections and five single-boundary cases PASS' in logs['task0032-queue-junction']
    assert logs['heater-lease-integrated'].count(b'ADC consume before release: 32 freshness, wrap, age and saved-I cases PASS')==2
    # The G1+X branch adds the +119 tie. Require the exact report
    # corresponding to the tested fixture, including the other three ties.
    ads=digest((root/'tests/task0032-twi-peripheral.py').read_bytes())
    ties={
        'c3b1140587ea98651864394b0a71d3b9007ad5945e9ca8ed011bf55f8f90ed54':b'+43, +51 and +146',
        'c90e52d258fc07a6a2241981b76a4d9562b9a426885deaf50d2ec453cdca481c':b'+43, +51, +119 and +146',
    }
    assert logs['task0032-twi-peripheral'].splitlines()[0]==(
        b'PASS: ADS first status bit at '+ties[ads]+b', both orders and branch-specific TX ties')
    assert b'braking: 56 requests' in z.read('task0032/direct-energy-host/RF2000-X44.log')
    assert b'4 repeated fractional lead interleavings PASS' in z.read('task0032/advance-potential-replay.log')
    depth=logs['task0044-depth'].decode()
    for n in (24,32,40,48):
        assert f'{n} slots, {(n-3)*88*3} brake cuts passed' in depth
    assert depth.count('1024 accepted')==12
    raw=[s.split() for s in logs['task0044-chords'].decode().splitlines() if s.startswith('lt45060 ')]
    assert len(raw)==12
    assert [(s[5],int(s[s.index('reverse')+1])) for s in raw]==list(zip(
        ('L0','L20','L24','L25','L26','L27','L28','L29','L30','L31','L32','L40'),
        (0,2,3,3,3,3,12,18,18,18,4,28),strict=True))
    return data,commands,{k:digest(v) for k,v in logs.items()}


def native_inputs(n,summary,local,external,sources):
    t=summary['targets'][X]
    raw=n.read(X+'/native-input-audit.json')
    assert digest(raw)==t['native_input_audit_sha256']
    audit=json.loads(raw)
    assert audit['arduino_core_input'] is False and audit['map_sha256']==t['map_sha256']
    expected={REPO+'Repetier/'+p:sources['Repetier/'+p] for names in local.values() for p in names}
    deps=audit['dependencies']
    assert len(expected)==196 and expected.items()<=deps.items()
    assert len(external)==24 and external.total()==1045 and deps.keys()-expected.keys()==external.keys()
    assert all(k.startswith(TOOLS) and k.endswith('.h') for k in external)
    objects=audit['objects']
    assert set(objects)=={'build/sketch/'+k+'.o' for k in local}
    assert all(digest(n.read(X+'/'+k))==v for k,v in objects.items())
    libs=audit['librariesAndCrt']
    assert len(libs)==5 and all(k.startswith(TOOLS) for k in libs)
    assert {Path(k).name for k in libs}=={'libatmega2560.a','libc.a','libgcc.a','libm.a','crtatmega2560.o'}
    linked=Counter(normpath(k) for k in audit['link_inputs'] if k.startswith(TOOLS))
    assert linked=={k:1+int(k.endswith('/libm.a')) for k in libs}
    return {'avr/'+p[len(TOOLS):]:sha for p,sha in (libs|{k:deps[k] for k in external}).items()}


def check_fade_calls(board,z):
    # The linker can now share the fade-end multiplication between display
    # and motion. Bind both direct callers in each actual machine listing.
    api=board.__globals__
    labels,code=api['listing'](z.read(X+'/disassembly.txt').decode())
    fade,=[at for at,name in labels.items() if name=='bedMeshFadeEndSteps()']
    mul,=[at for at,name in labels.items() if name=='__muluhisi3']
    assert (fade,mul)==(0xf228,0xc48a)
    sites=[]
    for pc,(size,op,arg) in code.items():
        if op not in ('call','rcall','jmp','rjmp'):
            continue
        if not re.search(r';\s*0x[0-9a-f]+\s*<|^0x[0-9a-f]+',arg):
            continue
        target=api['target'](arg)
        if target==fade:
            assert (size,op)==(4,'call')
            sites.append((pc,labels[max(at for at in labels if at<=pc)].split('(')[0]))
    assert sorted(sites)==[(0x1960c,'UIDisplay::parse'),(0x29464,'PrintLine::prepareQueueMove')]
    assert code[0xf28c][:2]==(4,'call') and api['target'](code[0xf28c][2])==mul


def library(root,a,n,targets,revision,arduino):
    # Rebuild just the link ownership. Clock measurements are separate.
    board=runpy.run_path(str(root/'tools/task0039-linked-inventory.py'))['board']
    comparison=json.loads(n.read('build-comparison.json'))
    assert comparison['testedMerge']==revision and comparison['arduinoSha256']==arduino
    entries=[]
    with patch.dict(board.__globals__,clock_costs=lambda *unused:None):
        for z,summary,kind,pin in ((a,targets[0],'canonical',arduino),(n,targets[1],'native',comparison['nativeSha256'])):
            report=json.loads(n.read(kind+'-library-inventory.json'))
            assert report['merge']==revision and report['archiveSha256']==pin
            linked=board(z,X,summary['targets'][X])
            assert linked.pop('clock') is None
            expected=report['boards'][X]
            equal_owners(linked,expected)
            if 'crossingCurrentSteps_' in (root/HOP).read_text():
                check_fade_calls(board,z)
            entries.append(linked)
    assert entries[0]==entries[1]
    result=entries[0]
    libs=result['libraries']
    assert len(libs)==4 and len(result['members'])==75
    assert [sum(v[k] for v in libs.values()) for k in ('flashBytes','staticSramBytes')]==[4123,2]
    return result


def linked0044(root,n,summary,revision):
    cases=list(runpy.run_path(str(root/'tools/task0044/run-linked.py'))['cases']())
    assert len(cases)==14
    assert sorted('task0044/'+k+'.txt' for k,_,_ in cases)==sorted(
        k for k in n.namelist() if k.startswith('task0044/'))
    jobs={}
    for label,probe,flags in cases:
        board=flags[flags.index('--board')+1] if '--board' in flags else 'RF1000'
        jobs[label]=board
        head,*rows=n.read('task0044/'+label+'.txt').decode().splitlines()
        assert rows and head.split()==[board,revision,summary['targets'][board]['elf_sha256']]
        if board==X:
            assert probe=='linked' and '--repeat' in flags
            assert re.fullmatch(r'Pair snapshot and commit CLI/count>=3 sites 0x[0-9a-f]+ 0x[0-9a-f]+',rows[0])
            assert len(set(rows[0].split()[-2:]))==2
            groups=['X16','X8','X4','X16 variable','X16 capped','X7/8 E0/1 J12','X7/8 E0/1 J6','X16 paired']
            wanted=[g+' '+op for g in groups for op in ('append','unchanged')]
            assert len(rows)==len(wanted)+1
            for line,key in zip(rows[1:],wanted,strict=True):
                assert re.fullmatch(re.escape(key)+r' n=80 clocks=\d+/[\d.]+/\d+ maxStack=\d+ maxMasked=\d+',line)
        if label=='diagonal-long':
            assert board=='RF1000' and flags[flags.index('--max-reverse')+1]=='18'
            sample=json.loads(rows[0])
            assert [sample[k] for k in ('moves','advance','eForward','eReverse','eNet')]==[1000,30,529,17,512]
    assert set(jobs)==BOARDS|{'mixed','straight','diagonal-long','rolling','heatwait','diagonal',
                              'no-advance','gap','expired','frozen'}
    assert all(v==(k if k in BOARDS else 'RF1000') for k,v in jobs.items())
    return cases


def tools(path,external,inventory):
    # Inspect the confirmed binary distribution in memory. GNU ar only
    # lists names from the four library files whose exact hashes agree.
    verify(path,TOOL)
    todo=external.copy()
    members=set()
    with TemporaryDirectory() as work,tarfile.open(path,mode='r|bz2') as tar:
        for entry in tar:
            if entry.name not in external:
                continue
            assert entry.name in todo and entry.isfile()
            raw=tar.extractfile(entry).read()
            assert digest(raw)==todo.pop(entry.name)
            if entry.name.endswith('.a'):
                f=Path(work)/Path(entry.name).name
                f.write_bytes(raw)
                names=subprocess.check_output(['ar','t',str(f)]).decode().splitlines()
                counts=Counter(names)
                selected=[m for m in inventory if m.startswith(f.name+'(')]
                assert selected
                for m in selected:
                    assert counts[m[len(f.name)+1:-1]]==1,m
                    members.add(m)
    assert not todo and members==set(inventory) and len(members)==75
    print('Package verified, 24 headers, 4 archives, CRT, 75 member names',flush=True)


def control(z,key,old,new):
    body=z.read(key)
    changed=body.replace(old,new,1)
    assert body!=changed
    class Altered:
        namelist=z.namelist
        def read(self,name):
            return changed if name==key else z.read(name)
    return Altered()


def reject(fn,*args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise AssertionError(('accepted altered record',fn.__name__))


def controls(root,a,n,summary,revision,inventory):
    reject(hosts,root,control(a,'host/commands.txt',b'task0039-startup.py',b'task0039-native-primitives.py'),revision)
    reject(hosts,root,control(a,'host/heater-lease-integrated.txt',b'32 freshness',b'31 freshness'),revision)
    reject(dependencies,control(n,SKETCH+'Motion.cpp.d',b'/FastRoot98.h',b'/FastRoot99.h'),True)
    diagonal='task0044/diagonal-long.txt'
    bad=control(n,diagonal,b'"eReverse": 17',b'"eReverse": 7')
    bad=control(bad,diagonal,b'"eForward": 529',b'"eForward": 519')
    reject(linked0044,root,bad,summary,revision)
    reject(linked0044,root,control(n,diagonal,b'RF1000 ',b'RF2000-X44 '),summary,revision)
    reject(linked0044,root,control(n,'task0044/'+X+'.txt',b'X16 paired append n=80',b'X16 paired append n=79'),
           summary,revision)
    # Identically wrong reports must fail the independent map comparison.
    fake=json.loads(json.dumps(inventory))
    fake['libraries']['libm.a']['flashBytes']+=1
    reject(equal_owners,inventory,fake)
    return 7


def equal_owners(calculated,report):
    assert calculated=={k:report[k] for k in ('libraries','members')}


def ownership(inventory):
    # A caller or target name must still be unique after renumbering.
    seen={}
    def name(s):
        key=re.sub(r'\.(lto_priv|constprop|isra)\.\d+',r'.\1',s)
        assert seen.setdefault(key,s)==s
        return key
    return Counter((member,name(t['caller']),name(t['target']),t['classification'])
                   for member,row in inventory['members'].items() for t in row['directTransfers'])


def reduced(inventory):
    # Across builds PCs move. Retain every member, symbol size and name,
    # including zero-sized extracted members. Compare individual callers separately.
    members=inventory['members']
    stable={k:(r['flashBytes'],r['staticSramBytes'],r['eepromBytes'],
               sorted((s['name'],s['bytes']) for s in r['symbols'])) for k,r in members.items()}
    incoming=Counter(t['classification'] for r in members.values() for t in r['directTransfers'])
    return stable,incoming


def pair(paths,pins):
    root,arduino,native=[s.resolve() for s in paths]
    revision,sha_a,sha_n=pins
    assert sha_a!=sha_n
    checkout(root,revision)
    verify(arduino,sha_a)
    verify(native,sha_n)
    with ZipFile(arduino) as a,ZipFile(native) as n:
        ar=archive(a,revision,False)
        nr=archive(n,revision,True)
        sources,commands,logs=hosts(root,a,revision)
        ad,local,_=dependencies(a,False)
        nd,other,external=dependencies(n,True)
        assert len(ad)+len(nd)==512 and local==other
        packages=native_inputs(n,nr,local,external,sources)
        entries=library(root,a,n,(ar,nr),revision,sha_a)
        members,transfers=reduced(entries)
        edges=ownership(entries)
        assert edges.total()==transfers.total()
        jobs=linked0044(root,n,nr,revision)
        checked=controls(root,a,n,nr,revision,entries)
        silent=['tests/task0039-native-primitives.py','tests/task0039-startup.py',
                'Repetier/FirmwareMain.cpp','Repetier/AvrClock.cpp','Repetier/AvrClock.h',
                'Repetier/ExtruderEnablePins.h','Repetier/FastIO.h']
        quiet={k:digest((root/k).read_bytes()) for k in silent}
    checkout(root,revision)
    print(json.dumps(dict(commit=revision,archives=[sha_a,sha_n],hostCommands=len(commands),
          hostEntrypoints=len(logs),inputs=len(sources),lists=[len(ad),len(nd)],shared=len(local),
          localEdges=sum(map(len,local.values())),externalEdges=external.total(),headers=len(external),
          includes={h:sum(h in names for names in local.values()) for h in ('PrintLayers.h','ExtrusionCompensation.h')},
          libraries=entries['libraries'],members=len(members),directTransfers=transfers,
          native0044=len(jobs),X44Lookahead=16*80,controlsRejected=checked,releaseProof=False),sort_keys=True),flush=True)
    return dict(commands=commands,sources=sources,dependencies=(ad,nd),external=packages,members=members,
                edges=edges,jobs=jobs,logs=logs,silent=quiet,tools=nr['toolchain_sha256'])


def compare(old,new):
    for k in ('dependencies','commands','external','members','jobs','silent','tools'):
        assert old[k]==new[k],k
    def changed(key):
        a,b=old[key],new[key]
        assert a.keys()==b.keys()
        return [k for k in sorted(a) if a[k]!=b[k]]
    sources=changed('sources')
    assert set(sources) in (DEPOSITION,DEPOSITION|{HOP},CROSSING)
    expected=old['edges'].copy()
    if set(sources)==CROSSING:
        def entry(caller):
            return ('libgcc.a(_muluhisi3.o)',caller,'__muluhisi3','compiler-runtime-or-other')
        uid=entry('UIDisplay::parse(char const*, bool) [clone .constprop]')
        fade=entry('bedMeshFadeEndSteps()')
        assert expected[uid]>=1 and not expected[fade]
        expected[uid]-=1
        expected[fade]=1
    assert expected==new['edges']
    logs=changed('logs')
    print(json.dumps(dict(changedSources=sources,changedHostLogsRaw=logs,
                     dependencyListsMatched=512,linkedMembersMatched=75,transfersMatched=new['edges'].total(),
                     withHop=HOP in sources,sharedFade=set(sources)==CROSSING,releaseProof=False),sort_keys=True),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old',nargs=3,type=Path)
    parser.add_argument('--candidate',nargs=3,type=Path,metavar=('CHECKOUT','ARDUINO','NATIVE'))
    parser.add_argument('--pins',nargs=3,metavar=('COMMIT','SHA_A','SHA_N'))
    parser.add_argument('--tools',type=Path)
    args=parser.parse_args()
    if not __debug__ or bool(args.candidate)!=bool(args.pins):
        parser.error('Use assertions. For a comparison supply both --candidate and --pins')
    old=pair(args.old,BASE)
    if args.tools:
        tools(args.tools,old['external'],old['members'])
    if args.candidate:
        compare(old,pair(args.candidate,args.pins))
    else:
        print('Baseline only. No candidate compared.')
