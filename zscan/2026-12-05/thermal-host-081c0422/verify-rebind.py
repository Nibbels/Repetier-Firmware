#!/usr/bin/env python3
"""Check prepared source identity and numerical-only relocation equivalence."""
import argparse, hashlib, json, runpy, subprocess, sys, zipfile
from pathlib import Path
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
BASE='f92f669bb8194ec1ef8c6edde355e3cec989eee9'
TESTED='52a754978b347dd8d23abe1dd39bce51f685e37a'
TARGET='081c0422d16bba5119c3ca2b09a934d7e8b7cd8a'
TREE='b8581a0043d519085222e4a20aab85071284cc57'
PROD='10aeb310bf944fa61bea745984499ef5890b650a'
OLD_ZIP='2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8'
NEW_ZIP='1e303d945a27f127f1dfb940ce4c9bb70fd25f9a2d53379509368bbea98f2bbe'
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','evidence','old','new','out'):p.add_argument(name,type=Path)
    a=p.parse_args()
    def git(*args):return subprocess.check_output(['git','-C',str(a.repo),*args],text=True).strip()
    assert git('rev-parse','HEAD')==TARGET and git('rev-parse','HEAD^{tree}')==TREE and git('rev-parse','HEAD:Repetier')==PROD
    expected={}
    for line in git('ls-tree','-r','HEAD','Repetier').splitlines():
        meta,path=line.split('\t',1)
        if path.endswith(('.c','.cpp','.h','.hpp','.ino','.S')):
            expected[path.removeprefix('Repetier/')]=meta.split()[2]
    assert len(expected)==174
    assert sha(a.old.read_bytes())==OLD_ZIP and sha(a.new.read_bytes())==NEW_ZIP
    d=a.evidence/'zscan/2026-12-05/integrated-idle-adc-4059e4df'
    sys.path.insert(0,str(d))
    m=runpy.run_path(str(d/'fit_equivalence.py'))
    results={}
    with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
        s=json.loads(new.read('summary.json'))
        assert s['sha']==TESTED and not s['failures'] and set(s['targets'])==set(BOARDS)
        for board in BOARDS:
            prefix=board+'/build/sketch/'
            actual={}
            for n in new.namelist():
                if not n.startswith(prefix) or not n.endswith(('.c','.cpp','.h','.hpp','.ino','.S')):continue
                name=n[len(prefix):]; data=new.read(n)
                if name=='Repetier.ino.cpp':
                    first,line,data=data.split(b'\n',2)
                    assert first==b'#include <Arduino.h>' and line.endswith(b'/Repetier/Repetier.ino"') and data.endswith(b'\n\n')
                    name='Repetier.ino'; data=data[:-1]
                else:
                    line,data=data.split(b'\n',1)
                    assert line.startswith(b'#line 1 "') and line.endswith(('/Repetier/'+name+'"').encode())
                actual[name]=blob(data)
            assert actual==expected,(board, set(expected)^set(actual), [n for n in expected if actual.get(n)!=expected[n]])
            row={'prepared_count':len(actual),'prepared_git_match':True}
            try:
                eq=m['compare'](m['Image'](old,board,BASE),m['Image'](new,board,TESTED))
                assert eq['mapped_instruction_count']==2290
                row['fit_equivalence']=eq
            except AssertionError as e:
                row['fit_equivalence_failed']=repr(e)
            results[board]=row
            print(board,len(actual),'fit',row.get('fit_equivalence',{}).get('mapped_instruction_count'),row.get('fit_equivalence_failed'),flush=True)
    a.out.write_text(json.dumps({'tested_sha':TESTED,'integration_sha':TARGET,'production_tree':PROD,'old_archive':OLD_ZIP,'new_archive':NEW_ZIP,'boards':results,'releaseProof':False},indent=2)+'\n')
    assert all('fit_equivalence' in r for r in results.values()),'numerical equivalence not established'
if __name__=='__main__':main()
