"""Re-run the same 64 offsets of two pauses in mixed X44 Solo jobs."""
from pathlib import Path
import sys
from unittest.mock import patch
from solo_drain_host import activated,solo
from solo_tiers_phases import blocks,CASES,trial


def run(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    chosen=tuple(k for k in CASES if k[0] in (31,32,33,40,64,80,128,255))
    assert len(chosen)==1024 and len(CASES)==6272
    with patch.object(blocks,'WIDTHS',()),patch.object(blocks,'CASES',CASES):
        ref=blocks.probe(root,'reference')[0]
        print('REFERENCE',len(ref),flush=True)
        for policy,group in (('window',chosen),('latch',CASES)):
            with activated(root,policy) as changed,patch.object(blocks,'CASES',group):
                candidate=blocks.probe(changed,'reference')[0]
            assert all(ref[k][:3]==candidate[k][:3] for k in group)
            if policy=='latch':
                assert ref==candidate
            else:
                point=(32,150000,30)
                assert ref[point][3:6]==(28,1,4) and candidate[point][3:6]==(30,1,5)
            for ms in (150,275):
                subset=[k for k in group if k[1]==ms*1000]
                score=trial.score(subset,ref,candidate)
                if policy=='window':
                    assert score=={150:((3,7),(0,1),(2,1),(3,0),(16,18)),
                                   275:((0,0),(0,0),(0,0),(3,15),(15,28))}[ms]
                print(policy,ms,len(subset),sum(ref[k]!=candidate[k] for k in subset),score,flush=True)
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
