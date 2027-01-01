"""Fresh X44 replays for the ECMP change, using each original ZIP independently."""
import json
import sys
from . import drain, drain_gate, drain_rounds, pressure, restart, restart_tail, hop, v1_flow
from .revised import load


def test(img, source):
    drain_counts = dict(drain.run(img))
    cost = drain_gate.admission(img)
    two = drain_rounds.check(img)
    assert cost==192 and two['cycles']['0x9e20']+two['cycles']['0x9df2']>2688
    print('M400',drain_counts,two,flush=True)
    no_base = pressure.run(img,source)
    active = restart.evaluate(img,source)
    print('first demand',no_base,active,flush=True)
    terminal = restart_tail.check(img,source)
    flow = v1_flow.test(img,source)
    print('terminal',terminal,'changed flow',flow,flush=True)
    lifted = hop.test(img,source)
    print('reprimes',lifted,flush=True)
    return dict(wait=drain_counts, admission=cost, pumps=two, lead=no_base, restart=active,
                terminal=terminal, geometry=flow, lifted=lifted)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Use -m parallel.b.revised_check SOURCE 3001.zip 1437.zip with assertions')
    source, a, n = sys.argv[1:]
    result = test(load(a,3001),source)
    assert test(load(n,1437),source)==result
    print(json.dumps(result,sort_keys=True))
