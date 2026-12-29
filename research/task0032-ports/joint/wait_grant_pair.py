"""X44 #2995, #1431, #3000, #1436. Execute all four linked heater replays."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_trace as g
import solo_auto_inventory as inventory
import solo_math_pair as pair

base = g.base
ORDER = (2995,1431,3000,1436)
CURRENT = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
DATE, = [k for k,v in inventory.ARCHIVES.items() if v==CURRENT]
REPORT = 'e973ad974123ac3cda02f198a6e90de5e277274ffc6cea791d3f47c70de3de0c'


def bind(paths):
    assert len(paths)==len(ORDER)
    for path,pin in zip(paths,inventory.DURABLE+DATE,strict=True):
        base.verify(path,pin)
    for old,new in zip(paths[:2],paths[2:],strict=True):
        inventory.compare(old,new)


def read(path,index,ref):
    members = [dict(zip(('build/Repetier.ino.elf','build/Repetier.ino.hex'),pins,strict=True))
               for pins in [(base.image.ELF,base.image.HEX),*inventory.IMAGES]]
    members.insert(1,pair.NATIVE)
    with ZipFile(path) as z:
        info = json.loads(z.read('summary.json'))
        assert info['sha']==(base.image.COMMIT if index<2 else CURRENT) and not info['failures']
        for filename,digest in members[index].items():
            assert sha256(z.read(base.image.BOARD+'/'+filename)).hexdigest()==digest
    img = base.cold_boot.linked.Image(path,base.image.BOARD)
    assert img.initial==ref.initial and img.symbols==ref.symbols
    return img


class Instructions(dict):
    def __init__(self,img,ref):
        super().__init__(img.code)
        self.image,self.reference,self.used = img,ref,set()

    def __getitem__(self,pc):
        row = super().__getitem__(pc)
        if pc not in self.used:
            assert row[:3]==self.reference.code[pc][:3]
            end = pc+row[0]
            assert self.image.flash[pc:end]==self.reference.flash[pc:end]
            self.used.add(pc)
        return row


def execute(root,original,index,path,evaluate):
    ref,arduino,_,irq,edge = g.tx.inputs(root,original)
    img = read(path,index,arduino)
    ins = {p:(n,op,','.join(args)+' ; '+c) for p,(n,op,args,c) in img.code.items()}
    assert g.tx.zmove_wait.vector(ins,irq)==list(base.GAPS)
    img.code = Instructions(img,arduino)
    result = evaluate(root,(ref,img,ins,irq,edge))
    return result,sorted(img.code.used)


def compare(rows):
    assert len(rows)==len(ORDER)
    first,pcs = rows[0]
    assert all(r==(first,pcs) for r in rows)
    assert pcs==sorted(set(pcs)) and {0xe438,0xec26,0x29f80}.issubset(pcs)
    raw = (json.dumps(first,sort_keys=True)+'\n').encode()
    assert sha256(raw).hexdigest()==REPORT
    return dict(builds=list(ORDER),distinctFetchedAddresses=len(pcs),report=REPORT,
                perImage=first,runHistory=False,physicalAcceptance=False,releaseProof=False)


def collect(root,*paths,jobs=4,evaluate=g.evaluate):
    if not __debug__ or not 1<=jobs<=4:
        raise ValueError('Active assertions and one to four workers required')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    bind(paths)
    args = [(root,paths[0],i,path,evaluate) for i,path in enumerate(paths)]
    if jobs==1:
        rows = [execute(*arg) for arg in args]
    else:
        with ProcessPoolExecutor(jobs) as pool:
            futures = [pool.submit(execute,*arg) for arg in args]
            rows = [future.result() for future in futures]
    bind(paths)
    return rows


def check(root,*paths,jobs=4):
    return compare(collect(root,*paths,jobs=jobs))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
