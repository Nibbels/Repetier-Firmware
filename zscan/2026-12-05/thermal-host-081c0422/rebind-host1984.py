#!/usr/bin/env python3
"""Exact #1984 rebind of the reviewed M360/receive-preview bounds."""
import argparse,hashlib,json,lzma,subprocess,sys,tarfile,zipfile
from pathlib import Path
OLD='acbca7e8a2a9438274995afefa1d8274ec37ad54'
NEW='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
OLDZIP='154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0'
NEWZIP='b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
OLDST='6ddb56f21a138e53845e1cfc95107b58d28e72bde1c3c9074c23544fd15928fd'
NEWST='ce8f79a13672d6c52aa9256fba969a56fcbb70644349b0e43b4bad58c92c79e6'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
CHANGES={'Communication.cpp':('7255f5f58087a7c2a3cd3abeadb3fae9db47a0c7ae53b543afdf8d84fccf0419','a74476196472d321bf3fc1c7aa3d0ffe03c53debeb9b737b409402454cd9ed2a'),
         'TemperatureControl.cpp':('d9eaf56762379f045327a3a9cfc3f059fd63208b4dc61a7ddf2e09e3b60ce44b','0548fb185ed74aa835e84c3de88f02da5d34669eb612e47f0ae8e090c09d59ca')}
def sha(b):return hashlib.sha256(b).hexdigest()
def checked(path,h,xz=False):
    b=path.read_bytes()
    if xz:b=lzma.decompress(b)
    assert sha(b)==h,(path,sha(b))
    return b
