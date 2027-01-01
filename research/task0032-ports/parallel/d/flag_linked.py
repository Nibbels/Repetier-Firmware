"""Local W1C equivalence on both f37aed6b X44 images, separate from a boot trace."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from parallel.d import flag_pair as f, x_pair

FIRST=0x182a6


def run(root,arduino,native):
    commit,pins=x_pair.INPUTS['3006']
    image,base,timer=f.dependencies(root)
    f.rejection_controls(timer)
    _,old,_=f.witness()
    cases={(x,w) for x in range(256) for w in (0,1,254,255,2**32-1)}
    cases.update((old,w) for w in range(256))
    counts=[]
    for path,pin in zip((arduino,native),pins,strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong X44 archive')
        with ZipFile(path) as z:
            x_pair.verify(z,commit)
            code=x_pair.topo.code(z)
            addr=f.verify_slice(code,FIRST)
        img=image(path,x_pair.BOARD)
        assert f.verify_slice(img.flash,FIRST)==addr
        assert img.flash[FIRST-2:FIRST+104]==code[FIRST-2:FIRST+104]
        assert img.addr('Printer::extrusionOutput')+9==addr
        num=0
        with patch.multiple(f,FIRST=FIRST,WAIT=addr):
            for value,wait in sorted(cases):
                for sticky in (False,True):
                    args=base,timer,img,value,wait,sticky
                    assert f.replay(*args,'clear-wins')==f.replay(*args,'event-wins')
                    num+=1
        counts.append(num)
    assert counts==[3064,3064]
    return dict(sha=commit,first=hex(FIRST),field=hex(addr),pairs=counts,
                convergence=sorted({f.deadlines(w)[1] for _,w in cases}),
                conditional=True,runHistory=False,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
