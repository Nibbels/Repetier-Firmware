"""Standalone counterchecks for the M116 branch exclusions, Arduino #2995."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_marker as marker


def controls(ins,irq,g,r,c):
    # Reopen one of the six serial-service guards at a time. The
    # receiver must be reachable exactly through the listed entry.
    routes = {
        0x9e28:(0x9e2c,{0x9e46}), 0x9e40:(0x9e42,{0x9e46}), 0x9e44:(0x9e4a,{0x9e46}),
        0x9ee8:(0x9eea,{0x9f3a}), 0x9f20:(0x9f46,{0x9f3a}), 0x32a9a:(0x32aa4,{0x32acc,0x32ad6})}
    for skip in [None,*routes]:
        rules = {p:{q} for p,(q,_) in routes.items() if p!=skip}
        seen = marker.fault.ticket.reachable((None,g|rules,r,c),marker.PUMP,set())
        assert (marker.MARK in seen)==(skip is not None)
        assert seen&r[0x1037c]==(routes[skip][1] if skip else set())
    # Each control restores at least one local exit if the owner
    # lifetime, release or the successful publication is not checked.
    tests = [
        (0x3778e,{0x37da0},{}),
        (0x2819a,{0x27db0,0x28082},{}),
        (0x27d5a,{0x27db0,0x28082},{}),
        (0x27b40,{0x27b06},{}),
        (0x280f6,{0x2811e,0x2819a,0x27b06},{0x28194:0x28198}),
        (marker.MARK,{0x106be},{0x106ae:0x106b2})]
    for start,stops,gates in tests:
        marker.until(g,start,stops,gates)
        if gates:
            nodes = marker.local(g|{p:set() for p in stops},[start])
            assert any(not g[p] for p in nodes)
        else:
            for skip in stops:
                nodes = marker.local(g|{p:set() for p in stops-{skip}},[start])
                assert any(not g[p] for p in nodes)
    # Healthy and Fatal pass dispatchDeferred alone. Of the three
    # phases possible with a pending marker, only Fatal would pass.
    assert {v for v in range(5) if not v&0xfb}=={0,4}
    assert {v for v in (1,2,4) if not v&0xfb}=={4}
    assert {v for v in (1,2,4) if v!=4 and not v&0xfb}==set()
    assert 77+386+783+33==1279 and 78+386+783+33==1280
    return dict(reopenedServiceGuards=len(routes),exitGroups=len(tests),releaseProof=False)


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    with patch.object(marker.fault,'check_graph',controls):
        print(json.dumps(marker.fault.prepare(archive,root),sort_keys=True))
