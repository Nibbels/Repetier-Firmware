"""Recompute the carry and early-return curves on the #3000 X44 listing.

Run as parallel.d.wrap_graph with c48c392c source, Arduino #3000, Native #1436.
Requires NetworkX 3.4.2, Python >=3.11 and assertions.
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_clock_words as words
import solo_coreless as flash
import solo_timer_bypass as early
import solo_timer_carry as carry
import solo_timer_chunks as chunks
import solo_timer_fences as fences

from parallel.d.wrap import SHA, programs
from parallel.d.wrap_window import check

TOOLS = 'bf162ed5e77193c8503b0ed697c27880e80b088c41a5830707f1553c2912b37a'


def source_tools(source):
    cfg = source/'tools/task0034'
    timing = source/'tools/task0032'
    names = """avr_constant contextual-stack-diagnostic foreground-irq-masks
        foreground-stack-depth foreground_open_budget irq-mask-cfg pwm_event_cost
        pwm_sample_state system_register_sites terminal_reset_proof timer1_exclusion
        timer1_own_budget weak_serial_guard""".split()
    files = [timing/'advance_service.py', timing/'timer0_compare.py']
    files += sorted(cfg/(n+'.py') for n in names)
    assert sha256(b''.join(p.name.encode()+b'\0'+sha256(p.read_bytes()).digest()
                           for p in files)).hexdigest() == TOOLS
    sys.path[:0] = [str(cfg), str(timing)]
    import advance_service as advance
    assert Path(advance.__file__).resolve() == files[0]
    return advance, [runpy.run_path(str(cfg/(n+'.py'))) for n in
                     ('contextual-stack-diagnostic', 'foreground-irq-masks', 'irq-mask-cfg')]


def curves(source, arduino, native):
    code = programs(arduino, native)
    advance, (context, mask, irq) = source_tools(source)
    extra = []

    def review(ins, contexts, priced):
        fences.owners(ins, contexts)
        raw = priced({})
        weighted = priced({**dict.fromkeys(fences.SWITCH, fences.MARK),
                           carry.ARM:fences.PENALTY, 0x32872:fences.PENALTY})
        switched = [v-fences.MARK for v in weighted]
        assert min(switched) >= 0 and max(switched) == 1041 < fences.PENALTY
        assert raw[0] == 994 and raw[-1] == 1349
        extra.extend((raw, switched))

    with ZipFile(arduino) as z:
        for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','Motion.cpp','ExtrusionOutput.h'):
            assert (source/'Repetier'/name).read_bytes() == z.read(flash.ROOT+'sketch/'+name).split(b'\n',1)[1]
        # Check the mechanical latch, CTC setup and the complete direct
        # register inventory at the addresses used in solo_timer_fences.
        with patch.dict(words.REGISTERS, {n:n for n in (128,129,130,132,133,136,137)}):
            stores = words.writes(code)
        assert [pc for pc,(addr,_,_) in stores.items() if isinstance(addr,int)] == [
            0xe65a,0xe65e,0xe78e,0xe792,0xe850,0xe854,0xe90e,0xe912,
            0x359f6,0x359fa,0x359fe,0x35a02,0x35a06,0x35a10,0x35a16,
            0x36154,0x36158,0x36162,0x3616a,0x3616e]
        for pc, raw in {0x36154:'109280001092820010926f0089e080938100',
                        0x2edde:'2091a20a211148c0',0xe632:'8091a20a882309f461c08091a20a893009f457c0',
                        0x3307c:'88e08093a20a',0x1169e:'87e08093a20a',0x32870:'89e08093a20a'}.items():
            assert code[pc:pc+len(raw)//2].hex() == raw
        chunks.structure(source, arduino)
        audit = json.loads(z.read('task0032/irq-cpu.json'))
        assert audit['testedMerge'] == SHA
        m, fg = carry.foreground(z, context, mask, irq, review=review)
        with patch.object(carry, 'timer1', early.inspect_paths):
            result = fences.linked(z, irq, audit['boards'][flash.BOARD], advance, m)
    proof = (*extra, fg, *result)
    chunks.compare(*proof)
    return proof


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    data = curves(*(Path(s).resolve() for s in sys.argv[1:]))
    digest = sha256(json.dumps(data).encode()).hexdigest()
    assert digest == '6bfa6337e05df790ea17b121fdffdb6fb0d751be2c17bb25de2cd2cab18f2177'
    print('WRAP_WINDOWS', json.dumps(check(data), sort_keys=True))
    print('WRAP_CURVES', digest)
