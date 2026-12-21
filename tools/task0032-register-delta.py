"""Compare explicit register operations on the #2978 and #2979 canonical images.

Pass both ZIPs in that order. Read the A73 application and IRQ inventories
and verify their disassembly and ELF digests. Compare each instruction's
bytes and position inside its disassembly label, ignoring absolute link
addresses. This is a site inventory. It cannot prove the value written,
execution order, reachability outside the reviewed paths, indirect target
ownership, EIND, GPIO timing or interrupt latency.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


ARCHIVES=(
    ('b9b56d1bb39769059271a2687595ed6d6f4129e4454e14165d7efee6276c4c58','eaace79abba59dc0281380fc203ca679cde49797'),
    ('603e8777ccf658782f001115544146e39b1a86b62dc7db5257ced113befa94e8','59885aba669f4b4db54c445fd3282ee34936eda3'),
)


def collect(path,expected):
    digest,commit=expected
    assert sha256(path.read_bytes()).hexdigest()==digest
    with ZipFile(path) as z:
        a=json.loads(z.read('a73-linked.json'))
        assert a['merge']==commit and not a['releaseProof'] and not a['archiveFailures']
        assert set(a['boards'])=={'RF1000','RF2000','RF2000v2','RF2000-X44'}
        return {name:inventory(z,name,row) for name,row in a['boards'].items()}


def inventory(z,name,row):
    for suffix in ('build/Repetier.ino.elf','disassembly.txt'):
        data=z.read(name+'/'+suffix)
        assert sha256(data).hexdigest()==row['hashes'][suffix]
    reached={}
    for graph in [row['foregroundMask'],*row['interrupts'].values()]:
        for address,register,op in graph['explicitSystemRegisterSites']:
            pc=int(address,16)
            assert reached.setdefault(pc,(register,op))==(register,op)
    result=Counter()
    for line in data.decode().splitlines():
        label=re.fullmatch(r'([a-f0-9]+) <(.*)>:',line)
        if label:
            origin=int(label[1],16)
            owner=label[2]
            continue
        instruction=re.match(r'\s*([a-f0-9]+):\t([a-f0-9 ]+)\t(\w+)',line)
        if instruction:
            pc=int(instruction[1],16)
            if pc in reached:
                reg,op=reached.pop(pc)
                assert instruction[3]==op and pc>=origin
                result[owner,pc-origin,reg,op,bytes.fromhex(instruction[2]).hex()]+=1
    assert result and not reached,len(reached)
    return result


def direct(sites):
    return Counter({k:v for k,v in sites.items()
                    if k[2]!='SREG' and k[3] in ('sbi','cbi','out','sts')})


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    a,b=[collect(Path(path),expected) for path,expected in zip(sys.argv[1:],ARCHIVES)]
    for board,left in a.items():
        right=b[board]
        assert direct(left).total()==direct(right).total()==115
        assert left==right,(board,left-right,right-left)
        print(board,left.total(),'explicit register sites including',
              direct(left).total(),'writes outside SREG, releaseProof=False')
