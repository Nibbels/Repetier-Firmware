"""Log the selected and unused RX opportunities from one unchanged #2994 replay.

Supply the joint_dated.py 'three' arguments, the #2994 ZIP and a NEW
output directory. Use a single case per process. Keep generated data out of Git.
"""
from array import array
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from unittest.mock import patch

import joint_analyze
import joint_dated
import joint_three
import joint_z
from solo_compare import CI_SHA


def validate(directory, archive):
    with TemporaryDirectory() as tmp:
        ref = Path(tmp) / 'derived'
        from contextlib import redirect_stdout
        with redirect_stdout(sys.stderr):
            joint_dated.prepare(archive, CI_SHA, ref)
        for file in ref.rglob('*'):
            if file.is_file():
                assert (directory / file.relative_to(ref)).read_bytes() == file.read_bytes()


def run(args, folder):
    name = args[-1]
    assert name in joint_three.ALL_TRACES
    original = joint_z.observe
    analyze = joint_analyze.analyze
    pcs = array('I')
    services = []
    collected = []

    @contextmanager
    def trace():
        from nested_e_linked import NestedE
        watch = NestedE.watch_lead

        def install(clock):
            result = watch(clock)
            previous = clock.rx_slot

            def record(t, pc, outer):
                pcs.append(pc + (1 << 24 if outer else 0))
                return previous(t, pc, outer)
            clock.rx_slot = record
            return result

        def entered(clock, vector, entry, *a, **kw):
            if vector == 17:
                services.append((entry, vector, clock.c.pc, False,
                                 clock.c.symget("stepperWait", 4), clock.c.get(0x168b, 2)))
            stamp = run_entry(clock, vector, entry, *a, **kw)
            if vector == 17:
                assert epochs[-1][1:3] == (entry, stamp)
                if len(epochs) == 30:
                    assert pcs and services
                    print('OBSERVERS', len(epochs), len(pcs), len(services), flush=True)
            return stamp

        def wrap(method, fixed):
            f = getattr(NestedE, method)

            def select(clock, *a, **kw):
                vector = fixed or a[0]
                parent = clock.vector == 17
                pc = a[-1] if parent else clock.stop_pc
                extra = clock.due if vector == 21 else clock.c.mem[0x4fb] if vector == 22 else None
                services.append((clock.now(), vector, pc, parent, extra, None))
                return f(clock, *a, **kw)
            return patch.object(NestedE, method, select)

        with original() as epochs, ExitStack() as stack:
            run_entry = NestedE.run  # keep the epoch observer underneath
            stack.enter_context(patch.object(NestedE, 'watch_lead', install))
            stack.enter_context(patch.object(NestedE, 'run', entered))
            for method, vector in (('begin_e', 21), ('begin_rx', 25), ('begin_tx', 26),
                                   ('begin_peripheral', None)):
                stack.enter_context(wrap(method, vector))
            yield epochs

    def export(row, epochs, knot, slots, origin, phase=0):
        result = analyze(row, epochs, knot, slots, origin, phase)
        assert not collected
        data = row['actualPeripherals']
        spans = row['actualForeground']['jointSpans']
        print('CAPTURE', name, len(services), len(spans), len(slots), len(pcs), flush=True)
        for tag, sample in [('A',services[0]),('PWM',data['actualPwmServices'][0]),
                            ('O',data['actualOverflowServices'][0]),('rx',row['actualRx']['byteReads'][0])]:
            print('SAMPLE', tag, str(sample)[:512], flush=True)
        folder.mkdir()
        state = dict(name=name, archive=CI_SHA, elf=joint_dated.ELF, result=result, origin=origin,
                     spans=spans, services=services, epochs=epochs, end=row['elapsedCycles'],
                     rx=row['actualRx']['byteReads'], pwm=data['actualPwmServices'],
                     overflow=data['actualOverflowServices'], clears=data['timer3']['clears'],
                     credit={k: row['hostCredit'][k] for k in ('limit','commands','acknowledgements')},
                     z=row['slope']['pulses'], adc=data['adc']['resultReads'],
                     releaseProof=False)
        for tag, arr in [('slots',slots),('pc',pcs)]:
            assert arr.itemsize == 4 and sys.byteorder == "little"
            state[tag] = sha256(arr).hexdigest()
            with (folder / tag).open('xb') as f:
                arr.tofile(f)
        with (folder/'trace.json').open('x') as out:
            json.dump(state, out, separators=(',',':'))
        collected.append(name)
        return result

    with patch.object(joint_z, 'observe', trace), patch.object(joint_analyze, 'analyze', export):
        joint_dated.run('three', args)
    assert collected == [name]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 9:
        raise SystemExit('Supply FW OBS CI2992 SHA2992 prepared-Solo-dir trace-name CI2994 new-output-dir')
    validate(Path(sys.argv[5]), Path(sys.argv[-2]))
    run(sys.argv[1:-2], Path(sys.argv[-1]))
