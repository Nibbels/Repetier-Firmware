"""X44 #3007/#1443. Idle correction envelope and the ten actual M400 tails.
Inputs: Arduino ZIP, native ZIP, V1 pilot directory, V1 native directory, CLOCK.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_held as h
import reloc_resume as r
import reloc_tail_queue as tail

NAMES=('HAL.cpp StepExecutor.cpp ZMotion.cpp ZMotion.h CmpCadence.h ComparePhaseClock.h '
       'CompareDeadline.h Printer.cpp Commands.cpp ExtrusionOutput.h').split()
PIN='23f79bcfce87659018b7f154b904a1b948de73cf1305336fff230cf788a10339'


def sources(path):
    with TemporaryDirectory() as tmp,ZipFile(path) as z:
        digest=sha256()
        for name in NAMES:
            label,body=z.read(h.BOARD+'/build/sketch/'+name).split(b'\n',1)
            assert label.startswith(b'#line 1 ')
            digest.update(name.encode()+b'\0'+sha256(body).digest())
            (Path(tmp)/name).write_bytes(body)
        assert digest.hexdigest()==PIN
        exe=Path(tmp)/'idle'
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-I',tmp,
                        str(Path(__file__).with_suffix('.cpp')),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)


def bound():
    gap=max(3001,h.H+160+1)
    first=51017+gap+h.H
    debt=65535+gap
    assert (gap,first,debt)==(42661,136178,108196)
    # The correction period and the next foreground test are separate.
    for n in (0,1,2,128):
        print('Z',n,first*n,first*n+(debt if n else 0))
    def release(m):return 18530+(m-1)*6922 if m else 0
    assert list(map(release,[0,1,2,6,10,71]))==[0,18530,25452,53140,80828,503070]


def finish(d,v2):
    if v2:
        t,old,new,pc=d['depths'][-1]
        assert [old,new,pc]==[1,0,0x31eae]
        m400,m114=d['commands'][-3:-1]
        target=[7802,0,254,896]
        count=2
    else:
        t,*last=d['retired'][-1]
        assert last==[0,5054,194,2560,843,-1,0,2560,2560,0,0,0]
        m400,m114=d['commands'][-4:-2]
        target=[5054,194,2560,842]
        count=1
    assert m400<t<m114 and d['checkpoints'][-2 if v2 else -3][1:6]==[m114,*target]
    assert all(not x['terminal'] and not x['loss'] for x in d['states'])
    assert d['rows']['25'][-1][-1]<t and d['pulses'][-1][0]<t
    assert d['finalE']==target[3] and d['states'][-1]['z'][-2:]==([-2,-2] if v2 else [0,0])
    last_z=max(u for u,axis,_,high,*_ in d['pulses'] if high and axis==2)
    a=[row for row in d['rows']['21'] if row[-1]>t]
    pulses=[row for row in d['extruder'] if row[0]>t]
    assert len(a)==count+1 and len(pulses)==2*count
    for i,(u,s,e) in enumerate(a[:-1]):
        rise,fall=pulses[2*i:2*i+2]
        assert t<u<=s<rise[0]<fall[0]<e<a[i+1][1]
        assert rise[1:3]==[-1,True] and fall[1:3]==[-1,False] and fall[0]-rise[0]==31
    assert a[-1][-1]-a[-1][1]==145 and a[-1][-1]<m114
    timer=d['rows']['17']
    i=bisect_right(timer,[t,float('inf')])-1
    j=bisect_right(timer,[m114,float('inf')])
    assert timer[i][1]<t<timer[i][2] and i+1<j<len(timer)
    # Include the next flag, even if it is after the dispatch of M114.
    checks=[]
    for (f,_,end),(g,s,e) in pairwise(timer[i:j+1]):
        assert end<g<=s<e<=g+h.H and s-g<=2500 and g-f>s-g+404
        assert g-f<=42661 and e-g<=h.H
        checks.append((g-f,s-g,e-g,g-f-(s-g+404)))
    assert timer[i][2]<pulses[0][0]
    return (t-last_z,pulses[-2][0]-t,a[-1][-1]-t,m114-t,
            max(row[0] for row in checks),max(row[2] for row in checks),min(row[3] for row in checks))


def run(args):
    assert [sha256(p.read_bytes()).hexdigest() for p in (args.arduino,args.native_zip)]==list(r.FINAL)
    h.demand(args)
    h.check_remaining()
    sources(args.arduino)
    bound()
    p,q=map(h.six.files,(args.pilot,args.native))
    for files in (p,q):h.six.digest(files)
    for name in h.six.PROFILES:
        raw=p[name].read_bytes()
        assert raw==q[name].read_bytes()
        print(name,*finish(json.loads(raw),False))
    digest=sha256()
    for ms in r.PINS:
        raw=(args.clock/(str(ms)+'.json')).read_bytes()
        digest.update(sha256(raw).digest())
        d=json.loads(raw)
        tail.check(d,ms)
        print(ms,*finish(d,True))
    assert digest.hexdigest()==tail.SHA


if __name__=='__main__':
    if not __debug__:raise SystemExit('Active assertions required')
    arg=ArgumentParser()
    for k in ('arduino','native_zip','pilot','native','clock'):arg.add_argument(k,type=Path)
    run(arg.parse_args())
