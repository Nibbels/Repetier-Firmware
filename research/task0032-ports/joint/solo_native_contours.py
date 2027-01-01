"""X44 Native #1436. Compare six traces to Arduino #3000 including UART recovery.
Linux, PyPy 3.11+. Pass 35798809, #2992, boot HEX, avr-objdump, #3000,
#1436 and a fresh output directory. Optionally select individual names after it.
Without names every profile runs in pairs. No generated data belongs in Git.
"""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_admit as admit, solo_window as window
from joint.solo_window_pins import PINS as WINDOW
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD, IMAGES

pair=admit.pair
route=pair.route
pins=pair.PINS | WINDOW


class Window(admit.Measure,window.Trial):
    """Use the same interrupt observer for the two six-frame profiles."""


class Native(pair.Branch):

    def replay(self,pc,name):
        out=self.out
        prior=self.img.flash.reads
        if name in WINDOW:
            self.__class__=Window
            self.configure_link(name)
        else:
            self.__class__=admit.Measure
            self.setup_focus(name)
        try:
            self.run(pc,170000000)
        except route.cold_boot.Done:
            assert self.img.flash.reads>prior>0
            print('DONE',name,self.cy,self.img.flash.reads)
            (out/name).write_text(json.dumps(self.record(self.ee),separators=(',',':'))+'\n')
        else:
            raise AssertionError('incomplete route')


def image(gates,archive,objdump,ref,constructor):
    with patch.multiple(pair.pair,BUILD=BUILD,**IMAGES[1]):
        img=pair.pair.image(archive,objdump,ref,constructor,gates=gates,native=True)
    img.flash=pair.CheckedFlash(img.flash)
    return img


def batches(names):
    names=tuple(names or pins)
    if not set(names)<=pins.keys() or len(set(names))!=len(names):
        raise ValueError('Specify unique profile names from '+', '.join(pins))
    return tuple(names[i:i+2] for i in range(0,len(names),2))


def verified_gates(loader,objdump,arduino,native):
    verify=pair.pair.solo_compare.verify
    verify(arduino,ARDUINO)
    verify(native,NATIVE)
    with ZipFile(arduino) as a, ZipFile(native) as n:
        irq=json.loads(a.read('task0032/irq-cpu.json'))
        tools=json.loads(n.read('summary.json'))['toolchain_sha256']
        assert loader.read_bytes()==n.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex')
    for tool in ('avr-nm','avr-objdump','avr-objcopy'):
        verify(objdump.with_name(tool),tools[tool])
    assert objdump.name=='avr-objdump' and irq['testedMerge']==BUILD
    vector=irq['boards'][pair.pair.BOARD]['17']
    assert vector['conditionalOwnCpuBudget']['elfSha256']==IMAGES[0]['ELF']
    return vector['pendingAdvanceGate']


def run(source,previous,loader,objdump,arduino,native,out,names=()):
    gates=verified_gates(loader,objdump,arduino,native)
    assert len(pins)==6
    groups=batches(names)
    out.mkdir()
    with patch.multiple(pair.Branch,out=out,reference=None,batches_to_run=groups,create=True), \
            patch.object(pair,'PINS',pins), \
            patch.object(route.base,'image',partial(image,gates)), \
            patch.object(route.start,'synthetic',partial(pair.bank.commissioned,archive=previous)):
        try:
            route.simulate(source,previous,loader,objdump,native,'mesh',out/'unexpected',
                           IMAGES[1]['PINS'],0x3b2ec,Native)
        except pair.Finished:
            print('X44 Native matched',groups,'releaseProof=False')
        else:
            raise AssertionError('missing profile fork')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<8:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:8]),names=sys.argv[8:])
