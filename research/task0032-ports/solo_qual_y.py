"""One foreground Y inventory per linked X44 program (#2997 and #1433).
Run from this directory with python3 -IB and both original ZIPs, in order.
"""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_pointer as pointer
import solo_qual_offset as offset
import solo_qual_ui as ui
import solo_qual_temperature as temperature
import solo_qual_motion as motion
import solo_qual_report as report
import solo_qual_storage as storage
import solo_qual_startup as startup
import solo_qual_bed as bed
import solo_qual_raster as raster
from solo_qual_pointer import frame,irq,word


def base(code):
    graph=frame.fg.graph(code)
    observed={}
    frame.audit(code,graph,inspect=observed.update)
    writes={p for p in graph[1] if word(code,p)&0xd208==0x8208}
    reads={p for p in graph[1] if word(code,p)&0xd208==0x8008}
    assert observed['local'] | observed['other']==writes
    assert observed['local_r'] | observed['args'] | observed['other_r']==reads
    assert (len(writes),len(reads))==(3464,3843)
    return observed['other'],observed['other_r']


def collect(module,name,paths,codes):
    # Run each complete paired check with its own image checks and
    # negative controls. Collect only results for the two original
    # programs. A mutation must not contribute any covered address.
    check=getattr(module,name)
    results={}
    def watch(code,*args,**kw):
        answer=check(code,*args,**kw)
        for i,original in enumerate(codes):
            if original==code:
                row=frozenset(answer)
                assert results.setdefault(i,row)==row
        return answer
    with patch.object(module,name,watch):
        if module is temperature:
            module.run(paths)
        else:
            module.run(*paths)
    assert results.keys()=={0,1} and results[0]==results[1]
    return results[0]


def take(writes,reads,sites,w,r):
    assert not writes & reads
    assert sites<=writes|reads, 'outside or duplicate'
    assert (len(writes & sites),len(reads & sites))==(w,r), 'direction'
    return writes-sites,reads-sites


def run(arduino,native):
    paths=(arduino,native)
    frame.run(*paths)
    codes=[irq.image(path,pin) for path,pin in zip(paths,irq.PINS,strict=True)]
    assert codes[0]!=codes[1]
    writes,reads=base(codes[0])
    assert (writes,reads)==base(codes[1]) and (len(writes),len(reads))==(253,281)
    steps=((pointer,'targets',140,79),(offset,'offsets',61,123),
           (ui,'verify',9,21),(temperature,'verify',23,14),
           (motion,'verify',8,14),(report,'verify',8,11),
           (storage,'verify',2,11),(startup,'verify',0,4),
           (bed,'verify',0,4))
    for module,name,w,r in steps:
        sites=collect(module,name,paths,codes)
        if module is offset:
            assert len(startup.EARLY)==17 and startup.EARLY<=sites&reads
        writes,reads=take(writes,reads,sites,w,r)
        print('Y_INVENTORY',module.__name__,w,r,'left',len(writes),len(reads),flush=True)
    assert writes=={0x1bc14,0x1bc16} and not reads
    sites=collect(raster,"verify",paths,codes)
    writes,reads=take(writes,reads,sites,2,0)
    assert not writes and not reads
    print("Y_INVENTORY",raster.__name__,2,0,"left",0,0,flush=True)
    for extra,why in ((sites,'outside or duplicate'),(set(),'direction')):
        try:
            take(writes,reads,extra,0,1)
        except AssertionError as error:
            assert error.args==(why,)
        else:
            raise AssertionError('inventory control accepted')
    print('Y_BOTH',sorted(map(hex,writes)),sorted(map(hex,reads)),'controls',2,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
