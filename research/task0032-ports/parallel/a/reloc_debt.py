"""Bounds conditional on reloc_credit and reloc_17. Same CLI as reloc_ewait."""
from contextlib import ExitStack
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import reloc_ewait as e


def run(args):
    img,seed,b,meta=e.inputs(args)
    def partner(name):
        mod=import_module(args.partner.name+'.'+name)
        assert Path(mod.__file__).resolve()==args.partner/(name+'.py')
        return mod
    modules=['lines','held','mixed_prefix','revised_ramp','revised_mix','density_mix']
    files=[args.partner/(name+'.py') for name in modules]
    stamp=sha256(b''.join(sha256(p.read_bytes()).digest() for p in files))
    assert stamp.hexdigest()=='1b7bfab7a49e1a591328166910804280b726fc0de21f346edb6911ad5ffe904f'
    lines,held,mixed,ramp,mix,_=map(partner,modules)
    assert lines.plan is mix.planned is b['planned']
    assert b['density'].SLOT==801 and mix.FIRST_WORK==8940
    assert b['density'].AUTO==419431 and b['density'].UNIT==2**23
    assert mix.FIRST==19585 and ramp.CAP==7726
    with ExitStack() as stack:
        e.bind(stack,img,b)
        assert [lines.planner(seed,name,list(lines.geometry(name)))
                for name in lines.NAMES]==[3,15,21]
        print('39 planner cases verified',meta['ELF'],flush=True)
        for dense in (False,True):
            for advance in (False,True):
                mix.prepare(seed,advance,mix.ALMOST,mix.AUTO,dense)
            ramp.run(dense)
        lines.proof()
        print('V1, I=36..40',held.limits())
        mixed.regression()
        mixed.examples()
    print('PASS conditional debt envelopes, releaseProof=false')


if __name__=='__main__':
    run(e.cross['arguments']())
