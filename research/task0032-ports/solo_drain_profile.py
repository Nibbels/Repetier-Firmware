"""One displaced host pause after at least 63 short commands."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
from solo_drain_host import activated,solo
from solo_tiers_phases import blocks,trial

PAUSES=(100,125,150,175,200,250,275,500)
CASES=tuple((d,d+500,ms*1000,i) for d,ms,i in product((4500,5000,5500),PAUSES,range(64,128)))


regular_path=blocks.path


def path(initial,regular,pause,index):
    words=regular_path(255,0,0).split()
    assert len(words)==1289
    for i in range(1,256):
        words[9+5*i]=str((initial if i<=16 else regular)+(pause if i==index else 0))
    return ' '.join(words)+'\n'


def run(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    with patch.object(blocks,'WIDTHS',()),patch.object(blocks,'CASES',CASES),patch.object(blocks,'path',path):
        ref=blocks.probe(root,'reference')[0]
        print('REFERENCE',len(ref),flush=True)
        with activated(root,'latch') as changed:
            candidate=blocks.probe(changed,'reference')[0]
    assert len(ref)==len(candidate)==1536
    assert all(ref[k][:3]==candidate[k][:3]==(14939,9295,1068) for k in CASES)
    expected={100:(0,0,0,0),125:(1,0,0,0),150:(19,0,5,0),175:(49,0,14,10),
              200:(23,0,9,12),250:(0,0,0,0),275:(0,0,0,0),500:(0,0,0,0)}
    for ms in PAUSES:
        subset=[k for k in CASES if k[2]==ms*1000]
        score=trial.score(subset,ref,candidate)
        assert len(subset)==192
        assert (score[0][0],*score[1],score[2][0])==expected[ms]
        print('latch',ms,len(subset),sum(ref[k]!=candidate[k] for k in subset),score,flush=True)
    key=(4500,5000,200000,66)
    assert ref[key][3:7]==(20,1,2,715338) and candidate[key][3:7]==(23,1,4,255338)
    print('EARLIER BRAKE',key,ref[key],candidate[key])
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
