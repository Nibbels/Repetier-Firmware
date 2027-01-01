"""X44 V2. Bind all three traces to two original archives.

Same seven inputs and --pair as refresh_bind.py. Optional --inspect.
Use --fresh DIR for separate recordings and --capture native (or arduino)
to generate a missing set in a new subdirectory of DIR. Linux, assertions.
"""
import argparse
from contextlib import ExitStack, redirect_stdout
from functools import partial
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import traceback
from unittest.mock import patch
from zipfile import ZipFile

import refresh_bind as binding
import reloc_v2 as host

site,route,pair=host.site,host.route,host.pair
PROFILES=('275','500','ascii')
MODEL='97d98cdd023c2af3850d834ca766a09f579591dd4f698845de5922dd898306dc'
BUNDLE='8bc804268b98853e9d343c76db13dc4ddb555fd86c3959c526d7c3b262ad7234'
REPORT='21ea52b6a50c604af031b933befbd768b8a48af05d584b8b02f8c0809631c5f6'


def bundle(blocks):
    return sha256(b''.join(sha256(data).digest() for data in blocks)).hexdigest()


def inputs(home):
    # binding.baseline pins the shared interpreter, model fixtures, bank
    # generator and loader. Bind the additional V2 sources in both runtimes.
    assert host.PILOT==binding.run.PILOT and host.BOOT==binding.BOOT
    paths=[Path(sys.modules[m].__file__) for m in
           ('refresh_bind','reloc_v2','solo_endpoint_binary','solo_endpoint_pause')]
    paths.extend(paths[1].with_name(name) for name in ('reloc_v2_check.py','reloc_v2_mode.py'))
    assert bundle(p.read_bytes() for p in paths)==MODEL
    raw={n:(home/(n+'.json')).read_bytes() for n in PROFILES}
    assert bundle(raw.values())==BUNDLE
    return raw


def audit(pilot,dump,home):
    # CPython only. Reuse the full original machine, pulse, credit, mode
    # and fault checks. A capture by itself never establishes a match.
    import reloc_v2_check as check
    assert Path(check.__file__).samefile(Path(host.__file__).with_name('reloc_v2_check.py'))
    report=StringIO()
    with redirect_stdout(report):
        check.main(pilot,dump,home)
    assert sha256(report.getvalue().encode()).hexdigest()==REPORT
    print('V2 PILOT',BUNDLE,REPORT,flush=True)
    return check.machine


def machines(images,base,dump,audit_machine):
    # Keep one representative for each identical decoded machine. Two
    # different official archives may themselves describe the same program.
    _,pilot,pins,_,_=base
    representatives={'pilot':(pilot,pins)}
    assignments={}
    for name,(path,(meta,observed,gates),same) in images.items():
        img,build,actual,own=site.load_image(path,dump)
        assert meta==build and observed==actual
        assert own==(gates if name=='arduino' else None)
        host.locations(img)
        # Additional six STS sites used by reloc_v2_check.placed(). The
        # remaining sites are bound by machine() and by the AVR preflight.
        for end in (0x33a58,0x33acc,0x3396a,0x2d97e,0x2db54,0x2db64):
            pc=end-4
            assert img.code[pc][:3]==pilot.code[pc][:3]
            assert img.flash[pc:end]==pilot.flash[pc:end]
        if audit_machine:
            assert audit_machine(img)==audit_machine(pilot)
        chosen=next((k for k,(other,p) in representatives.items()
                     if binding.equal(other,p,img,observed)),name)
        assert same==(chosen=='pilot')
        if chosen==name:
            representatives[name]=(img,observed)
        assignments[name]=chosen
        print('V2 SOURCE',name,chosen,flush=True)
    return assignments,representatives


