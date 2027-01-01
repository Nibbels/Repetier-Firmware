"""Identify the executable and replay inputs shared by two exact CI pairs.

python3 -B reloc_pair.py REV SHA_A SHA_N ARDUINO.zip NATIVE.zip [--expect SUMMARY]
The summary excludes the P0 decision. Qualify the current pair independently.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
HEX='Repetier.ino.hex'
ELF='Repetier.ino.elf'


def digest(data):
    return sha256(data).hexdigest()


def stamp(data):
    return digest(json.dumps(data,sort_keys=True,separators=(',',':')).encode())


def read(z,name):
    return json.loads(z.read(name))


def images(z,rev,native):
    summary=read(z,'summary.json')
    assert summary.pop('sha')==rev and summary['failures']==[]
    assert set(summary['targets'])==set(BOARDS)
    listings={}
    for board,t in summary['targets'].items():
        p=board+'/'
        def check(name,pin):
            assert digest(z.read(p+name))==pin,(board,name)
        check('build/firmware.map',t.pop('map_sha256'))
        check('build/'+ELF,t['elf_sha256'])
        files=t['image_sha256']
        expected={HEX,'Repetier.ino.eep'}
        if not native:
            expected.update('Repetier.ino.with_bootloader.'+s for s in ('bin','hex'))
        assert set(files)==expected
        for name,pin in files.items():
            check('build/'+name,pin)
        if native:
            name='native-input-audit.json'
            check(name,t.pop('native_input_audit_sha256'))
            t['deps']=read(z,p+name)['dependencies']
        else:
            prefix=p+'build/sketch/'
            t['sketch']={k[len(prefix):]:digest(z.read(k)) for k in z.namelist()
                         if k.startswith(prefix) and k.endswith(('.cpp','.h'))}
            assert len(t['sketch'])==200
        code=z.read(p+'disassembly.txt')
        listings[digest(code)]='listing-'+board
        lines=re.findall(rb'^[ \t]*[a-f0-9]+:[ \t]+(?:[a-f0-9]{2}[ \t]+)+.*$',code,re.M)
        assert len(lines)>90000
        t['machine']=digest(b'\n'.join(lines))
        for name in ('recovery-text.bin','symbols.txt','avr6-recovery.x','verification.json'):
            t[name]=digest(z.read(p+name))
        print('native' if native else 'Arduino',board,t['elf_sha256'],files[HEX])
    return stamp(summary),listings


def reports(a,n,rev,pa,listings):
    p=read(a,'a73-linked.json')
    assert p['merge']==rev and p['archiveFailures']==[]
    for board in BOARDS:
        for name,pin in p['boards'][board]['hashes'].items():
            assert digest(a.read(board+'/'+name))==pin
    print('embedded P0, separate',p['releaseProof'],digest(a.read('a73-linked.json')))
    other=read(n,'build-comparison.json')
    assert other.pop('testedMerge')==rev and other.pop('arduinoSha256')==pa
    assert re.fullmatch('[a-f0-9]{64}',other.pop('nativeSha256'))
    assert set(other['boards'])==set(BOARDS)
    assert all(v['allDifferencesResolved'] for v in other['boards'].values())
    ovf=read(n,'overflow-readiness.json')
    assert ovf.pop('testedMerge')==rev and ovf.pop('sha256')==pa

    def canonical(row):
        if isinstance(row,list):
            return [canonical(r) for r in row]
        if not isinstance(row,dict):
            return row
        return {k:listings[val] if k in ('disassembly.txt_sha256','disassembly_sha256',
                                         'disassemblySha256') else canonical(val)
                for k,val in row.items()}
    # Keep the large debt histories byte exact. The generator appends
    # candidate_sha and metadata after all boards, in a short suffix.
    def debt(name):
        h=sha256()
        tail=b''
        with a.open(name) as stream:
            while part:=stream.read(1<<20):
                block=tail+part
                h.update(block[:-65536])
                tail=block[-65536:]
        head,tag,meta=tail.rpartition(b'\n  "candidate_sha":')
        assert tag
        h.update(head)
        suffix=json.loads(b'{'+tag+meta)
        assert set(suffix)=={'candidate_sha','metadata'} and suffix.pop('candidate_sha')==rev
        assert set(suffix['metadata'])==set(BOARDS)
        return stamp([h.hexdigest(),canonical(suffix)])
    checks={}
    for k in a.namelist():
        if k.startswith('task0032/') and k.count('/')==1 and k.endswith('.json'):
            if k=='task0032/linked-advance-debt.json':
                checks[k]=debt(k)
                continue
            row=read(a,k)
            for tag in ('candidate_sha','testedMerge'):
                if tag in row:
                    assert row.pop(tag)==rev
            for tag in ('sha256','archiveSha256'):
                if tag in row:
                    assert row.pop(tag)==p['archiveSha256']
            checks[k]=stamp(canonical(row))
    assert len(checks)==22
    bundle=a.read('task0032/mesh-live-source.zip')
    with ZipFile(BytesIO(bundle)) as z:
        manifest='mesh-live-source-manifest.json'
        data=read(z,manifest)
        assert data['testedMerge']==rev
        assert sorted(z.namelist())==sorted([manifest,*data['files']])
        for name,pin in data['files'].items():
            assert digest(z.read(name))==pin
    logs={}
    for k in a.namelist():
        if k.startswith('task0032/') and k.count('/')==1 and k.endswith('.log'):
            text=a.read(k).decode()
            if k.endswith('linked-advance-debt.log'):
                label='Mesh live source bundle '+rev+' '+digest(bundle)
                assert text.count(label)==1
                text=text.replace(label,'verified mesh sources')
                for board in BOARDS:
                    assert len(re.findall('^'+board+' 48 linked debt boundary/retry cases ',text,re.M))==1
                assert text.count('Linked debt replay complete:')==1
            text=re.sub(r'elapsed_seconds=\d+\.\d+','elapsed_seconds',text)
            # Four parallel debt workers can report in a different order.
            logs[k]=stamp(sorted(text.splitlines()) if k.endswith('linked-advance-debt.log') else text)
    assert len(logs)==18
    print('0032 JSON/logs/sources',len(checks),len(logs),len(data['files']))
    return dict(paired=stamp(other),overflow=stamp(ovf),sources=stamp(data['files']),
                reports=stamp(checks),logs=stamp(logs))


def fingerprint(rev,pa,pn,left,right):
    assert re.fullmatch('[a-f0-9]{40}',rev) and pa!=pn
    with ZipFile(left) as a,ZipFile(right) as n:
        for z,path,pin in ((a,left,pa),(n,right,pn)):
            assert digest(Path(path).read_bytes())==pin
            assert len(z.namelist())==len(set(z.namelist()))
        ar,listings=images(a,rev,False)
        nr,_=images(n,rev,True)
        result=dict(arduino=ar,native=nr,**reports(a,n,rev,pa,listings))
    print('groups',result)
    return stamp(result)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('pair',nargs=5)
    parser.add_argument('--expect')
    args=parser.parse_args()
    value=fingerprint(*args.pair)
    print('program and replay digest',value)
    if args.expect:
        assert value==args.expect
        print('PASS unchanged executable and replay inputs, separate P0 required')
