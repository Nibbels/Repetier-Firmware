"""Run the selected-image linked planner probes plus N56 pure Z at all depths."""
from pathlib import Path
import runpy
import sys

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    probe=Path(__file__).with_name('reloc_limits.py')
    sys.argv[0]=str(probe)
    h=runpy.run_path(str(probe))
    c=h['setup'](32,32)
    rates=[h['query'](c,2,154,5.0,depth) for depth in range(41)]
    assert rates==[6400]*41 and h['plateau'](c,6400)==2500
    print('Z154',len(rates),min(rates),max(rates),2500,'releaseProof=False')