def member(path,name,h):
    with tarfile.open(path,'r:xz') as t:
        b=t.extractfile(name).read()
    assert sha(b)==h
    return b
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('mode',choices=('preview','m360'))
    for k in ('evidence','old','new','work','out'):a.add_argument(k,type=Path)
    a=a.parse_args();a.work.mkdir(parents=True,exist_ok=True)
    src=a.evidence/'zscan/2026-12-05/thermal-host-081c0422';zscan=src.parent
    assert sha(a.old.read_bytes())==OLDZIP and sha(a.new.read_bytes())==NEWZIP
    with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
        for b in BOARDS:
            files=[n for n in old.namelist() if n.startswith(b+'/build/sketch/') and n.endswith(('.cpp','.h','.c','.ino','.S'))]
            assert len(files)==174
            assert {n.rsplit('/',1)[1] for n in files if old.read(n)!=new.read(n)}==set(CHANGES)
            for name,(x,y) in CHANGES.items():
                n=b+'/build/sketch/'+name
                assert sha(old.read(n))==x and sha(new.read(n))==y
    # The reviewed source changes are solely the autotune completion /
    # result message. Keep all original graph assertions.
    (a.work/'m360_linked.py').write_bytes(member(zscan/'m360-linked-1939-takeover/m360-linked-evidence.tar.xz','m360_linked.py','cabc9ca1f5e64d544aa1e947086b90208d873fb195f3067538cb0c1384cab9f8'))
    if a.mode=='preview':
        original='preview_bound_1953.py.xz';original_hash='e28c9518e50f302a22f10f952dce9fb5ca36e0a960cd4a16a197f83ff6f0ceb0'
        reference='preview-bound-1953.json.xz';reference_hash='9bc0ebca60c3f4fe69047c9d141db9bfabaffcd4c3fdd069b045fdff055aae77'
        args=[a.new,a.out]
    else:
        (a.work/'joint_reserve_budget_1950.py').write_bytes(member(src/'joint-reserve-budget-1950.tar.xz','joint_reserve_budget_1950.py','5f290562e968ac4e0da8e749cb55497966046e02677eae35014a6aa027889df4'))
        (a.work/'m360_budget_1951.py').write_bytes(checked(src/'m360_budget_1951.py.xz','86277fe51e4aed1c0bc628671fb3e9457b9a0ae2c9abdf6838fe682ea878e769',True))
        stationary=a.work/'stationary.json';stationary.write_bytes(checked(src/'reentry-1984-reports/stationary-rebind.json.xz',NEWST,True))
        original='m360_format_bound_1953.py.xz';original_hash='a085a863df8c30cdddf92c1f39964137a15618cacf55282af670747e22d1f357'
        reference='m360-format-bound-1953.json.xz';reference_hash='73910c6f636a7a0b7ee0a9b827dd75fe7499ba054647112653707963ad5a31ff'
        args=[a.new,stationary,a.out]
    s=checked(src/original,original_hash,True).decode()
    # Formatter proof pins prepared source *without* the Arduino #line.
    stripped={'Communication.cpp':('e5b8c25f58ced509f709e52da252cf85df935282c5afeaeeb89b1097743f3b58','2ea5f59a2440173ebed76b058fc9f8e5938a7818a438708bf8dcb05048776133'),
              'TemperatureControl.cpp':('b413aae6c76e478d443acc770b86d866536d7e350133d4035f264c4d5c1a9b35','34b118d9509929fd704a7315d3afbfbdb4d76e0c9c720b208d31639d05f55251')}
    with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
        for b in BOARDS:
            for name,(x,y) in stripped.items():
                n=b+'/build/sketch/'+name
                assert sha(old.read(n).split(b'\n',1)[1])==x
                assert sha(new.read(n).split(b'\n',1)[1])==y
    substitutions=[(OLD,NEW),(OLDZIP,NEWZIP),(OLDST,NEWST),*CHANGES.values(),*stripped.values()]
    counts={x:s.count(x) for x,y in substitutions}
    assert counts[OLD] and counts[OLDZIP]
    if a.mode=='m360':
        # Read the actual SOURCE table from the exact hash-checked script.
        # Verify *every* original pin against the qualified old input before
        # adapting any pin; no acceptance of arbitrary changed source.
        import runpy
        original_path=a.work/'original_m360_format_bound_1953.py'
        original_path.write_text(s)
        sys.path.insert(0,str(a.work))
        prior=runpy.run_path(str(original_path))
        source_table=prior['SOURCE']
        new_source_table=dict(source_table)
        assert isinstance(source_table,dict) and source_table
        print('ORIGINAL_SOURCE_TABLE',json.dumps(source_table,sort_keys=True),flush=True)
        for name,h in source_table.items():
            vals=[]
            with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
                for b in BOARDS:
                    n=b+'/build/sketch/'+name
                    x=sha(old.read(n).split(b'\n',1)[1])
                    y=sha(new.read(n).split(b'\n',1)[1])
                    vals.append((b,x,y))
            print('SOURCE_PIN',name,h,vals,flush=True)
            assert all(x==h for b,x,y in vals),('old source pin mismatch',name,h,vals)
            assert len({y for b,x,y in vals})==1,(name,vals)
            y=vals[0][2]
            if y!=h:
                assert name in CHANGES,('unexpected source change',name)
                new_source_table[name]=y
        print('VERIFIED_NEW_SOURCE_TABLE',json.dumps(new_source_table,sort_keys=True),flush=True)
    for x,y in substitutions:s=s.replace(x,y)
    path=a.work/('rebound_'+original.removesuffix('.xz'));path.write_text(s)
    print('REBOUND_SCRIPT',a.mode,sha(path.read_bytes()),json.dumps(counts),flush=True)
    if a.mode=='m360':
        # SOURCE is imported/constructed, not a literal in the proof text.
        # Rebind only the verified source-pin table in the actual main
        # function namespace. All original checks execute unchanged.
        rebound=runpy.run_path(str(path))
        entry=rebound['main']
        assert entry.__globals__['SOURCE']==source_table
        entry.__globals__['SOURCE']=new_source_table
        sys.argv=[str(path),*map(str,args)]
        entry()
    else:
        subprocess.run([sys.executable,str(path),*map(str,args)],check=True)
    old=json.loads(checked(src/reference,reference_hash,True))
    new=json.loads(a.out.read_bytes())
    assert new['tested_sha']==NEW and new['archive_sha256']==NEWZIP and not new['releaseProof']
    for b in BOARDS:
        n,o=new['boards'][b],old['boards'][b]
        if a.mode=='preview':
            assert new['source_sha256']==old['source_sha256'] and new['dp_independent_cases']==50
            assert n['classify_by_length']==o['classify_by_length']
            for k in ('0','95'):
                for fld in ('snapshot_bytes','partial_bytes','classify_aggregate_upper','size_own_upper','size_calls_upper','pending_upper','service_own_upper'):
                    assert n['profiles'][k][fld]==o['profiles'][k][fld],(b,k,fld)
            assert n['finite_checks']['direct_classify_cases']==237 and n['finite_checks']['ring_cases']==18
            print('PREVIEW',b,[n['profiles'][k]['service_own_upper'] for k in ('0','95')],flush=True)
        else:
            assert new['stationary_sha256']==NEWST
            assert n['report_bound']==o['report_bound']
            assert n['profiles']==o['profiles']
            assert [{k:v for k,v in x.items() if k!='pcs'} for x in n['rows']]==[{k:v for k,v in x.items() if k!='pcs'} for x in o['rows']]
            print('FORMAT',b,len(n['rows']),max(x['generic_bytes'] for x in n['rows']),max(x['nonpoll_upper'] for x in n['rows']),flush=True)
if __name__=='__main__':main()
