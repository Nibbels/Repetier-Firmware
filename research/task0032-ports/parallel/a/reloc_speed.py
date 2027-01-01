"""X44 wet 80 mm, unchanged G1 X89.4 E3.2 F5880 from X9.4.

PyPy, assertions. Pass 35798809 checkout, #2992, #1436, avr-objdump,
Arduino IRQ ZIP, app ZIP, fresh trace filename, then --pins build A_SHA N_SHA.
For --pilot use #3000 for the IRQ ZIP and the local X44 directory as app.
"""
from argparse import ArgumentParser
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import reloc_ram
import reloc_sites as site
from solo_e_watch import Watch
from solo_group_long import Long
from solo_group_stop import Stop
from solo_endpoint_pause import Pause

route=site.route
BOOT='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'


def addresses(img):
    ram=reloc_ram.locations(img)
    for old,n,key in ((0x809,1,'_ZN12_GLOBAL__N_117heaterLeaseFailedE'),
                      (0x4d7,1,'_ZN12_GLOBAL__N_116heaterBatchValidE'),
                      (0x89e,78,'_ZN16ThermalEmergency12_GLOBAL__N_16ledgerE')):
        name,=[k for k in img.symbols if k.startswith(key+'.lto_priv.')]
        assert img.sizes[name]==n
        for i in range(n):
            assert old+i not in ram
            ram[old+i]=img.addr(name)+i
    assert len(set(ram.values()))==len(ram)
    ram[0x8ec]=ram[0x89e]+78
    ram[0x7e2]=ram[0x7da]+8
    return ram


def relocate(stack,img):
    stack.enter_context(reloc_ram.observe(img))
    ram=addresses(img)
    def move(fn,*keys):
        site.replace(stack,fn,{i:ram[i] for i in keys})
    for fn in (Pause.__init__,Pause.write):
        move(fn,0x168f)
    move(Watch.__init__,0xa35,0x7da)
    for fn in (Watch.e_state,Watch.write):
        move(fn,0xa35,0xa46,0x7da,0x7e2)
    move(Stop.__init__,0x809,0x89e)
    move(Stop.write,0x809,0x8bf,0x8c0,0x4d7,0x89e,0x8c1)
    move(Stop.record,0x809,0x8bf,0x89e,0x8ec)
    move(Long.record,0x809)
    return {hex(k):hex(ram[k]) for k in (0x809,0x8bf,0x8c0,0x4d7,0x89e,0x168f,0xa35,0x7da)}


def run(source,previous,original,objdump,control,app,out,pins):
    site.tools_for(previous,original,objdump)
    pilot=pins is None
    assert app.is_dir()==pilot and not out.exists() and not Path(str(out)+'.json').exists()
    if pilot:
        site.VERIFY(control,site.model.ARDUINO)
        kind='pilot'
    else:
        build,arduino,native=pins
        assert arduino!=native
        site.VERIFY(control,arduino)
        kind='arduino' if app.samefile(control) else 'native'
        site.VERIFY(app,arduino if kind=='arduino' else native)
    img,meta,image,_=site.load_image(app,objdump)
    if pilot:assert image['ELF']==PILOT
    else:assert meta['BUILD']==build
    details=dict(kind=kind,report=sha256(control.read_bytes()).hexdigest(),
                 input=meta,image=image,releaseProof=False)
    with TemporaryDirectory() as work,ExitStack() as stack:
        loader=Path(work)/'loader.hex'
        with ZipFile(original) as base:
            loader.write_bytes(base.read(BOOT))
        if kind=='native':
            with ZipFile(app) as z:
                assert z.read(BOOT)==loader.read_bytes()
                assert json.loads(z.read('build-comparison.json'))['arduinoSha256']==arduino
        with ZipFile(control) as z:
            status=json.loads(z.read('summary.json'))
            irq=json.loads(z.read('task0032/irq-cpu.json'))
            assert not status['failures'] and status['sha']==irq['testedMerge']
            assert pilot or status['sha']==build
            vector=irq['boards'][site.BOARD]['17']
            assert vector['conditionalOwnCpuBudget']['elfSha256']==sha256(z.read(site.BOARD+'/'+site.ELF)).hexdigest()
            gates=vector['pendingAdvanceGate']
        ctor=site.layout(img)['constructor']
        def machine(target,tools,ref,constructor):
            assert (target,tools,constructor)==(app,objdump,ctor)
            details['map']=site.preflight(ref,img,gates,pilot=pilot)
            return img
        details['observers']=relocate(stack,img)
        stack.enter_context(patch.object(route.base,'image',machine))
        stack.enter_context(patch.object(route.base,'observers',site.startup))
        stack.enter_context(patch.object(route.start,'synthetic',partial(route.start.synthetic,with_bed_pid=True)))
        route.simulate(source,previous,loader,objdump,app,'mesh',out,image['PINS'],ctor,partial(Long,case='wet'))
    details['trace']=sha256(out.read_bytes()).hexdigest()
    Path(str(out)+'.json').write_text(json.dumps(details,indent=2,sort_keys=True)+'\n')
    print('X44 80mm',kind,details['trace'],'releaseProof=False')


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('paths',nargs=7,type=Path)
    mode=arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true')
    mode.add_argument('--pins',nargs=3)
    args=arg.parse_args()
    run(*(x.resolve() for x in args.paths),args.pins)