def capture(common,image,img,out):
    # No changes to the pilot runner or its ELF pin. Use the complete
    # original archive image with the gates verified for this pair.
    source,previous,native,objdump,_=common
    app,(_,pins,gates),same=image
    assert app.is_file() and not same and not host.CHILD
    host.locations(img)
    conf=site.layout(img)

    class Official(host.Profile):
        def record(self,bank):
            # The pilot uses its constant ELF ID. Here identify the actual
            # ELF at serialization, without editing any recorded trace.
            data=host.Pause.record(self,bank)
            data.update(replies=self.replies,storage=self.storage,joins=self.joins,
                        slots=self.slots,modes=self.modes,guards=host.GUARD,case=self.case,
                        elf=pins['ELF'],releaseProof=False)
            raw=json.dumps(data,separators=(',',':')).encode()+b'\n'
            with (self.out/(self.case+'.json')).open('xb') as f:
                f.write(raw)
            print('RECORDED',self.case,sha256(raw).hexdigest(),self.cy,flush=True)
            raise pair.Finished

    def load(target,tools,ref,constructor):
        assert (target,tools,constructor)==(app,objdump,conf['constructor'])
        mapping=site.preflight(ref,img,gates)
        print('ORIGINAL',image[1][0],pins['ELF'],mapping,host.GUARD,flush=True)
        img.flash=pair.CheckedFlash(img.flash)
        return img

    out.mkdir()
    with TemporaryDirectory() as work, ZipFile(native) as baseline, ExitStack() as stack:
        loader=Path(work)/'loader.hex'
        loader.write_bytes(baseline.read(host.BOOT))
        stack.enter_context(host.reloc_ram.observe(img))
        for fn in (host.Pause.__init__,host.Pause.write):
            site.replace(stack,fn,{0x168f:host.COUNT})
        stack.enter_context(patch.object(route.base,'image',load))
        stack.enter_context(patch.object(route.base,'observers',site.startup))
        stack.enter_context(patch.object(pair,'DATE',conf['day']))
        bank=partial(pair.bank.watch.archived_bank,archive=previous)
        stack.enter_context(patch.object(route.start,'synthetic',bank))
        try:
            route.simulate(source,previous,loader,objdump,app,'mesh',out/'unused',
                           pins['PINS'],conf['constructor'],partial(Official,out=out))
        except pair.Finished:
            if host.CHILD:os._exit(0)
            assert all((out/(x+'.json')).is_file() for x in PROFILES)
        except BaseException:
            if not host.CHILD:raise
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)
        else:
            raise AssertionError('missing profile')


def fresh(out,image,raw,write=False):
    _,(meta,pins,gates),same=image
    assert not same
    hashes={n:binding.compare(data,pins['ELF'],out/(n+'.json')) for n,data in raw.items()}
    manifest=dict(origin=meta,pins=pins,gates=gates,model=MODEL,reference=BUNDLE,
                  hashes=hashes,releaseProof=False)
    path=out/'capture.json'
    if write:
        with path.open('x') as f:
            json.dump(manifest,f,sort_keys=True)
            f.write('\n')
    assert json.loads(path.read_bytes())==manifest
    print('V2 FRESH',meta,pins['ELF'],hashes,flush=True)


def main(args):
    common=[p.resolve() for p in args.common]
    home,pilot=args.traces.resolve(),args.pilot.resolve()
    raw=inputs(home)
    base=binding.baseline(common,pilot)
    aud=None if args.capture else audit(pilot,common[3],home)
    if not args.pair:
        assert not args.inspect and not args.capture
        print('PILOT ONLY',host.PILOT,'releaseProof=False')
        return
    images=binding.pair(common,args.pair,base)
    chosen,mapped=machines(images,base,common[3],aud)
    if args.inspect:
        print('INSPECTION ONLY releaseProof=False')
        return
    if args.capture:
        name=args.capture
        assert chosen[name]==name and args.fresh and args.fresh.is_dir()
        out=args.fresh.resolve()/name
        capture(common,images[name],mapped[name][0],out)
        fresh(out,images[name],raw,write=True)
        print('CAPTURE ONLY',name,'releaseProof=False')
        return
    for name in mapped:
        if name!='pilot':
            assert args.fresh and args.fresh.is_dir()
            fresh(args.fresh.resolve()/name,images[name],raw)
    print('V2 MATCH',args.pair[0],chosen,'releaseProof=False')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Active assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('common',type=Path,nargs=5)
    parser.add_argument('pilot',type=Path)
    parser.add_argument('traces',type=Path)
    parser.add_argument('--pair',nargs=5)
    parser.add_argument('--fresh',type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--inspect',action='store_true')
    mode.add_argument('--capture',choices=('arduino','native'))
    main(parser.parse_args())
