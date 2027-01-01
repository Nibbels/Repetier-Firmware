"""Filter actual UDRE selections, including other ACKs after the two N58 probes."""
from bisect import bisect_right as count

from .current_capture import CUT
from .current_reg import wire
from .current_samples import decoded

PRODUCTIVE,IDLE=0x2c07a,0x2c49e


def sites(img):
    for pc in (PRODUCTIVE,IDLE,0x2bcb0):
        assert img.code[pc][:2]==(2,'cli') and img.flash[pc:pc+2]==b'\xf8\x94'


def scan(d,rx,tx,at,pubs):
    choices=[(t,pc) for t,pc,outer in d['txSelections'] if t>=CUT and outer==17]
    picked=[(t,pc) for t,pc in choices if pc in (PRODUCTIVE,IDLE)]
    if d['start']!=144812601:
        assert not picked
        return dict(nested=len(choices),matches=[])
    t=146424939
    assert picked==[(t,PRODUCTIVE)]
    sample,=[x for x in d['samples'] if x['event']=='tx' and x['t']==t]
    assert sample['irq']==[17,26] and sample['motion']==26
    assert sample['z']==[717,717,0,0,0] and sample['timsk0']==5
    e=decoded(sample)
    assert (sample['net'],e['pending'],e['lead'],e['pin'],e['correction'])==(172,0,5,1,0)
    assert e['wait']==0 and e['interval']==36
    timer,=[row for row in d['rows']['17'] if row[1]<t<row[-1]]
    assert [a-t for a in timer]==[-1620,-1306,287]
    edges=[row[:4] for row in d['pulses'] if timer[1]<=row[0]<timer[-1]]
    assert edges==[[t-642,0,True,True],[t-394,0,True,False]]
    assert d['retired'][44][0]<t<d['retired'][45][0]
    assert pubs[59][-1][0]<d['retired'][44][0]
    assert not any(timer[1]<=r[0]<timer[-1] for r in d['book'])
    assert not any(t<=r[0]<=t+4084 for name in ('temperatures','controllers') for r in d[name])
    assert not any(t<=r[1]<=t+4084 for r in d['rows']['21'])
    assert min(u-t for u,q in d['controllers'] if u>t)==58539
    old=at(t)
    assert not old['fifo'] and old['lines']==1 and old['pending']==3
    assert bytes.fromhex(old['tx'])==b'5\r\n' and bytes.fromhex(old['hardware'])==b'8'
    left=rx['loc'].index((86,1))
    assert rx['raw'][left:left+76].hex()==old['rx'] and rx['loc'][left+75]==(89,19)
    assert rx['enter'][85-15]==t-2860 and d['acks'][85-15]==[85,t+2560]
    services=[z for z in tx['services'] if t<=z[0]<t+4084]
    assert [(z[0]-t,z[3]-t,z[4]-t,z[5]) for z in services[:3]]==[
        (0,74,42,53),(640,714,682,13),(1282,1356,1324,10)]
    first=count(tx['writes'],t)
    assert tx['ends'][first:first+3]==[t+1280,t+1920,t+2560]
    assert len(services)==4 and services[3][0]==t+1920 and services[3][3]==t+1981 and services[3][5] is None
    assert d['packets'][90-15][1]==t+3200
    data=wire(rx,t,t+4480)
    assert [(r[0],r[1],*[a-t for a in r[3:8]]) for r in data]==[
        (90,1,3840,3840,3873,3895,3922),(90,2,4480,4480,4513,4535,4562)]
    assert count(rx['ends'],t)==left+76
    return dict(nested=len(choices),matches=[dict(t=t,pc=hex(PRODUCTIVE),old=old,
                e=e,timer=timer,x=edges,tx=services,rx=data,lf85=t+2560,start90=t+3200)])
