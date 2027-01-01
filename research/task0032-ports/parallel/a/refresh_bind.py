"""Bind the 20-mm periodic traces to an original Arduino/Native pair.

Pass FW2992 ZIP2992 NATIVE1436 AVR-OBJDUMP ARDUINO3000 PILOT-DIRECTORY TRACES
[--pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip [--inspect | --capture native delayed]].
A different machine needs its own capture. No masking of dates or flash data.
"""
import argparse
from copy import copy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import periodic_crossing as run
import refresh_check as check
import reloc_ram

site=run.site
BOOT='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
TRACES={'early':'93cb508debf62c151a649a2a8c163db6ef67bf7336e99e99c4404a9ea7186241',
        'delayed':'397e14aa0d9cc5109403c254790292a504be854e7d893d99fd2336b72ed9bf8f'}


def model_inputs(common):
    source,previous,native,_,_=common
    # Bind the actual interpreted code, fixture definitions and both native
    # bank generators. Their generated 4096-byte banks have independent
    # pins in archived_bank() and commissioned().
    modules=('periodic_crossing refresh_check contour_sites reloc_sites reloc_ram '
             'cold_boot recovery_panel startup_serial joint_auto joint_start joint_three_start '
             'solo_route solo_mesh_fixture solo_endpoint_print joint.solo_bed '
             'joint.wait_observe joint.solo_bed_bank joint.solo_focus_pair avr_peripherals')
    paths=[Path(sys.modules[m].__file__) for m in modules.split()]
    ports=Path(run.route.__file__).resolve().parent
    paths.extend([Path(run.route.cold_boot.linked.__file__),
                  ports.parent.parent/'tools/task0034/recovery-link.py',
                  ports/'joint_bank.cpp',ports/'joint/solo_bed_bank.cpp'])
    digest=sha256(b''.join(sha256(p.read_bytes()).digest() for p in paths)).hexdigest()
    assert digest=='8110d20689e0a9bbf6b01bf8d5b5aced7d9cde6218fed7c737d0e35e58248d93',digest
    with ZipFile(previous) as z, ZipFile(native) as n:
        for name in ('Storage','Layout','FieldDefinitions','Integrity'):
            run.pair.bank.watch.header(z,source,name)
        filename='EepromZoneRecovery.h'
        data=z.read(site.BOARD+'/build/sketch/'+filename).split(b'\n',1)[1]
        assert data==(source/'Repetier'/filename).read_bytes()
        assert sha256(data).hexdigest()==run.pair.bank.RECOVERY
        assert sha256(n.read(BOOT)).hexdigest()==run.route.s.LOADER


def machine(img):
    stores={'tick':(run.TICK,0,24),'take':(run.TICK,0,1),'publish':(run.E,3,25),
            'layer':(run.LAYERS,7,15),'cross':(run.LAYERS,23,15),
            'retire':('PrintLine::queue',2604,24),
            'base':('Printer::extrusionOutput',0,24),'extra':('Printer::extrusionOutput',0,24)}
    for kind,(key,offset,reg) in stores.items():
        dest=img.addr(key)+offset
        assert img.code[check.PC[kind]-4][:3]==(4,'sts',(f'0x{dest:04X}',f'r{reg}'))
    target=img.symbols['recalculateZCompensation()']
    assert img.code[check.PC['periodic']][:3]==(4,'call',(hex(target),))


def equal(image,pins,other,observed):
    # Include labels, board ID and pin table as well as instruction tuples,
    # symbols, sizes, initial SRAM and every flash byte. Fail on new fields.
    fields=set('code labels symbols sizes initial flash new board step_pins'.split())
    assert set(vars(image))==set(vars(other))==fields
    return (all(observed['PINS'][k]==pins['PINS'][k] for k in (site.HEX,site.SYMS))
            and vars(image)==vars(other))


def controls(image,pins):
    assert equal(image,pins,image,pins)
    for field in vars(image):
        other=copy(image)
        setattr(other,field,None)
        assert not equal(image,pins,other,pins),field
    for name in (site.HEX,site.SYMS):
        other=dict(pins,PINS=dict(pins['PINS'],**{name:'bad'}))
        assert not equal(image,pins,image,other),name


