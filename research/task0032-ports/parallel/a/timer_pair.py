"""X44 #3000 / #1436. Repeat the conditional Timer0 windows on each build.

Usage: python3 -B timer_pair.py CHECKOUT_c48c392c 3000.zip 1436.zip
Python 3.11+, NetworkX 3.4.2 and active assertions. See solo_timer_chunks.md
for the assumptions on the running clock, owners, initial state and E interval.
"""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from solo_compare import verify, TOOL_SHA, BOARD
from solo_pair_audit_watchdog_3000 import BUILD, ARDUINO, NATIVE, IMAGES
import solo_timer_chunks as chunks

hold = chunks.hold
carry = hold.carry
P = BOARD+'/'
SKETCH = P+'build/sketch/'


class Native:
    """Only provide missing source texts from the paired sketch, never code or reports."""
    def __init__(self, a, n, root):
        self.binary = n
        self.source = {}
        project = '/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/'
        deps = json.loads(n.read(P+'native-input-audit.json'))['dependencies']
        for name, digest in deps.items():
            if name.startswith(project):
                local = name[len(project):]
                body = (root/'Repetier'/local).read_bytes()
                assert sha256(body).hexdigest() == digest
                text = a.read(SKETCH+local)
                assert text == ('#line 1 "'+name+'"\n').encode()+body
                self.source[SKETCH+local] = text
        assert len(self.source) == 196 and not self.source.keys() & set(n.namelist())

    def read(self, name):
        return self.source[name] if name in self.source else self.binary.read(name)

    def namelist(self):
        return self.binary.namelist()+list(self.source)


def check(root, arduino, native):
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip() == BUILD
    assert not subprocess.check_output(['git','status','--porcelain','--','Repetier','tools'],cwd=root)
    verify(arduino, ARDUINO)
    verify(native, NATIVE)
    tools = root/'tools'
    verify(tools/'task0039-compare-builds.py', TOOL_SHA)
    verify(tools/'task0039-overflow-readiness.py',
           'd06dc0cf663c0f6f4aeb06d21b978ca0b2b7cafcc8df0dc1538d92b581c1c0eb')
    sys.path[:0] = [str(tools/'task0034'),str(tools/'task0032')]
    import advance_service as advance
    import terminal_reset_proof
    pair = runpy.run_path(str(tools/'task0039-compare-builds.py'))
    audit = runpy.run_path(str(tools/'task0039-overflow-readiness.py'))
    def tool(name):
        return runpy.run_path(str(tools/'task0034'/(name+'.py')))

    with ZipFile(arduino) as a, ZipFile(native) as n:
        irq_report = json.loads(a.read('task0032/irq-cpu.json'))
        assert irq_report['testedMerge'] == BUILD
        q = irq_report['boards'][BOARD]
        ready = json.loads(n.read('overflow-readiness.json'))
        assert ready['testedMerge'] == BUILD and ready['sha256'] == ARDUINO
        ref = ready['boards'][BOARD]
        assert ref['conditionalNoCoalescence'] is None
        sample = json.loads(a.read('task0032/advance-service.json'))['boards'][BOARD]
        images = []
        for i,z in enumerate((a,n)):
            summary = json.loads(z.read('summary.json'))
            assert summary['sha'] == BUILD and not summary['failures']
            assert len(z.namelist()) == len(set(z.namelist()))
            assert sha256(z.read(P+'build/Repetier.ino.elf')).hexdigest() == IMAGES[i]['ELF']
            for name,digest in IMAGES[i]['PINS'].items():
                data = z.read(P+name)
                if name == 'disassembly.txt':
                    _, data = data.split(b'Disassembly of section .text:\n')
                assert sha256(data).hexdigest() == digest
            linked = pair['board_image'](z,BOARD,summary['targets'][BOARD],bool(i))
            dump = z.read(P+'disassembly.txt').decode()
            irq = tool('irq-mask-cfg')
            terminal = terminal_reset_proof.verify(BOARD,linked['ins'],linked['labels'],
                z.read(P+'symbols.txt').decode(),pair['fg'].target,irq['cost'])
            decoded = audit['verified_listing'](BOARD,dump)
            sites = audit['direct_writes'](dump,decoded[2])
            assert len(sites) == 23 and sites == ref['directTimer0Writes']
            direct = audit['audit_direct_values'](BOARD,dump,linked['boot'],terminal,decoded)
            assert direct == ref['timer0DirectValueAudit']
            paths, shortest = advance.linked_compare_paths(dump,decoded[2])
            assert paths == sample['linkedComparePaths'] and shortest == sample['minimumOwnBodyCycles']
            images.append(linked)
            print('DIRECT', i, len(sites), len(paths), flush=True)
        assert pair['compare'](*images)['changedBytes'] == 530
        assert a.read(P+'symbols.txt') == n.read(P+'symbols.txt')
        assert audit['audit_timer0_source'](a,BOARD) == ref['sourceTimer0Owners']
        view = Native(a,n,root)
        # Native has no embedded IRQ or compare report. Recompute its graphs
        # and costs and demand agreement with #3000, using its own listing.
        # sample_lower reads the verified source and report in #3000, with
        # the same symbol addresses and compare paths just checked above.
        lower = carry.intervals.sample_lower
        def native_lower(z, board, src, ins, start, module, response):
            assert z is view and board == BOARD
            return lower(a, board, src, ins, start, module, response)

        def native_run(directory, archive):
            assert directory == root and archive == native
            irq = tool('irq-mask-cfg')
            m, fg = carry.foreground(view,tool('contextual-stack-diagnostic'),
                                     tool('foreground-irq-masks'),irq)
            curves = carry.linked(view,irq,q,advance,m)
            carry.cover(fg,*curves)

        chunks.structure(root,arduino)
        with patch.object(hold,'compare',chunks.compare):
            with patch.object(hold,'ZipFile',lambda p:nullcontext(view)), \
                 patch.object(carry.intervals,'sample_lower',native_lower), \
                 patch.multiple(carry, ELF=IMAGES[1]['ELF'], run=native_run):
                print('NATIVE #1436',flush=True)
                hold.run(root,native)
            with patch.multiple(carry, COMMIT=BUILD, ARCHIVE=ARDUINO, ELF=IMAGES[0]['ELF'],
                                HEX=IMAGES[0]['PINS']['build/Repetier.ino.hex']):
                print('ARDUINO #3000',flush=True)
                hold.run(root,arduino)
    print('X44 conditional windows: OCR0B <= 3946, overflow ack <= 14779, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    check(*(Path(x).resolve() for x in sys.argv[1:]))
