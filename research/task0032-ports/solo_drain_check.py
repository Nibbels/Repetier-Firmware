"""Audit protected planner reads, cadence, stream, reversal and CPU service."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
import runpy
import tempfile
from unittest.mock import patch
import solo_reserve_check as checks
from solo_drain_run import IMAGES, SITES, STARTS
from solo_clock_feed_check import filename, slack

RECORDS={
    'latch':'33393042211236c4b2cd941307b1ccc5a63b1374a4fd27f08589cee32570de7b',
    'flow':'8d2a5e463b5108f10590355ada91a9117344c40065ef7ceffc75ef75a3afc8d0',
    'window':'3459e534705c96c0ed12170bd726c7ed77d6d16708f349fc05234738e73b5983',
    'drain':'5b61a4dd2aa8a9836875c59756341fac54f44f3e787ab40207afb77c5787273a',
}


def ceiling(n,q,rate,count,name):
    assert name in IMAGES
    return checks.checks_original(n,q,rate,count)


def rates(d,name):
    # Recover the entry handed to Advance on each retirement at depths
    # 10 through 4. Join to the newest publication of that physical slot.
    rows=[]
    for t,q,b,_ in d['depths']:
        if not (d['before']<t<d['packets'][223][1] and q>b and 4<=b<=10):
            continue
        _,rate,addr,_=next(r for r in d['rates'] if r[0]>t)
        command=next(r for r in reversed(d['rateTrace']['pub']) if 0xc63+r[2]*65==addr and r[0]<t)
        rows.append((b,command[1],command[4],rate))
    maximum,lower={'drain':(6089,5328),'window':(6089,5353),
                   'flow':(6085,5349),'latch':(6152,5384)}[name]
    assert rows==[(b,238-b,maximum,maximum if b==10 else lower) for b in range(10,3,-1)]
    return rows


def verify(d,ref,ms,linked,guards,name,pc,timing):
    assert name in IMAGES and 'maskedCompare' not in d
    assert d['before']==ref['before'] and d['ms']==ms
    assert d['packets'][223][1]==d['before']+ms*16000
    basic=checks.checks.inspect

    def full(*args,**kwargs):
        s=basic(*args,**kwargs)
        checks.checks.test(d,s)
        return s

    report=StringIO()
    with patch.object(checks.checks,'inspect',full),redirect_stdout(report):
        probe(d,ref,ms,linked,guards,name,pc,timing)
    result=json.loads(report.getvalue())
    if ms!=500:
        assert not result['empty']
        result['events']=slack(d,result['events'])
    if ms==275:
        result['activation']=rates(d,name)
        expected={'drain':(9,6011,6942),'window':(9,7566,6959),
                  'flow':(8,5943,7267),'latch':(19,49228,49145)}
        assert (result['reverse'],*(e[3] for e in result['events']))==expected[name]
    if 'pauseTicks' in d:
        assert not result['cuts'] and all(event[-1]>0 for event in result['events'])
    print(json.dumps(result),flush=True)


def digest(files):
    return sha256(b''.join(sha256(f.read_bytes()).digest() for f in sorted(files))).hexdigest()


def check(objdump,folder,records,booking):
    with patch.dict(checks.group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=checks.group.identify(folder)
    files=list(records.glob('*.json'))
    names=['wet.json','pause200.json','pause275.json','pause500.json']
    starts=() if name=='drain' else STARTS
    assert {f.name for f in files}==set(names)|{filename(t) for t in starts}
    assert digest(files)==RECORDS[name]

    def inspect(d,ref,ms,*args):
        verify(d,ref,ms,*args)
        if ms==275:
            for t in starts:
                alt=json.loads((records/filename(t)).read_bytes())
                assert alt['pauseTicks']==t and alt['ms']*16000==t
                verify(alt,ref,alt['ms'],*args)

    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for key in names:
            (tmp/key).symlink_to(records/key)
        with patch.dict(checks.RECORDS,{name:digest(tmp.glob('*.json'))}),patch.object(checks,'inspect',inspect):
            checks.check(objdump,folder,tmp,booking)
    print(name,len(files),'total complete histories, releaseProof=False')


def inventory(checkout,folder):
    from solo_cruise_inventory import Local, BOARD
    with patch.dict(checks.group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=checks.group.identify(folder)
    tools=checkout/'tools'
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    result=irq['inventory'](Local(folder),BOARD,constant_pwm=True,timer1_budget=True)
    t=result[17]
    budget=t['conditionalOwnCpuBudget']
    assert name=='latch' and t['states']==39037
    assert budget['closedConditionalGraph'] and budget['pathBudget']['closedConditionalPaths']
    assert budget['bodyUpperCyclesByAssumedMaxGroup']['1']==13057
    print(name,'conditional Timer1 states',t['states'],'releaseProof=False')


probe=checks.inspect
if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit('Supply OBJDUMP build-dir run-dir booking.json or --inventory checkout build-dir')
    with patch.dict(checks.IMAGES,IMAGES),patch.dict(checks.SITES,SITES),patch.object(checks,'ceiling',ceiling):
        if sys.argv[1]=='--inventory':
            inventory(*(Path(x).resolve() for x in sys.argv[2:]))
        else:
            check(*(Path(x).resolve() for x in sys.argv[1:]))
