"""Isolated handoff probe for the held reverse singleton in the late G1 case.

Fork only at the end of the warm trace. Keep RAM and peripheral state,
use a new ABI call frame under interrupt exclusion, and dispatch only
linked COMPA on the copied timer. Neither call is part of the observed
foreground. No automatic idle flush, concurrent timing or release claim.
"""
from copy import deepcopy

from nested_e_linked import NestedE, OUTPUT


def drain_probe(mod, image, c, now, clock):
    original = bytes(c.mem)
    x = mod.CPU(image)
    x.mem[:] = original
    p = deepcopy(clock.peripherals, {id(c): x, id(image): image})
    assert p.c is x and p.t0 is not clock.peripherals.t0
    d = NestedE(x, False, peripherals=p)
    entry, = (a for n, a in image.symbols.items()
              if n.startswith('ExtrusionOutput::drain() [clone .constprop.'))

    def check(pending, direction, draining):
        assert x.symget(OUTPUT, 2, signed=True) == pending
        assert x.symget(OUTPUT, 2, 2, signed=True) == 0
        assert x.symget(OUTPUT, 1, 13, signed=True) == direction
        assert x.symget(OUTPUT, 1, 14) == draining
        assert x.symget(OUTPUT, 1, 15) == 1 and x.symget(OUTPUT, 1, 16) == 0
        assert bool(x.mem[0x22] & 64) == (direction > 0)

    def call(t, result):
        d.entry, d.vector = t, None
        x.cy = 0
        x.setflag(7, 0)
        x.run(entry, return_pc=d.stop_pc)
        assert not x.flag(7) and x.sp == 0x21ff and not x.return_stack
        assert x.r[24] == result and not d.base_stores and not x.edges
        return d.now()

    check(-1, 1, 0)
    assert d.due is None
    t = call(now, 0)
    check(-1, 1, 1)
    events = []
    while d.due is not None:
        assert len(events) < 4
        t = d.run(21, max(t + 1, d.due))
        event, = d.records
        events.append(event)
    align, step, stop = events
    assert [r['alignment'] for r in events] == [-1, 0, 0]
    assert [r['pending'] for r in events] == [-1, -1, 0]
    assert align['rise'] is None and stop['rise'] is None
    assert step['direction'] == -1 and step['rise'] is not None
    assert [v for r in events for _, v in r['stores']] == [1]
    # The electrical DIR write precedes this direction cache publication.
    setup = step['rise'] - align['directionWrite']
    width = step['fall'] - step['rise']
    assert setup >= 40 * 64 and width >= 31
    settled = call(t + 1, 1)
    check(0, -1, 0)
    assert d.due is None and not x.mem[0x6e] & 2 and bytes(c.mem) == original
    return dict(scope='isolated linked drain and COMPA only', forkCycle=now,
                drainAddress=entry, vectorStarts=[r['start'] for r in events],
                signedSteps=-1, rise=step['rise'], fall=step['fall'],
                directionSetupLowerBound=setup, stepHigh=width,
                emptyConfirmed=settled, finalPending=0, finalLead=0)

import sys
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import g1_stream_linked as stream
from held_reverse import EXPECTED
from late_frontier import SHA, DIGEST, TailFade, OFFSET, CreditHost, replay_store_orders
from warmup_observer import observe_warmups


def check(source, archive, board):
    assert sha256(archive.read_bytes()).hexdigest()==DIGEST
    assert sha256(Path(stream.__file__).read_bytes()).hexdigest()=='23bf38173b083dcddce0db5470788582c81e22403b122750e86a5b9bb26c243a'
    (key,)=[k for k in EXPECTED if k[0]==board]
    _,n,at=key
    mod,img,summary,irq,transport,_=stream.load_inputs(source,archive,board)
    assert n==32 and summary['sha']==SHA and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    name='late-frontier'
    stream.CASES[name]=dict(count=33,xQuantum=8.,eQuantum=3.5,prefixSlots=144,
        start=85*16000,finishMs=650,scopeMs=690,thermalPasses=6)

    class Late(CreditHost):
        def __init__(self,*args,**kw):
            super().__init__(*args,**kw,tail_release=(n,at-OFFSET))

    def replay(tx):
        import linecache
        with patch.object(stream,'CreditHost',Late),observe_warmups():
            try:
                stream.trial(mod,img,irq,transport,name,tx,slope=TailFade(40,6))
            except AssertionError as error:
                # The original zero-debt predicate MUST fail at this precise location.
                tb=error.__traceback__
                while tb.tb_next:
                    tb=tb.tb_next
                assert tb.tb_frame.f_code is stream.trial.__code__
                assert linecache.getline(stream.__file__,tb.tb_lineno).strip()==(
                    'assert issued==nominal_e+extra_e==physical_e and not c.symget(OUTPUT,2,signed=True)')
                d=tb.tb_frame.f_locals
            else:
                raise AssertionError('missing known negative control')
        assert tuple(d[k] for k in ('nominal_e','extra_e','physical_e'))==EXPECTED[key]
        assert d['issued']==d['physical_e']-1 and d['lead']==0 and d['pending']==-1
        assert d['clock'].due is None and d['e_pulses'][-1]['sign']==1
        assert d['now']-d['e_publications'][-1]['cycle']>3000000
        r=drain_probe(mod,d['image'],d['c'],d['now'],d['clock'])
        assert sum(p['sign'] for p in d['e_pulses'])+r['signedSteps']==d['issued']
        print('DRAIN_HANDOFF',json.dumps(dict(**r,board=board,complete=at,issued=d['issued'],
            priorPhysical=d['physical_e'],releaseProof=False),sort_keys=True),flush=True)
        return r
    replay_store_orders(replay)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,board=sys.argv[1:]
    check(Path(source),Path(zipname),board)
