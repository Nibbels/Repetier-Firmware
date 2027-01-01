"""X44 pilot V2 controls. Arguments as in reloc_v2.py, fresh output directory."""
from hashlib import sha256
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch
import reloc_v2 as host


def profiles():
    # The same preflight, firmware, bank, sender and observations as the
    # already recorded 275/500 cases. No ASCII fork in the two new controls.
    source=Path(host.__file__)
    raw=source.read_bytes()
    assert sha256(raw).hexdigest()=='7301ee0e358b2d46480948e266503e47484fec6d56ccf5dfe0e2653eac6821cc'
    program=raw.decode()
    for before,after in (('super().__init__(*args,ms=275)','super().__init__(*args,ms=0)'),
                         ("self.case='275'","self.case='0'"),
                         ("self.branch('500')","self.branch('200')"),
                         ('self.ms=500','self.ms=200'),
                         ("('275','500','ascii')","('0','200')")):
        assert program.count(before)==1
        program=program.replace(before,after)
    mod=ModuleType('short_v2')
    mod.__file__=str(source)
    exec(compile(program,str(source),'exec'),mod.__dict__)
    return mod


def official(common,pilot,short,v2,out,pair,capture):
    import reloc_v2_bind as bind
    assert bind.host is host
    bind.inputs(v2)
    base=bind.binding.baseline(common,pilot)
    images=bind.binding.pair(common,pair,base)
    if capture:
        machine=None
    else:
        import reloc_v2_check
        machine=reloc_v2_check.machine
    chosen,mapped=bind.machines(images,base,common[3],machine)
    assert chosen=={'arduino':'pilot','native':'native'}
    if capture:
        with patch.object(bind,'host',profiles()),patch.object(bind,'PROFILES',('0','200')):
            bind.capture(common,images['native'],mapped['native'][0],out)
    elf=mapped['native'][1]['ELF']
    for case in ('0','200'):
        path=case+'.json'
        data=(short/path).read_bytes()
        print(case,sha256(data).hexdigest(),bind.binding.compare(data,elf,out/path))
    if not capture:
        import reloc_short_check as check
        check.main(pilot,common[3],v2,short)
    print('SHORT',pair[0],chosen,elf,'captureOnly',capture,'releaseProof=False')


if __name__=='__main__':
    import argparse
    if not __debug__:raise SystemExit('Active assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('paths',nargs=7,type=Path)
    arg.add_argument('--pair',nargs=5)
    arg.add_argument('--v2',type=Path)
    arg.add_argument('--native',type=Path)
    arg.add_argument('--capture',action='store_true')
    args=arg.parse_args()
    paths=[p.resolve() for p in args.paths]
    if args.pair:
        assert args.v2 and args.native
        official(paths[:5],paths[5],paths[6],args.v2.resolve(),args.native.resolve(),args.pair,args.capture)
    else:
        assert not (args.capture or args.native or args.v2)
        profiles().run(*paths)
