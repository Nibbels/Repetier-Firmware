"""Isolate PWM phase in the heated warm replay. No production boot claim.

The modeled compare flag follows the equality plateau by one timer edge.
Only the initial OCR0B value changes. Compare A, Timer0, Timer3, Timer5,
ADC, the CPU, wire and acceptance criteria remain on their original clocks.
"""
from functools import partial
from pathlib import Path
import os
import runpy
import sys
from unittest.mock import patch

import late_frontier as lf
import g1_stream_linked as stream


def exercise(source, archive, board, n, seed):
    assert seed in (64, 95)
    class Phase(stream.WarmPeripherals):
        def __init__(self, c, **kwargs):
            super().__init__(c, **kwargs)
            timer=self.t0
            assert timer.now==timer.ticks==timer.phase==timer.counter==timer.flags==0
            assert timer.ocr==self.initial['timer0Ocr']==[0,64] and c.mem[0x48]==64
            assert timer.next_flag(1)==16384 and timer.next_flag(4)==4160
            timer.ocr[1]=self.initial['timer0Ocr'][1]=c.mem[0x48]=seed
            assert timer.next_flag(4)==(seed+1)*64 and timer.next_flag(1)==16384

    # For seed r, compare events recur at tick r+1 modulo 64.
    # Check all possible residues including the zero target.
    distance=lambda r:min((r+1)%64,(-r-1)%64)*64
    assert (distance(64),distance(95))==(64,2048)
    assert max(map(distance,range(256)))==distance(95)
    assert [r for r in range(256) if distance(r)==2048]==[31,95,159,223]
    lf.self_test()
    print('WARM OCR0B',seed,'releaseProof=False',flush=True)
    with patch.object(stream,'WarmPeripherals',Phase), patch.multiple(
            lf, SHA=os.environ['TARGET_SHA'], DIGEST=os.environ['ZIP_SHA'],
            EXPECTED={}, analyze=partial(lf.analyze,pwm_target=seed)):
        if n == 'tight':
            assert board == 'RF2000v2' and seed == 95
            test = runpy.run_path(str(Path(__file__).with_name('task0032-tight-unit.py')))
            return test['check'](Path(source),Path(archive),board,centered=True)
        lf.run(Path(source),Path(archive),board,n)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,archive,board,n,seed=sys.argv[1:]
    exercise(source,archive,board,n if n=='tight' else int(n),int(seed))
