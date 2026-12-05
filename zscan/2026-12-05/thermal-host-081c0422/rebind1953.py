#!/usr/bin/env python3
"""Reproduce the exact #1953 hotfix rebind using reviewed prior proof code.

Only the CMP gate gained a NOP. Shift root offsets at/after old CLI,
check the actual new gate bytes, charge all three possible lower IRQs.
No change to the inherited clean-validation or stationary premises.
"""
import argparse, hashlib, json, lzma, runpy, subprocess, sys, zipfile
from pathlib import Path
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
OLD='52a7fe0366c1f42452274caff6aae19ecb1bd30c'
NEW='acbca7e8a2a9438274995afefa1d8274ec37ad54'
TREE='7512d86748562234ac07e8eb643c5f322fee8bad'
OLD_ZIP='b89268a304df4586830d61df2f42d0079a662ad050a9ad79f59c13472c421418'
NEW_ZIP='154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0'
PATH_SHA='093a7c5a5bbf36d8466f81dfb9ec7cd1f1d6f0c016947aa7a08ca5938a1bd387'
WRAPPER_SHA='73d3906551951e2f3fd0f739ed7cf8968cf90eed5fd8793915116e8dc6df3fb6'
STATIONARY_SHA='6ddb56f21a138e53845e1cfc95107b58d28e72bde1c3c9074c23544fd15928fd'
REENTRY_SHA='a7f85df367852c67033096532987b48694edcb591dbc7f8f7c06861705c2c064'
REPORT_SHA='ac847f9108f5ffc28eff65341c39175338633e7b6de4774783c967de3f60087d'
OLD_HAL='d16b5420e3cb61842c044a407b5c46bd4939e3f5434bf0a9660c8f345ec62c40'
NEW_HAL='350a4971a164b886dd5f205d32eba317172cc2373a99d9b043c99c6e9b5926f6'
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def checked_write(path,s,h):
    data=s.encode()
    assert sha(data)==h,(path,sha(data),h)
    path.write_bytes(data)
