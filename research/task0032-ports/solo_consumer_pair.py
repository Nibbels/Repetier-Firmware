"""Reconcile #2995/#1431 with #2996/#1432 and replay both Solo decimal owners.

Use trusted inputs. Arguments: firmware Git tree (both commits available), four
ZIPs in the order above. Python 3.11+ with assertions, Linux and GNU C++.
Host probes only. No AVR build or hardware.
"""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

import solo_consumer_scope as scope
import solo_consumers as base
from solo_host_edges import stable
from solo_replay_headers import WRAPPER

OLD=base.SHA
NEW='7af9fd81da621cba46dacd7ffc976d1c8c4eca83'
PINS=((OLD,base.CI,base.NATIVE),
      (NEW,'9448ba543c0e8089ca091760c78eb3fa2c5e380d8d0b04eb0781ee4989d8da83',
           'f14bd7216a8724e3d030862fd8ff851dc5ccd338a0a91d76f00f9aec30dcb6bb'))
BOARDS={'RF1000','RF2000','RF2000v2',base.BOARD}
UI='tools/task0034/linked_structure.py'


def sources(root):
    def git(*args):
        return subprocess.check_output(['git','--no-optional-locks',*args],cwd=root)
    changes=git('diff','--name-status','--no-renames',OLD,NEW).decode().splitlines()
    names=['linked_ownership','linked_publication','linked_response','linked_stack',
           'linked_structure','p0-release-gate','review-lto-stores']
    assert changes==['M\ttools/task0034/'+n+'.py' for n in names]
    data,prior=scope.sources(root)
    tree={}
    for entry in git('ls-tree','-r',NEW).decode().splitlines():
        info,name=entry.split('\t',1)
        tree[name]=info.split()[-1]
    assert len(data)==694 and all(scope.blob(v)==tree[k] for k,v in data.items())
    extra={k for k in tree if k.startswith('tests/')} | {
        'research/task0043/first-model-command.py','tools/task0034/renew-bound.py',
        'tools/task0034/recovery-link.py','tools/task0034/verified-build.py'}
    assert len(data.keys()|extra)==852
    assert all(tree[k]==scope.blob((root/k).read_bytes()) for k in extra)
    assert not (data.keys()|extra).intersection(c.split('\t')[1] for c in changes)
    assert scope.workflows(data) and scope.historical(data)
    lines={}
    for sha,i in ((OLD,107),(NEW,106)):
        lines[sha]=git('show',sha+':'+UI).splitlines()[i-1]
    assert lines[OLD]==lines[NEW] and b'UIDisplay::executeAction' in lines[NEW]
    return data,prior,lines[NEW]


def dependencies(z,native):
    # One temporary directory per board. Compare even the object targets,
    # external paths, continuation lines, ordering and duplicates within a route.
    dep={p for p in z.namelist() if p.endswith('.d')}
    assert {p[:-1]+'o' for p in dep}=={p for p in z.namelist() if p.endswith('.o')}
    assert Counter(p.split('/')[0] for p in dep)==dict.fromkeys(BOARDS,51 if native else 77)
    pattern=rb'/tmp/'+(b'rfx-native-' if native else b'rfx000-p0-')+rb'[a-z0-9_]{8}/'
    roots,table,local={},{},{}
    for path in sorted(dep):
        body=z.read(path)
        root=re.match(pattern,body).group()
        assert roots.setdefault(path.split('/')[0],root)==root
        assert body.startswith(root+path[:-1].encode()+b'o:')
        row=table[path]=body.replace(root,b'@/')
        assert b'/tmp/' not in row
        if not path.startswith(base.SKETCH):
            continue
        direct=base.REPO+'Repetier/' if native else '@/'+base.SKETCH
        tools='/home/runner/work/_temp/avr-toolchain/' if native else '/home/runner/.arduino15/'
        args=row.decode().replace(chr(92)+'\n',' ').split()[1:]
        src=path[len(base.SKETCH):-2]
        assert args[0]==direct+src and all(t.startswith((direct,tools)) for t in args)
        files=[t[len(direct):] for t in args if t.startswith(direct)]
        assert all('/' not in t and t not in ('','.','..') for t in files)
        assert len(files)==len(set(files))
        local[src]=files
    if not native:
        assert local.pop('Repetier.ino.cpp')==['Repetier.ino.cpp']
    counts=Counter(t for files in local.values() for t in files)
    assert (len(local),len(counts),sum(counts.values()))==(51,196,3669)
    assert [k for k,v in local.items() if 'FastRoot98.h' in v]==['Motion.cpp']
    for header,want in [('RF1000.h',{'RF1000':49}),('PreparedStepCadence.h',{}),('RampArithmetic.h',{})]:
        assert Counter(k.split('/')[0] for k,v in table.items() if b'/'+header.encode() in v)==want
    return table,local


