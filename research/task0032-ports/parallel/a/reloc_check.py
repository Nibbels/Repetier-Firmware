"""X44 structural checks and negative controls. No simulation.

PyPy 3.11+ or CPython 3.11+. Pass #2992, #1436, avr-objdump, #3000,
then optionally an extracted board directory or Arduino/Native ZIP pairs.
"""
from copy import copy
from pathlib import Path
import json
import sys

from reloc_ram import observe
from reloc_sites import (VERIFY, layout, load_image, model, pilot_gates,
                         preflight, route, sites, tools_for)


def controls(ref,img,gates,pilot):
    trial=copy(img)
    trial.code=img.code.copy()
    trial.initial=bytearray(img.initial)
    trial.flash=bytearray(img.flash)
    result=preflight(ref,img,gates,pilot=pilot)
    failures=[]
    def reject(what,report=gates,local=pilot):
        try:
            preflight(ref,trial,report,pilot=local)
        except (ValueError,AssertionError):
            failures.append(what)
        else:
            raise AssertionError(('accepted mutation',what))

    table=sites(img)
    for pc in (table[0x29f84]-4,table[0x28484]-4,table[0x2d4f4]+4,table[0xe438],
               layout(img)['trampoline'],int(result['startup']['0x28bfc'],16),
               int(result['startup']['0x664a'],16)):
        old=img.code[pc]
        trial.code[pc]=(old[0],'nop',(),old[3])
        reject(('opcode',hex(pc)))
        trial.code[pc]=old

    for pc in (int(result['gateEntry'],16),int(result['gateEntry'],16)+0x12):
        trial.flash[pc]^=1
        reject(('flash',hex(pc)))
        trial.flash[pc]^=1

    for address in (img.addr('tempController'),img.addr('Printer::layers')+img.sizes['Printer::layers']-1):
        trial.initial[address]^=1
        reject(('initial',hex(address)))
        trial.initial[address]^=1

    reject('wrong gate PC',dict(gates,gateEntry=hex(int(gates['gateEntry'],16)+2)))
    if pilot:
        reject('untranslated reference',gates,False)
        reject('pilot treated as official',pilot_gates(img,gates),False)
    assert preflight(ref,trial,gates,pilot=pilot)==result
    return result,len(failures)


def run(previous,native,objdump,arduino,*additional):
    tools_for(previous,native,objdump)
    VERIFY(arduino,model.ARDUINO)
    ref=route.s.candidate_image(previous)
    for path in (arduino,native,*additional):
        img,meta,pins,gates=load_image(path,objdump)
        pilot=path.is_dir()
        if path==arduino:
            reference=gates
            assert pins==model.IMAGES[0]
            assert all(old==new for old,new in sites(img).items())
        if path==native:
            assert pins==model.IMAGES[1]
        if pilot:
            gates=reference
        elif gates:
            active=meta['BUILD'],gates
        else:
            assert meta['BUILD']==active[0]
            gates=active[1]
        with observe(img):
            result,count=controls(ref,img,gates,pilot)
        print(path.name,pins['ELF'],json.dumps(result,sort_keys=True),
              'mutationsRejected',count,'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<5:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