def prepared(z,board):
    out={};prefix=board+'/build/sketch/'
    for n in z.namelist():
        if not n.startswith(prefix) or not n.endswith(('.c','.cpp','.h','.hpp','.ino','.S')):continue
        name=n[len(prefix):];data=z.read(n)
        if name=='Repetier.ino.cpp':
            first,line,data=data.split(b'\n',2)
            assert first==b'#include <Arduino.h>' and data.endswith(b'\n\n')
            name='Repetier.ino';data=data[:-1]
        else:
            line,data=data.split(b'\n',1)
        assert line.startswith(b'#line 1 "') and line.endswith(('/Repetier/'+name+'"').encode())
        assert name not in out
        out[name]=data
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('evidence','repo','recovered','old','new','out'):p.add_argument(key,type=Path)
    a=p.parse_args()
    assert sha(a.old.read_bytes())==OLD_ZIP and sha(a.new.read_bytes())==NEW_ZIP
    zscan=a.evidence/'zscan/2026-12-05'
    src=zscan/'thermal-host-081c0422'
    a.out.mkdir(parents=True,exist_ok=True)
    git=lambda *args:subprocess.check_output(['git','-C',str(a.repo),*args],text=True).strip()
    assert git('rev-parse','HEAD')==NEW and git('rev-parse','HEAD:Repetier')==TREE
    expected={}
    for line in git('ls-tree','-r','HEAD','Repetier').splitlines():
        meta,path=line.split('\t',1)
        if path.endswith(('.c','.cpp','.h','.hpp','.ino','.S')):
            expected[path.removeprefix('Repetier/')]=meta.split()[2]
    assert len(expected)==174
    equivalence=zscan/'integrated-idle-adc-4059e4df'
    sys.path.insert(0,str(equivalence))
    m=runpy.run_path(str(equivalence/'fit_equivalence.py'))
    rows={}
    with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
        for b in BOARDS:
            x,y=prepared(old,b),prepared(new,b)
            assert {k:blob(v) for k,v in y.items()}==expected
            assert x.keys()==y.keys() and [k for k in x if x[k]!=y[k]]==['HAL.cpp']
            assert sha(x['HAL.cpp'])==OLD_HAL and sha(y['HAL.cpp'])==NEW_HAL
            eq=m['compare'](m['Image'](old,b,OLD),m['Image'](new,b,NEW))
            assert eq['mapped_instruction_count']==2290
            rows[b]=dict(prepared_count=len(y),only_changed_prepared_source='HAL.cpp',fit_equivalence=eq)
    (a.out/'fit-source-rebind.json').write_text(json.dumps({'tested_sha':NEW,'source_tree':TREE,'boards':rows,'releaseProof':False},indent=2)+'\n')
    path=a.recovered/'transition/idle_carry_bound.py'
    s=path.read_text();assert sha(s.encode())=='c617c3d56c6e8ef1458f45648e219e0f44880001ca43256be7c226b9b65c1235'
    s=replace(s,'    CUTS={"__vector_17": COMMON+MODE_CUTS[mode],**HELPERS}', '''    # Exact #1953 vector layout: inserted third NOP at old CLI offset.
    shifted=lambda off: off+2 if off>=0x1e0 else off
    CUTS={"__vector_17": [(shifted(off),op,shifted(dst),why) for off,op,dst,why in COMMON+MODE_CUTS[mode]],**HELPERS}''')
    s=replace(s,"    sample = root + (0x2e4 if mode=='validation' else 0x226)\n    final = root + (0x2fc if mode=='validation' else 0x23e)","    sample = root + shifted(0x2e4 if mode=='validation' else 0x226)\n    final = root + shifted(0x2fc if mode=='validation' else 0x23e)")
    s=replace(s,"    def raw(pc): return inst[pc][0].hex()","    def raw(pc): return inst[pc][0].hex()\n    assert [raw(root+i) for i in range(0x1da,0x1e4,2)]==['7894','0000','0000','0000','f894']")
    checked_write(path,s,PATH_SHA)
    raw=lzma.decompress((src/'stationary_rebind.py.xz').read_bytes());assert sha(raw)=='6d945583aa68e5b14004bf9b6d43bafa0a7021636ea40c0bbdad04111a0ce99d'
    s=raw.decode()
    s=replace(s," '1949':('081c0422d16bba5119c3ca2b09a934d7e8b7cd8a','c09b8622088f30f593cb9e12136af735e3797262a965d3018c2ce8dbcc847dd0')}"," '1953':('acbca7e8a2a9438274995afefa1d8274ec37ad54','154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0')}")
    s=s.replace("PINS['1949'][0]","PINS['1953'][0]").replace('c617c3d56c6e8ef1458f45648e219e0f44880001ca43256be7c226b9b65c1235',PATH_SHA).replace('==[721,762,655]','==[721,762,656]').replace("own['carry']+2*other","own['carry']+3*other")
    s=s[:s.index('def main():')]+'''def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('new',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    result=run(a.new,'1953')
    a.out.write_text(json.dumps({'new':result,'scope':'Same reviewed healthy stationary and clean final-validation premises; three bounded nested IRQ admission opportunities in carry; no general moving-entry, thermal grant, hardware or release proof.','releaseProof':False},indent=2)+'\\n')
if __name__=='__main__':main()
'''
    wrapper=a.recovered/'stationary_rebind.py';checked_write(wrapper,s,WRAPPER_SHA)
    stationary=a.out/'stationary-rebind.json';subprocess.run([sys.executable,str(wrapper),str(a.new),str(stationary)],check=True)
    assert sha(stationary.read_bytes())==STATIONARY_SHA
    raw=lzma.decompress((src/'stationary_reentry_1951.py.xz').read_bytes());assert sha(raw)=='4343799541158e602170520ec8e12379f444ff9c504519e8715bf7a3381b9568'
    s=raw.decode().replace("PIN='"+OLD+"'","PIN='"+NEW+"'").replace("REF='081c0422d16bba5119c3ca2b09a934d7e8b7cd8a'","REF=PIN").replace("ZIP='"+OLD_ZIP+"'","ZIP='"+NEW_ZIP+"'").replace("REF_ZIP='c09b8622088f30f593cb9e12136af735e3797262a965d3018c2ce8dbcc847dd0'","REF_ZIP=ZIP").replace("REPORT='71cb0a52214b959e133001b411081eadfaa40ee15b2dbd219a3b49a86a9bfa16'","REPORT='"+STATIONARY_SHA+"'").replace(OLD_HAL,NEW_HAL)
    reentry=a.recovered/'stationary_reentry.py';checked_write(reentry,s,REENTRY_SHA)
    report=a.out/'stationary-reentry.json';subprocess.run([sys.executable,str(reentry),str(a.new),str(a.new),str(stationary),str(report)],check=True)
    assert sha(report.read_bytes())==REPORT_SHA
    print('EXACT_REBIND',NEW,STATIONARY_SHA,REPORT_SHA)
if __name__=='__main__':main()
