"""Task0032 supplemental current-image comparison against the archived #2954 reference.
Pass #2954 firmware ZIP followed by the candidate firmware ZIP, revision and SHA256.
"""
from pathlib import Path
import json
from zipfile import ZipFile
from collections import Counter
from hashlib import sha256
from bisect import bisect_right
import os
import sys
import h3_control as ctl
import h3_identity as identity
from system_register_sites import register_site


PRIOR = 'b576c50070afc874728677cc15e256d8b070b794abe768e4e481d0b3b5c04f8b'
FLOW = '87904722df2c04e144d74ba6f6763c16da79df934bdfcc7cfa375a038524e855'
ELF = {
    "RF1000": "cb89ab98005a640dd4d8d9ce4453a6b67d2af5572bd303b5fc32364823b6cfe3",
    "RF2000": "a26112be286d934242459657791721ec9109398a82efc7b2e632e4413cea774e",
    "RF2000v2": "13fb91cf5e02b2982e87ddc58eb628227c7f4faa585c30f5204004ff76c81708",
    "RF2000-X44": "8bbb55ed6b1e0de7de58c66327dcf148246fd87b327bb3be8fcc40c6950b9e5f"
}


def sources(z,board):
    prefix=board+'/build/sketch/'
    return {f[len(prefix):]:z.read(f) for f in z.namelist()
            if f.startswith(prefix) and f.endswith(('.cpp','.h','.c','.ino','.hpp','.S'))}


def scan(z, board, prior, clones=None):
    row=json.loads(z.read('a73-linked.json'))['boards'][board]
    def read(name):return z.read(board+'/'+name)
    exe=read('build/Repetier.ino.elf')
    img=ctl.CRT['elf_text'](exe)
    ins,tables,labels=ctl.FG.decode_linked(read('disassembly.txt').decode(),board,img)
    code,out,special=ctl.controls(img,ins,tables,labels)
    keys=sorted(labels)
    writes={tuple(site) for entry in [row['foregroundMask'],*row['interrupts'].values()]
            for site in entry['explicitSystemRegisterSites']
            if site[2] in ('sts','out','sbi','cbi') and site[1]!='SREG'}
    direct=set()
    shapes=Counter()
    # Retain exact symbol signatures and offsets. These two private
    # clone numbers are the only owner name changes in the four pairs.
    owners={}
    if clones is None:
        clones={'RF1000':(1196,1203)}
    if not prior and board in clones:
        first,second=clones[board]
        for name,old,new in [('cutMachineOutputsForReset',first,second),('failHeaterLease',first+1,second+1)]:
            label='(anonymous namespace)::'+name+'() [clone .lto_priv.%d]'
            assert list(labels.values()).count(label%new)==1 and label%old not in labels.values()
            owners[label%new]=label%old
    for pc in sorted(code):
        size,op,args=ins[pc]
        if op not in ('sts','out','sbi','cbi'):continue
        site=register_site(pc,op,args)
        if not site or site[1]=='SREG':continue
        direct.add(site)
        start=keys[bisect_right(keys,pc)-1]
        assert start<=pc
        owner=owners.get(labels[start],labels[start])
        shapes[owner,pc-start,*site[1:],img[pc:pc+size].hex(),site in writes]+=1
    assert len(direct)==len(shapes)==117 and len(writes)==115 and writes<direct
    assert set(owners.values()) <= {site[0] for site in shapes}
    if prior:
        identity.verify(z,board,row,exe,writes,ins,code,ctl.reject)
    source=identity.CTX['owner_fingerprint'](z,board+'/')
    assert source==row['sourceOwnershipFingerprint']
    if not prior:
        report=row['reviewedImageOwnership']
        assert sha256(exe).hexdigest()==row['hashes']['build/Repetier.ino.elf']==ELF[board]
        assert source==FLOW==report['sourceFingerprint']
        assert identity.digest(writes)==report['writeSiteSha256']
        assert report['peripheralWriteSites']==len(writes)
        assert not report['reviewedImageMatched'] and not report['softwareReleaseDecision']
        print(board, 'runtime and all direct SHA256',identity.digest(writes),identity.digest(direct))
    return shapes


def check(a,b):
    # A direct write may move with its containing symbol. Never match
    # by count only. This is the named non-SREG set of register_site,
    # not a proof of all stores through pointers.
    assert a==b


def main(base,candidate,merge,digest):
    assert sha256(base.read_bytes()).hexdigest()==PRIOR
    assert sha256(candidate.read_bytes()).hexdigest()==digest
    with ZipFile(base) as old, ZipFile(candidate) as new:
        for z in (old,new):
            assert len(z.namelist())==len(set(z.namelist()))
        a=json.loads(new.read('a73-linked.json'))
        t=json.loads(new.read('summary.json'))
        assert a['merge']==t['sha']==merge and not a['archiveFailures'] and not t['failures']
        assert set(a['boards'])==set(t['targets'])==set(ctl.BOARDS)
        for group in ('REVOKE','CLOCKS','TIMER01','PORTS'):
            os.environ['H3_'+group]='1'
        ctl.SWITCH['self_test']()
        for board in ctl.BOARDS:
            u,v=sources(old,board),sources(new,board)
            assert len(u)==200 and u.keys()==v.keys()
            assert [k for k in u if u[k]!=v[k]]==['MotionPlanner.cpp']
            ctl.check_board(new,board,a['boards'][board],t['targets'][board])
            before=scan(old,board,True)
            after=scan(new,board,False)
            check(before,after)
            site=next(k for k in after if k[-1])
            for i,wrong in enumerate(('unknown',site[1]+2,'other','mov','0000',False)):
                changed=after.copy()
                del changed[site]
                changed[site[:i]+(wrong,)+site[i+1:]]=1
                ctl.reject(check,before,changed)
            print(board,'one changed source, 117 writes matched after relocation, 6 controls, releaseProof=false')


if __name__=='__main__':
    if not __debug__: raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
