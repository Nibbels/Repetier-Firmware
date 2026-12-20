"""Count named NUL-terminated near-flash ASCII strings at distinct addresses.

Pass canonical ZIP, tested commit and ZIP SHA-256, optionally twice for
the shared-text comparison. The count excludes unlabelled data, compound
strings and non-ASCII panel glyphs. It does not measure instruction costs.
"""
from pathlib import Path
import collections
import json
import sys
from hashlib import sha256
from zipfile import ZipFile

TEXTS = {
    b'Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.':1,
    b'profile unavailable. Select a valid profile or scan a new mesh.':1,
    b'Z-offset edit rejected':3,
    b'Z-Offset-Scan':3,
    b'Relax or wait':1,
    b'Checking DMS':1,
    b'G92: invalid position':1,
}
def load_hex(data):
    high=0
    image={}
    for line in data.decode().splitlines():
        assert line.startswith(':')
        r=bytes.fromhex(line[1:])
        assert not sum(r)%256 and len(r)==5+r[0]
        addr,kind=int.from_bytes(r[1:3],'big'),r[3]
        if kind==0:
            for i,x in enumerate(r[4:-1]):
                assert high+addr+i not in image
                image[high+addr+i]=x
        elif kind in (2,4):high=int.from_bytes(r[4:-1],'big')<<(16 if kind==4 else 4)
        else: assert kind in (1,3,5)
    return image

def inspect(z, board, target):
    hexdata=z.read(f'{board}/build/Repetier.ino.hex')
    assert sha256(hexdata).hexdigest()==target['image_sha256']['Repetier.ino.hex']
    image=load_hex(hexdata)
    texts=collections.defaultdict(dict)
    for line in z.read(f'{board}/symbols.txt').decode().splitlines():
        row=line.split(maxsplit=3)
        if len(row)!=4 or row[2] not in ('T','t'):continue
        start,size=[int(v,16) for v in row[:2]]
        if start>=65536 or size<2:continue
        buf=bytes(image[i] for i in range(start,start+size))
        if buf[-1]!=0 or not all(v in (9,10,13) or 32<=v<127 for v in buf[:-1]):continue
        assert start+size<=65536
        texts[buf[:-1]][start]=row[3]
    assert set(TEXTS)<=set(texts)
    counts=collections.Counter({k:len(v) for k,v in texts.items()})
    dup=[(1+len(k))*(v-1) for k,v in counts.items() if v>1]
    print(board,target['flash_bytes'],target['global_sram_bytes'],'copies',[counts[k] for k in TEXTS],'duplicates',len(dup),sum(dup))
    return counts

def read(path,sha,digest):
    assert sha256(Path(path).read_bytes()).hexdigest()==digest
    with ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        a=json.loads(z.read('summary.json'))
        assert a['sha']==sha and not a['failures'] and len(a['targets'])==4
        return {k:inspect(z,k,v) for k,v in a['targets'].items()}

if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,7):
        raise SystemExit('Pass canonical ZIP, commit, SHA-256 and optionally another triple')
    old=read(*sys.argv[1:4])
    if len(sys.argv)==7:
        new=read(*sys.argv[4:])
        assert old.keys()==new.keys()
        for board,before in old.items():
            after=new[board]
            assert before.keys()==after.keys(),(board,before.keys()-after.keys(),after.keys()-before.keys())
            assert before-after==collections.Counter(TEXTS) and not after-before,(board,before-after,after-before)
        print('All distinct named strings retained. Removed copies including NUL',sum((len(k)+1)*n for k,n in TEXTS.items()))