def host(z,sha,line):
    files={p[5:]:z.read(p) for p in z.namelist() if p.startswith('host/')}
    assert len(files)==262 and len(files['commands.txt'].splitlines())==259
    tests=[Path(k).stem for k in files['commands.txt'].decode().splitlines() if k.endswith('.py')]
    assert {t for t in tests if not files[t+'.txt'].strip()}=={
        'task0039-native-primitives','task0039-startup','gcode-acceleration',
        'scan_settings_variant','twi-transfer'}
    for name in ['cu025-hal-rest-inventory','cu059-recovery-presentation','task0039-arduino-inventory']:
        path=name+'.txt'
        assert files[path].count(sha.encode())==1
        files[path]=files[path].replace(sha.encode(),b'@SHA')
    path='ui-action-encoding.txt'
    hit=UI.encode()+(b':107:' if sha==OLD else b':106:')+line
    assert files[path].splitlines().count(hit)==1
    files[path]=files[path].replace(hit,b'@checked-reference')
    for test,n in [('heater-compare-clear-avr-probe',1),('heater-event-pwm-avr-probe',1),
                   ('heater-lease-avr-probe',1),('task0034-event-log-avr',4),
                   ('thermal-emergency-avr-probe',4)]:
        path=test+'.txt'
        matches=re.findall(rb'/tmp/tmp[a-z0-9_]{8}/(?=(?:RF[0-9A-Za-z-]+/)?probe(?:-[23])?\.elf)',files[path])
        assert len(matches)==n and len(set(matches))==1 and files[path].count(matches[0])==n
        files[path]=files[path].replace(matches[0],b'@TMP/')
    files['task0032-foreground.txt']=stable('task0032-foreground',files['task0032-foreground.txt'])
    return files


def silent_probes(root,data):
    # Both Task0039 command logs are empty. Check what the two probes
    # actually compile with the existing temporary dependency wrapper.
    main=data['Repetier/FirmwareMain.cpp']
    generated=main[main.index(b'void initializeAvrPeripherals()'):].replace(
        b'int main()',b'int firmwareMain()',1)
    real=shutil.which('c++')
    assert real
    with tempfile.TemporaryDirectory() as work:
        wrapper=Path(work)/'c++'
        wrapper.write_text(WRAPPER)
        wrapper.chmod(0o700)
        env=dict(os.environ,CXX=str(wrapper),REAL_CXX=real,TMPDIR=work,OBS=work)
        for test in ('task0039-native-primitives','task0039-startup'):
            assert not subprocess.check_output(
                [sys.executable,'-B',root/'tests'/(test+'.py')],cwd=root,env=env)
        rows=[json.loads(p.read_bytes()) for p in Path(work).glob('*.json')]
        assert len(rows)==34
        for name,count in [('AvrClock.cpp',1),('AvrClock.h',1),
                           ('ExtruderEnablePins.h',32),('FastIO.h',32)]:
            k='Repetier/'+name
            assert sum(row.get(str(root/k))==sha256(data[k]).hexdigest() for row in rows)==count
        inc,=[h for row in rows for p,h in row.items() if Path(p).name=='actual.inc']
        assert inc==sha256(generated).hexdigest()
    print('Silent Task0039 host probes: 1 clock, 32 GPIO, 1 startup')


def decimal(root,a,n,ref):
    # Run after checking all repository source files used by the parser test.
    mod=runpy.run_path(str(root/'tools/task0032/linked-decimal32.py'))
    tokens,cases=mod['inputs']()
    for seq,size,pin in [(tokens,191,'5faa8fb0a93d2bc222396129bf313c67c19a74bff13d6485e169e7b4cc480641'),
                         (cases,3437,'b55bf46f55b0c01d800e7b38117b0381e514687d40c9b595f69c80436111b02c')]:
        assert len(set(seq))==len(seq)==size and sha256(b'\0'.join(seq)).hexdigest()==pin
    both=[]
    for archive in (a,n):
        img=mod['Image'](archive,base.BOARD)
        addr=img.find('::parseDecimal32(')
        assert addr==int(ref['address'],16) and img.sizes[ref['symbol']]==ref['bodyBytes']
        rows={w:mod['measure'](img,addr,w) for w in cases}
        assert [rows[t][0] for t in tokens]==ref['historicalPerTokenCycles']
        assert max(c for c,s in rows.values())==ref['maxTestedCycles']==984
        assert max(s for c,s in rows.values())==ref['maxTestedStackIncludingEntryPc']==13
        both.append(rows)
    assert both[0]==both[1]
    print('Solo decimal: 191 historical, 3437 distinct per image, same cycles and stack')


def main(root,old_a,old_n,new_a,new_n):
    data,prior,line=sources(root)
    results=[]
    for (sha,ca,cn),(a,n) in zip(PINS,[(old_a,old_n),(new_a,new_n)],strict=True):
        # The old dependency helper embeds one CI temp path. Only reuse
        # the source, manifest, host and report checks for their pinned SHA.
        with patch.object(base,'SHA',sha),ZipFile(a) as ci,ZipFile(n) as native:
            base.archive(a,ca)
            base.archive(n,cn)
            base.sketch(ci,data)
            ar,local=dependencies(ci,False)
            nr,other=dependencies(native,True)
            assert local==other and all('Repetier/'+x in data for r in local.values() for x in r)
            headers={Path(k).name for k in data if k.startswith('Repetier/') and k.endswith('.h')}
            assert headers.difference(*local.values())=={'RF1000.h','PreparedStepCadence.h','RampArithmetic.h'}
            logs=host(ci,sha,line)
            hashes={k:sha256(ci.read('host/'+k)).digest() for k in logs}
            reports=[json.loads(ci.read('task0032/linked-'+k+'.json'))['boards'][base.BOARD]
                     for k in ('decimal32','fastroot98')]
            results.append((ar,nr,local,logs,reports,base.bundle(ci,data),base.evidence(ci,data),
                            base.host(ci,base.selected(root)),scope.host(data,prior,ci)))
            if sha==OLD:
                earlier=hashes
    assert results[0]==results[1]
    assert sum(earlier[k]!=v for k,v in hashes.items())==10
    print('Both pairs: 512 dependency files, 51 shared Solo units, 196 local files, 3669 ordered entries')
    print('Host: 254 Python runs, 262 members, 252 byte-identical, 10 reconciled')
    silent_probes(root,data)
    decimal(root,new_a,new_n,reports[0])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
