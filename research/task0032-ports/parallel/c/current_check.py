"""Paired trace audit. See current.md. A directory may be inspected while recording."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from . import current_capture as cap, current_ledger as log, current_samples as state
from .current_join import plan, send_window
from .current_reg import phase
from .current_tail import at_end
from .current_cut import measured
from .current_events import events
from .current_budget import segment
from .current_x import sites,scan
from .current_overlap import overlaps,totals,longest
import reloc_refill_check as linked


def verify_map(objdump,control,app,path):
    img,meta,pins,gates,_=cap.load(objdump,control,app)
    placed=linked.machine(img)
    sites(img)
    mapping=json.loads((path/'map.json').read_text())
    assert mapping['program']==meta and mapping['pins']==pins
    assert {int(k):v for k,v in mapping['guards'].items()}==placed[3]
    assert {int(k):v for k,v in mapping['watch'].items()}=={
        placed[-1][log.uart.REGULATE]:'regulator',placed[-1][log.uart.GRANT]:'heater'}
    report=mapping['report']
    assert report['pilotOnly'] is False and report['gateEntry']==gates['gateEntry']
    assert {int(k,16):int(v,16) for k,v in report['observers'].items()}==cap.site.sites(img)
    assert sha256((path/'loader.hex').read_bytes()).hexdigest()=='081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b'
    if app!=control:
        with ZipFile(app) as z:
            assert (path/'loader.hex').read_bytes()==z.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex')
    return placed


def check(d,placed,detailed=False):
    s=d['start']
    assert d['done'] and d['releaseProof'] is False and d['hold']==cap.p.ORIGIN
    assert s+340000<=d['stop']<=s+3400000
    assert sha256(json.dumps(d['states'],sort_keys=True).encode()).hexdigest()==(
        '40a55c6d057b6aef5d3dce7db758ab421925d00ffae1de3d584d91d00dd62e02')
    prefix=d['tx'][:d['states'][4]['tx']].encode('latin1')
    assert sha256(prefix).hexdigest()=='c61e9e2b68062ec85bbe28975fd82a961435e6460eee978e5864c2290a706323'
    data=log.bind(d,placed)
    depth,pubs,tx,rx,at,marks=log.ledger(data)
    checks=state.match(d,placed,linked.reloc_bound.cc.bookings,depth,tx,at)
    win=send_window(data,rx,tx,marks)
    guard=plan(data,pubs,marks)
    assert guard['retire59']<=d['stop']<=max(guard['retire59'],s+340000)+5
    longest(data,rx)
    worst=max((u-t,t) for t,u,v in rx['reads'])
    summary=dict(start=s,stop=d['stop'],checks=checks,window=win,plan=guard,
                exclusion=measured(data,rx,tx,win,guard),
                budget=segment(data,at,guard,win),
                txSites=scan(data,rx,tx,at,pubs),
                n57=at_end(data,rx,tx,at,guard,win),
                regulators=phase(data,rx,tx,at,win),
                maxUdr=worst,releaseProof=False)
    summary['overlaps']=overlaps(data,rx,tx,at,summary['regulators'])
    if detailed:
        summary['events']=events(d,rx,tx,at,marks,win,guard)
    return summary


def staged(path):
    late=json.loads((path/str(cap.LATE)).read_text())
    r,=[t for t,q in late['controllers'] if 144300000<t<cap.LATE]
    keys={cap.LATE,*(cap.EARLY+x for x in cap.FIRST),*(r+x for x in cap.REG),
          *(cap.ALIGNED+x for x in cap.IDLE)}
    assert len(keys)==16
    return keys


def cases(path):
    return {int(f.name) for f in path.iterdir() if f.name.isdigit()}


def audit(objdump,control,native,first,second=None,*,starts=None,detailed=False):
    if starts:
        assert second is None
        keys=set(starts)
        assert keys<=cases(first)
    else:
        assert second and first.resolve()!=second.resolve()
        keys=staged(first)
        assert keys==cases(first)==cases(second)
    placed=verify_map(objdump,control,native,first)
    if second:
        assert placed==verify_map(objdump,control,control,second)
    combined=sha256()
    rows=[]
    for s in sorted(keys):
        raw=(first/str(s)).read_bytes()
        if second:
            assert raw==(second/str(s)).read_bytes(),s
        d=json.loads(raw)
        assert d['start']==s
        summary=check(d,placed,detailed)
        summary['sha256']=sha256(raw).hexdigest()
        combined.update(raw)
        rows.append(summary)
        yield summary
    if second:
        totals(rows)
        assert combined.hexdigest()=='89ad7c16aa8e7fd70c2cb1b4982635038517a2744e975ecaa299aa0fafa9ba85'
    print('histories',len(keys),'paired',bool(second),'sha256',combined.hexdigest(),file=sys.stderr)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Active assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    for name in ('objdump','control','native','first'):
        arg.add_argument(name,type=Path)
    arg.add_argument('second',type=Path,nargs='?')
    arg.add_argument('--starts',type=int,nargs='+')
    arg.add_argument('--detailed',action='store_true')
    for row in audit(**vars(arg.parse_args())):
        print(json.dumps(row,sort_keys=True,separators=(',',':')),flush=True)
