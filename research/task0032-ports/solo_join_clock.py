"""Bisect sign changes on the exact X44 AVR path. Keep witnesses, never infer monotonicity."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_dual_cost_run import Price, dual, old, solo_route, PINS, TRACES, DELAY

# Left endpoint in units of one UART byte, and which transition changes.
CUTS=((-90,1),(-84,1),(-82,1),(-81,1),(-77,0),(-77,1),(-76,0),(-62,0))


def trial(src,delta):
    i,remainder=divmod(delta,640)
    active=None
    def move(q,t):
        nonlocal active
        active=q
        q.cash=[]
        actual(q,t)
    actual=old.move
    with patch.object(old,'move',move),patch.object(dual,'Follow',Price),patch.object(dual,'DELAY',DELAY+remainder):
        d=dual.extend(src,i)
    assert d['start']==src.pause_origin+DELAY+delta
    if not remainder:
        assert json.loads(json.dumps(d))==reference[i]
    end=[t for t,a,b,p in d['queue'] if a<b][1]
    assert active.cash[-1][0]>end
    rows={v:[r for r in calls if r[1]<end and r[-1]>src.cy] for v,calls in active.rows.items()}
    cost=dict(index=i,split=src.cy,rows=rows,foreground=active.cash)
    return d,cost


def search(read):
    results=[]
    for i,which in CUTS:
        left=640*i
        right=left+640
        first=read(left)[which]
        assert first!=read(right)[which]
        while right-left>1:
            mid=(left+right)//2
            if read(mid)[which]==first:
                left=mid
            else:
                right=mid
        assert first!=read(right)[which]
        results.append((i,which,left,right,first))
    return results


def grid(src,i):
    assert i==0
    known={}
    with (folder/'prices.jsonl').open('x') as out:
        def read(delta):
            if delta not in known:
                d,cost=trial(src,delta)
                gaps=d['b']-d['a'],d['slots'][-1]-d['slots'][-2]
                assert all(0<g<10000 or 48000<g<51000 for g in gaps)
                known[delta]=tuple(g<10000 for g in gaps)
                out.write(json.dumps([delta,d,cost],separators=(',',':'))+'\n')
                out.flush()
            return known[delta]
        read(0)
        pairs=search(read)
        print('PAIRS',pairs,len(known),flush=True)
        return pairs


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 stop275.json dual/grid.jsonl new-dir')
    *args,root,archive,control,previous,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    assert sha256(control.read_bytes()).hexdigest()==TRACES[DELAY]
    old.validate(root,archive)
    reference={r['index']:r for r in map(json.loads,previous.read_text().splitlines())}
    assert sorted(reference)==list(old.GRID)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)), \
         patch.object(old,'sample',grid),patch.object(old,'folder',folder,create=True), \
         patch.object(old,'GRID',(0,)),patch.object(dual,'control',control,create=True):
        solo_route.simulate(*args,root,'mesh',folder/'control.json',PINS,0x3B2EC,partial(old.Sweep,ms=500))
