"""X44 #3006 foreground with EEPROM and both kinds of Timer1 return."""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from parallel.d import wrap_early as e, x_pair, x_memory, x_required

w=e.w
BUILD,PINS=x_pair.INPUTS['3006']


def inputs(ref,arduino,native,report):
    for path,pin in zip((ref,arduino,native,report),
                        (x_pair.current.PINS[0],*PINS,x_required.PAIRS['3006']),strict=True):
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise ValueError(f'wrong input {path}')
    data=json.loads(report.read_bytes())
    assert data['sha']==BUILD and data['conditional'] and not data['releaseProof']
    return data


def identify(old,new):
    a,b=x_memory.Image(old),x_memory.Image(new)
    @cache
    def pc(start):
        site=a.flash.translate(start,b.flash)
        assert b.ins[site][0]==a.ins[start][0]
        return site
    return pc,a,b


def front(z,ctx,mask,irq,pc):
    audit=json.loads(z.read('a73-linked.json'))
    assert audit['merge']==BUILD and not audit['archiveFailures']
    ref=audit['boards'][w.BOARD]['foregroundMask']
    arm=pc(e.ARM)
    saved=[]
    def inspect(ins,contexts,cost,closed,**kw):
        if getattr(ins[arm][1],'extra',0)==w.A:
            saved.extend(e.extra_curves(mask['cumulative'],ins,contexts,cost,closed,pc=pc,
                         shape=(ref['contexts'],ref['states'])))
        return mask['cumulative'](ins,contexts,cost,closed,**kw)
    stats,fg=w.foreground(z,ctx,dict(mask,cumulative=inspect),irq,arm)
    assert (stats['contexts'],stats['states'])==(681,107656)
    assert stats['largestClosedLocalCycles']==994 and stats['closedMaskedCallees']==60
    assert (ref['states'],ref['contexts'])==(stats['states'],stats['contexts'])
    assert len(saved)==2
    return dict(sha=BUILD,curves=saved+[fg],shape=[stats['contexts'],stats['states']],
                sites=[pc(x) for x in sorted(e.SWITCH | {e.RETREAT,e.ARM})],
                conditional=True,releaseProof=False)


def run(source,ref,arduino,native,report):
    data=inputs(ref,arduino,native,report)
    _,(ctx,mask,irq)=w.source_tools(source)
    with ZipFile(ref) as old,ZipFile(arduino) as z:
        pc,_,image=identify(old,z)
        assert image.digest==data['elf'][0] and pc(e.ARM)==int(data['labels'][hex(e.ARM)],16)
        return front(z,ctx,mask,irq,pc)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('SOURCE 3002.zip 3006.zip 1442.zip x_pair.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
