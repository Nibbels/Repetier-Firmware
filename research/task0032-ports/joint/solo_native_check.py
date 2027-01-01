"""Cross-check Native #1436 raw histories, interrupt boundaries and CPU windows."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_admit_check as admission, solo_focus_cpu as timing
from joint.solo_window_pins import PINS as WINDOW


GRIDS={
    'ack':'965b7fdd088c1d68e88a4d5ac1f8c82eefcb1d318c1da0b30d585ec5360ac2d4',
    'aligned':'ad4fa0a2df144b9fbd4b0c9e20dacabf0562e80e0eb54f11f8b33153a0970757',
    'fault':'9a9e050cd04b02800e9bb368dfb21e9d74176af1a64e3b4dc493dcd5c10be8f1',
    'gap':'aa9854c2042e8bece7214bf83127f7cd0dbf5d1262f970ff59d6e4ef363aaf92',
    'pause':'dad956a02fae8592232e4294e211f4c647d181232083bfeaad5411ceabe949e3',
    'steady':'ed8406e86a5cf92974de170841b57c630172b400710d9d54d4e2cb833b467aef',
}


def first_after_wait(data,grid):
    """Any first byte from immediate reply to wait 1 through modeled reply to wait 2."""
    early,late=data['waits']
    lo,hi=early+640,late+1280
    before=max(t for u,t,_ in data['reads'] if u<lo)
    assert before<early and min(u for u,t,_ in data['reads'] if u>=lo)==hi
    drained,=[t for t,q,*_ in data['retired'][:-1] if not q]
    assert early<drained<late
    age=admission.upper(grid['rxIrq'],lo,hi)
    assert age<1280
    return dict(positions=hi-lo+1,ageBound=age,emptyAfterFirstLF=drained-early)


def check(root,dense=False):
    timing.cpu.controls()
    for name,pin in (timing.PINS|WINDOW).items():
        raw=(root/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        data=json.loads(raw)
        assert data['focus']==name
        observations=(root/(name+'.gaps')).read_bytes()
        assert sha256(observations).hexdigest()==GRIDS[name]
        grid=json.loads(observations)
        gaps=admission.check(data,grid)
        if name in WINDOW:
            gaps['reply']=first_after_wait(data,grid)
        stats=timing.analyze(data,dense)
        worst=stats['windows'][timing.PERIOD]
        assert (worst['at'],worst['free'])==(122082371,801)
        assert stats['overflowAck']<timing.PERIOD and stats['rx']<1280
        print(name,json.dumps(dict(timing=stats,opportunities=gaps),sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2 or sys.argv[2:] not in ([],['--dense']):
        raise SystemExit('Supply a completed solo_native_contours directory [--dense]')
    check(Path(sys.argv[1]),bool(sys.argv[2:]))
