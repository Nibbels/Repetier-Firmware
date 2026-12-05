#!/usr/bin/env python3
"""Verify exact Canonical #1939 prepared sources against the pinned Git manifest."""
import argparse,hashlib,json,zipfile
from pathlib import Path
PIN='f92f669bb8194ec1ef8c6edde355e3cec989eee9'
TREE='2028146ad51ed09c168a3e4a4c394c0505256ef7'
ARCHIVE='2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8'
MANIFEST='eb1052530ad1726a2d4d6103a01946b392c872c9'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
EXT=('.c','.cpp','.h','.hpp','.ino','.S')
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args();h=sha(a.archive.read_bytes());assert h==ARCHIVE;out={}
 with zipfile.ZipFile(a.archive) as z:
  s=json.loads(z.read('summary.json'));q=json.loads(z.read('a73-linked.json'));assert s['sha']==q['merge']==PIN and not s['failures'] and set(s['targets'])==set(BOARDS)
  for board in BOARDS:
   prefix=board+'/build/sketch/';rows=[]
   for n in z.namelist():
    if not n.startswith(prefix) or not n.endswith(EXT):continue
    name=n[len(prefix):];data=z.read(n)
    if name=='Repetier.ino.cpp':
     first,line,data=data.split(b'\n',2);assert first==b'#include <Arduino.h>' and line.startswith(b'#line 1 "') and line.endswith(b'/Repetier/Repetier.ino"') and data.endswith(b'\n\n');name='Repetier.ino';data=data[:-1]
    else:
     line,data=data.split(b'\n',1);assert line.startswith(b'#line 1 "') and line.endswith(('/Repetier/'+name+'"').encode())
    rows.append(name+' '+blob(data)+'\n')
   actual=hashlib.sha1(''.join(sorted(rows)).encode()).hexdigest();assert actual==MANIFEST and len(rows)==174;out[board]={'count':len(rows),'manifest_sha1':actual};print(board,actual)
 a.out.write_text(json.dumps({'tested_sha':PIN,'archive_sha256':h,'source_tree':TREE,'expected_manifest_sha1':MANIFEST,'boards':out,'releaseProof':False},indent=2)+'\n')
if __name__=='__main__':main()
