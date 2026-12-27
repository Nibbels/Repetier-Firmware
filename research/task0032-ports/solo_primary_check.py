"""Reconcile local XY shortcuts using the same fixed windows as the controls."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_primary_run import cfg,group,IMAGES
from solo_group_feed_check import inspect,Clock,inspect_long
from solo_group_check import audit


def sites(objdump,folder,name):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        assert group.identify(folder)==name
    with patch.dict(cfg.TEXT,{1:IMAGES[name][1:]}):
        ins=cfg.read(objdump,folder,1)
    # The observer supplies the PC following the four-byte queue STS.
    targets={}
    for pc,(size,op,ops) in ins.items():
        if op=='sts' and ops.startswith('0x168F, '):
            assert size==4 and '<PrintLine::queue+0xa2c>' in ops
            register=ops.split(';')[0].strip().split(', ')[1]
            if register!='r1':
                assert register in ('r24','r25') and register not in targets
                targets[register]=pc+size
    pair=targets['r25'],targets['r24']
    assert pair=={'plain':(0x1707a,0x28484),'prefix':(0x2709c,0x155a0),
                  'lead':(0x27a6a,0x24d28),'both':(0x27a6a,0x24d28),
                  'growth':(0x1707a,0x284a8),'xygrowth':(0x297e0,0x23bdc)}[name]
    return dict(publish=pair[0],retire=pair[1])


def intervals(d,out):
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][1000:-1000]
    clock=Clock(d['rows'])
    assert len(x)==10191
    tails=[]
    entries=[]
    for a,b in zip(x,x[1:]):
        i=clock.irq(a)
        assert i+1==clock.irq(b) and b-a>=1072
        tails.append(clock.own(a,clock.calls[i][-1]))
        entries.append(clock.own(clock.begin[i+1],b))
    own=list(map(sum,zip(tails,entries)))
    assert sum(own)==out['core']['own']
    return dict(entry=sum(entries),tail=sum(tails),minimum=min(own),
                frequent=Counter(own).most_common(3),over=sum(own)-1072*10190)


def read(folder,name='wet'):
    return json.loads((folder/(name+'.json')).read_bytes())


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in IMAGES:
        raise SystemExit('Supply plain|prefix|lead|both OBJDUMP build-dir ramp-dir long-dir 0-dir 275-dir')
    name=sys.argv[1]
    objdump,folder,ramp,long,zero,pause=(Path(x).resolve() for x in sys.argv[2:])
    linked=sites(objdump,folder,name)
    ref=read(zero)
    for ms,d in ((0,ref),(275,read(pause))):
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        print('FEED',json.dumps(inspect(d,ms,ref,**linked)),flush=True)
    for case in ('dry','wet','split'):
        d=read(ramp,case)
        if name=='prefix' and case=='split':
            pair=d['tie']
            assert (pair['at'],pair['old'],pair['counter'],pair['ocr'])==(121559921,109,110,112)
            assert [pair[k]-pair['at'] for k in ('change','clear','next')]==[22,24,192]
            assert pair['histories']==[[dict(bit=2,firstPending=pair['at'],cycle=t,reason='W1C')]
                                       for t in (pair['at'],pair['clear'])]
        else:
            assert 'tie' not in d
        print('RAMP',json.dumps(audit(d,case,1)),flush=True)
    d=read(long)
    report=inspect_long(d)
    report.update(intervals(d,report))
    print('LONG',json.dumps(report))