def baseline(common,pilot):
    source,previous,native,objdump,control=common
    site.tools_for(previous,native,objdump)
    site.VERIFY(control,site.model.ARDUINO)
    model_inputs(common)
    ref=site.route.s.candidate_image(previous)
    with ZipFile(control) as z:
        old=json.loads(z.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
    img,meta,pins,_=site.load_image(pilot,objdump)
    assert pilot.is_dir() and not meta and pins['ELF']==run.PILOT==check.PILOT
    controls(img,pins)
    machine(img)
    with reloc_ram.observe(img):
        expected=site.preflight(ref,img,old,pilot=True)
    projection=site.pilot_gates(img,old)
    assert projection.pop('pilotOnly')
    return ref,img,pins,dict(expected,pilotOnly=False),projection


def pair(common,inputs,base):
    _,_,native,objdump,_=common
    ref,pilot,pins,expected,projection=base
    build,left,right,*names=inputs
    assert re.fullmatch('[a-f0-9]{40}',build) and left!=right
    paths=[Path(v).resolve() for v in names]
    for path,pin in zip(paths,(left,right),strict=True):
        site.VERIFY(path,pin)
        with ZipFile(path) as z:
            assert len(z.namelist())==len(set(z.namelist()))
    with ZipFile(paths[1]) as z, ZipFile(native) as old:
        assert z.read(BOOT)==old.read(BOOT)
        tools=json.loads(z.read('summary.json'))['toolchain_sha256']
        for name in ('avr-nm','avr-objdump','avr-objcopy'):
            site.VERIFY(objdump.with_name(name),tools[name])
        report=json.loads(z.read('build-comparison.json'))
        assert report['testedMerge']==build and report['arduinoSha256']==left
        assert report['boards'][site.BOARD]['allDifferencesResolved']
        ready=json.loads(z.read('overflow-readiness.json'))
        assert ready['testedMerge']==build and ready['sha256']==left
    result={}
    for name,path,pin in zip(('arduino','native'),paths,(left,right),strict=True):
        # Regenerate HEX, symbols and listing from each actual ELF. The
        # loader verifies the commit, success and actual Arduino IRQ binding.
        img,meta,observed,g=site.load_image(path,objdump)
        assert meta==dict(BUILD=build,ARCHIVE=pin)
        if name=='arduino':
            assert g and all(g[key]==pc for key,pc in projection.items())
            gates=g
        else:
            assert g is None
        with reloc_ram.observe(img):
            assert site.preflight(ref,img,gates)==expected
        assert observed['PINS'][site.SYMS]==pins['PINS'][site.SYMS]
        machine(img)
        same=equal(pilot,pins,img,observed)
        print(name,'identity' if same else 'fresh run required',observed['ELF'],flush=True)
        result[name]=(path,(meta,observed,gates),same)
    return result


def compare(raw,elf,target):
    # Change exactly the declared ELF ID in the expected serialized file.
    # No time, state, host, mesh or event fields are rewritten.
    old=run.PILOT.encode()
    assert raw.count(old)==1 and json.loads(raw)['elf']==run.PILOT
    actual=target.read_bytes()
    assert actual==raw.replace(old,elf.encode()),target
    return sha256(actual).hexdigest()


def main(args):
    common=[p.resolve() for p in args.common]
    home=args.traces.resolve()
    raw={}
    for profile,digest in TRACES.items():
        data=(home/(profile+'.json')).read_bytes()
        assert sha256(data).hexdigest()==digest
        proof=check.review(json.loads(data))
        assert proof['case']==profile
        raw[profile]=data
    base=baseline(common,args.pilot.resolve())
    if not args.pair:
        assert not args.inspect and not args.capture
        print('PILOT ONLY',run.PILOT,'releaseProof=False')
        return
    images=pair(common,args.pair,base)
    if args.inspect:
        print('INSPECTION ONLY releaseProof=False')
        return
    if args.capture:
        name,profile=args.capture
        path,official,same=images[name]
        assert not same and profile in TRACES
        target=home/(name+'-'+profile+'.json')
        run.run(profile,*common,path,target,official=official)
        print('SINGLE CAPTURE',name,profile,compare(raw[profile],official[1]['ELF'],target),
              'releaseProof=False')
        return
    for name,(_,official,same) in images.items():
        for profile,data in raw.items():
            if same:
                print(name,profile,'identical model',TRACES[profile])
            else:
                target=home/(name+'-'+profile+'.json')
                print(name,profile,'fresh trace',compare(data,official[1]['ELF'],target))
    print('MATCH',args.pair[0],'releaseProof=False')


if __name__=='__main__':
    if not __debug__: raise SystemExit('Active assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('common',type=Path,nargs=5)
    parser.add_argument('pilot',type=Path)
    parser.add_argument('traces',type=Path)
    parser.add_argument('--pair',nargs=5)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--inspect',action='store_true')
    mode.add_argument('--capture',nargs=2)
    main(parser.parse_args())
