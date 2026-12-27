"""Re-run the intact pair sweep and retain foreground PCs until both publications."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import solo_dual_join as dual
from solo_dual_join import old, solo_route, PINS, TRACES, GRID, DELAY


class Price(dual.Follow):
    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and not self.irq and len(self.commands)<=232:
            self.cash.append((self.cy,pc))
        return act


def sample(src,i):
    active=None
    def move(q,t):
        nonlocal active
        active=q
        q.cash=[]
        original(q,t)
    original=old.move
    with patch.object(old,'move',move), patch.object(dual,'Follow',Price):
        d=dual.extend(src,i)
    assert json.loads(json.dumps(d))==reference[i]
    end=[t for t,a,b,p in d['queue'] if a<b][1]
    cash=active.cash
    assert cash[-1][0]>end
    rows={v:[r for r in calls if r[1]<end and r[-1]>src.cy] for v,calls in active.rows.items()}
    return dict(index=i,split=src.cy,rows=rows,foreground=cash)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 stop275.json dual/grid.jsonl new-dir')
    *args,root,archive,control,grid,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    assert sha256(control.read_bytes()).hexdigest()==TRACES[DELAY]
    old.validate(root,archive)
    reference={r['index']:r for r in map(json.loads,grid.read_text().splitlines())}
    assert sorted(reference)==list(GRID) and len(grid.read_text().splitlines())==len(GRID)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)), \
         patch.object(old,'sample',sample), patch.object(old,'folder',folder,create=True), \
         patch.object(dual,'control',control,create=True):
        solo_route.simulate(*args,root,'mesh',folder/'control.json',PINS,0x3B2EC,partial(old.Sweep,ms=500))
