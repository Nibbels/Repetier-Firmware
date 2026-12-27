"""Measure the reserve at the late pause and distinguish a drain from a shallow ring."""
from pathlib import Path
import sys
from solo_rise_host import command, sample, solo, RAMPS


def main(root,archive):
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    keys=[]
    jobs=[]
    for ramp in RAMPS:
        for index,delay in ((4000,50000),(3200,150000)):
            for gap in (1000,delay):
                work=command(ramp,extrude=True).split()
                offset=14+5*(index-2)
                assert work[offset]=='1000'
                work[offset]=str(gap)
                jobs.append(' '.join(work)+'\n')
                keys.append((ramp,index,gap))
    for mode in (False,True):
        values=sample(root,jobs,mode)
        for i,((ramp,n,gap),(rows,totals)) in enumerate(zip(keys,values,strict=True)):
            assert len(rows)==5000 and totals[:2]==(20000,2297)
            if gap>1000:
                prior,before=values[i-1]
                assert prior[:n-1]==rows[:n-1]
                if n==4000:
                    assert rows[n-1][3]==(1 if mode else 18)
                    if mode:
                        assert [m[3] for m in rows[n-1:n+4]]==[1,2,2,3,4]
                        assert [m[2] for m in rows[n-1:n+4]]==[171,256,256,339,421]
                else:
                    assert rows[n-1][3]==(4 if mode else 17+(ramp==73300))
                print('delta',tuple(b-a for a,b in zip(before[2:],totals[2:])))
            print(mode,ramp,n,gap,'last prior',rows[n-2], 'depth before publication',
                  [r[3] for r in rows[n-1:n+4]],'rates',[r[2] for r in rows[n-1:n+4]])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 and 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
