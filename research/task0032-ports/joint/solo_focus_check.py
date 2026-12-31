"""Audit X44 contours from boot with an ACK delay or a single checksum fault."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_heated_check as warm,solo_focus_tx as tx

# Requested silence before N58, peak read age, empty slots at heater entries, reports.
PROFILES={'steady':(0,719,0,4),'pause':(32000000,617,14,3),
          'aligned':(31658019,817,14,3),'fault':(0,820,0,4)}
REPAIR='Error:Wrong checksum\r\n\r\nResend:91\r\nok\r\n'


def reports(d,first,fault):
    text=d['tx'][first['tx']:]
    if fault:
        assert text.count(REPAIR)==1 and 'ok 90\r\n'+REPAIR+'ok 91\r\n' in text
        d=dict(d,tx=d['tx'].replace(REPAIR,'',1))
    return warm.reports(d,first)


def heating(d,first,reads):
    bed=warm.bed
    both,state=bed.power(d)
    assert state(first['at'])[0]==6 and not any(state(d['states'][-1]['at']))
    assert all(state(t)[0]==6 for _,t,_ in reads)
    high=sum(state(t)==(6,6) for _,t,_ in reads)
    # The aligned run reaches a periodic update after both explicit shutdowns.
    # Require two further zero proposals, disabled masks and no positive renewal.
    active=d
    if d['focus']=='aligned':
        extra=d['controllers'][-1]
        assert d['commands'][-1]<d['offers'][-3][0]<extra[0]
        assert [x[1:] for x in d['offers'][-2:]]==[[0,0,0],[0,1,0]]
        for (off,*_),(cleared,mask) in zip(d['offers'][-2:],d['leaseMask'][-2:],strict=True):
            assert extra[0]<off<cleared and mask==0 and state(off)==(0,0)
        active=dict(d,controllers=d['controllers'][:-1],offers=d['offers'][:-2])
    stats=bed.overlap(active,state,shutdown=(0,1))
    assert stats['maxTxAtCli']==stats['nestedAtEC26']==stats['emptyAndE']==0
    return dict(**stats,highReads=high,bothHighCycles=both,overflow=bed.clocks(d))


def recovery(d,stats):
    # N91 is dispatched at index 83 after seven setup commands, never on the bad copy.
    lost=d['packets'][76][2]
    sync,replay,done=d['retry']
    assert lost<d['acks'][75][1]<stats['errorHead']<sync<replay<done
    assert d['commands'][82]<stats['errorHead']
    cursor=replay+64*640
    for i,(_,a,b) in enumerate(d['packets'][76:81],83):
        cursor+=b-a
        assert cursor<d['commands'][i]
    assert cursor==done
    def edges(a):
        e=sum(a<t<done and high for t,_,high,_ in d['extruder'])
        xy=sum(a<t<done and axis<2 and high for t,axis,_,high,*_ in d['pulses'])
        return xy,e
    assert edges(lost)==(417,36) and edges(replay)==(14,2)
    assert [r[1:] for r in d['temperatures'] if sync<r[0]<replay]==[[0,6,40,5]]*2
    return dict(repairClocks=done-lost,xyDuringRepair=edges(lost)[0],eDuringRepair=edges(lost)[1])


def starvation(d,stats):
    stop,=[r for r in d['retired'][:-1] if r[1]==0]
    t=stop[0]
    wire=d['packets'][43][1]
    assert d['packets'][42][2]<d['commands'][49]<stats['waitHead']<t<wire<d['commands'][50]
    assert stop[2:10]==[5134,194,717,164,-1,0,717,717]
    assert not any(t<end<=wire for end,_,_ in d['reads'])
    assert not any(t<u<=wire for u,*_ in d['pulses'])
    assert [(u-t,sign) for u,sign,high,_ in d['extruder'] if high and t<u<=wire]==[(355,-1)]
    assert d['checkpoints'][50][2:6]==[5134,194,717,163]
    assert 'ok 57\r\nwait\r\nok 58\r\n' in d['tx']
    return dict(emptyAt=t,beforeN58=wire-t)


def check(d):
    profile=d['focus']
    delay,age,empty,reports_expected=PROFILES[profile]
    fault=profile=='fault'
    if profile=='steady':
        warm.check(d)
    first=warm.common(d)
    assert d['hold']==d['acks'][38][1]+640==124379000
    assert d['packets'][43][1]==d['hold']+delay
    reads,wire=warm.wire(d,first['at'],delay=delay,damaged=fault)
    stats=dict(**wire,**reports(d,first,fault),**warm.motion(d,first['at']),
               **heating(d,first,reads),**tx.audit(d,first),wireBytes=len(reads))
    assert stats['jobMaxRx']==age and stats['empty']==stats['jobEmpty']==empty
    assert stats['reports']==reports_expected and stats['busy']==3
    assert stats['wait']==stats['drains']==int(bool(delay))
    assert stats['extrusion']['endDifference']==0
    assert not any(d['states'][-1][k] for k in ('queued','lines','e'))
    if delay:
        stats.update(starvation(d,stats))
    if fault:
        stats.update(recovery(d,stats))
    if profile=='aligned':
        assert stats['maxTxAtController']==17 and stats['afterIdleTx']==1617
    else:
        assert stats['afterIdleTx']==0
    return stats


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace directory with assertions enabled')
    root=Path(sys.argv[1])
    for name in PROFILES:
        data=json.loads((root/name).read_bytes())
        assert data['focus']==name
        print(name,json.dumps(check(data),sort_keys=True))
