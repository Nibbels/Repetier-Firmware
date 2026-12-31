"""Negative controls on the two recorded F5880 tails. No additional emulation."""
import json
from pathlib import Path
import sys
from joint import solo_scope_check as probe


def exercise(folder):
    limits=probe.tail.bounds()
    for name in probe.PROFILES:
        d=json.loads((folder/(name+'.json')).read_bytes())
        result=probe.check(d,name,limits[name])
        start,cut,_,_=case=probe.tail.CASES[name]
        if name=='long':
            gaps=result['gaps'][::-1]
            # At d=5 a deduction of just 19 clocks still fails the old test.
            assert min(probe.tail.infer([g-20 for g in gaps],case))==limits[name]['minimum']
            try:
                probe.tail.infer([g-19 for g in gaps],case)
            except ValueError:
                pass
            else:
                raise AssertionError('Insufficient port evidence accepted')
        drain=next(row for row in d['waits'] if row[1]==probe.watch.DRAIN)
        for row,col,altered in (
                (d['updates'][-2-cut],1,limits[name]['minimum']-1),
                (d['updates'][-1-start],2,0),
                (d['lead'][-1],1,1),
                (d['lead'][-2],0,d['lead'][-1][0]),
                (d['extruder'][-2],1,1),
                (drain,0,d['lead'][-1][0]-1),
                (d['states'][-1],'e',1)):
            old=row[col]
            assert old!=altered
            row[col]=altered
            try:
                probe.check(d,name,limits[name])
            except AssertionError:
                pass
            else:
                raise AssertionError((name,col,old,altered))
            finally:
                row[col]=old


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply directory with long.json and mixed.json and enable assertions')
    exercise(Path(sys.argv[1]))
    print('2 runs, 14 mutations and one timing boundary passed')
