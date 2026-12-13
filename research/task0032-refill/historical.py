"""Re-run the unchanged historical controls apart from the new comparison."""
import csv
import io
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from policies import ROOT
from replay import REF


def main():
    # Separate temporary index for the historical experiment's Git checks.
    # No branch, check-out in the source directory or old code in the new build.
    common=sp.check_output(['git','rev-parse','--absolute-git-dir'],cwd=ROOT,text=True).strip()
    with tempfile.TemporaryDirectory() as work:
        out=Path(work)/'past'
        out.mkdir()
        env=dict(os.environ,GIT_DIR=common,GIT_WORK_TREE=str(out),GIT_INDEX_FILE=str(out.parent/'historical-index'))
        sp.run(['git','read-tree',REF],cwd=out,env=env,check=True)
        sp.run(['git','checkout-index','--all'],cwd=out,env=env,check=True)
        for policy,checks in [('stock',(4974889,14069583)),('gentle',(3309130,8571085)),
                              ('precise',(3354630,8624768))]:
            data=sp.check_output([sys.executable,'-B','research/task0044-lookahead/diagonal_refill.py',
                                  policy,'--case-id','12','--prefix-range','95','273'],
                                 text=True,cwd=out,env=env)
            rows=list(csv.DictReader(io.StringIO(data)))
            assert len(rows)==179
            for n,row,ticks in zip((95,273),(rows[0],rows[-1]),checks):
                assert int(row['commands'])==n and int(row['ticks'])==ticks
                low,high=int(row['xy8_min']),int(row['xy8_max'])
                print(policy,n,ticks,100*(high-low)/(high+low),row['reverse'],row['net'])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main()
