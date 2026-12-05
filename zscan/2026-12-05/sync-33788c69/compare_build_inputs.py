#!/usr/bin/env python3
"""Compare exact canonical artifacts without pretending a source diff proves ELF identity.

Each input is bound to the named expected commit, actual ELF/HEX member
hashes and the canonical A73 report. Only known temporary-directory names,
Arduino build timestamps and compile-database *list order* are normalized.
Generated linker scripts and every binary remain byte-exact comparisons.
"""
import argparse, hashlib, json, re, zipfile
from pathlib import Path

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
EXTENSIONS=('.c','.cpp','.h','.hpp','.ino','.S')
CONFIGS=('build/build.options.json','build/compile_commands.json','properties-with-linker.txt','avr-g++-version.txt')
EXACT=('avr6-recovery.x','build/Repetier.ino.elf','build/Repetier.ino.hex','build/Repetier.ino.with_bootloader.hex','build/Repetier.ino.eep','disassembly.txt','symbols.txt')

def sha(x):return hashlib.sha256(x).hexdigest()
def normalize(s):
    s=re.sub(r'/tmp/rfx000-p0-[A-Za-z0-9_]+','/tmp/<BUILD>',s)
    return re.sub(r'^extra\.time\.(local|utc)=\d+$',r'extra.time.\1=<BUILD_TIME>',s,flags=re.M)
def normalized(name,data):
    text=normalize(data.decode())
    if name.endswith('compile_commands.json'):
        units=json.loads(text)
        assert len({u['file'] for u in units})==len(units)
        return sorted(units,key=lambda u:u['file'])
    return text

def validate(z,expected):
    s=json.loads(z.read('summary.json'));q=json.loads(z.read('a73-linked.json'))
    assert s['sha']==q['merge']==expected and not s['failures'] and set(s['targets'])==set(BOARDS)
    for board in BOARDS:
        t=s['targets'][board];a=q['boards'][board]
        for p,want in [('build/Repetier.ino.elf',t['elf_sha256']),('build/Repetier.ino.hex',t['image_sha256']['Repetier.ino.hex'])]:
            assert sha(z.read(board+'/'+p))==want==a['hashes'][p],(board,p)
        assert sha(z.read(board+'/disassembly.txt'))==a['hashes']['disassembly.txt']
    return s

def compare(a,b):
    rows={}
    for board in BOARDS:
        prefix=board+'/build/sketch/'
        def sources(z):return {n[len(prefix):]:sha(z.read(n)) for n in z.namelist() if n.startswith(prefix) and n.endswith(EXTENSIONS)}
        x,y=sources(a),sources(b)
        row={'source_count':[len(x),len(y)],'added':sorted(y.keys()-x.keys()),'removed':sorted(x.keys()-y.keys()),'changed':sorted(k for k in x.keys()&y.keys() if x[k]!=y[k]),'source_manifest_sha256':[sha(json.dumps(m,sort_keys=True,separators=(',',':')).encode()) for m in (x,y)],'config':{},'byte_exact':{}}
        for n in CONFIGS:
            u,v=[z.read(board+'/'+n) for z in (a,b)]
            row['config'][n]={'raw_equal':u==v,'normalized_equal':normalized(n,u)==normalized(n,v),'sha256':[sha(u),sha(v)]}
            if n.endswith('compile_commands.json'):row['config'][n]['units']=len(normalized(n,v))
        for n in EXACT:
            u,v=[z.read(board+'/'+n) for z in (a,b)]
            row['byte_exact'][n]={'equal':u==v,'sha256':[sha(u),sha(v)]}
        rows[board]=row
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('left',type=Path);p.add_argument('left_sha');p.add_argument('right',type=Path);p.add_argument('right_sha');p.add_argument('out',type=Path);p.add_argument('--require-identical-production-build',action='store_true');args=p.parse_args()
    with zipfile.ZipFile(args.left) as a,zipfile.ZipFile(args.right) as b:
        validate(a,args.left_sha);validate(b,args.right_sha);rows=compare(a,b)
    result={'left_sha':args.left_sha,'right_sha':args.right_sha,'archive_sha256':[sha(f.read_bytes()) for f in (args.left,args.right)],'boards':rows,'releaseProof':False}
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    for board,row in rows.items():
        print(board,row['source_count'],row['changed'],row['config']['build/compile_commands.json']['units'],{k:v['normalized_equal'] for k,v in row['config'].items()},'ELF equal',row['byte_exact']['build/Repetier.ino.elf']['equal'])
        if args.require_identical_production_build:
            assert not (row['added'] or row['removed'] or row['changed']) and all(v['normalized_equal'] for v in row['config'].values()) and all(v['equal'] for v in row['byte_exact'].values()),(board,'requires fresh linked qualification')
if __name__=='__main__':main()
