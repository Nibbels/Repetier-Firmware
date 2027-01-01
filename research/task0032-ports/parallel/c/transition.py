"""Reproduce the V1 observations near N57 and M400 from the two refill histories."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import binary_floor, transport, windows_ack

EARLY = 144000000
LATE = 146001721
PINS = {EARLY:'43641a8784050942f293efcfbe9e39b27e676fb5d90878fd293ffc65fa2dbe64',
        LATE:'8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4'}
FLOORS = {58:(4480,5474,5536,10016),59:(16640,17791,17853,22333)}


def verify(d):
    summary, events = transport.ledger(d)
    zero = summary['start']
    binary_floor.compare(d,FLOORS)
    ack = windows_ack.trace(d)
    state = summary['snapshots']
    assert state['start']['motion'] and not any(state['start'][k] for k in
            ('fifo','hardwareRx','unread','txRing','txHardware'))
    last = max(r[-1] for r in d['rows']['26'] if r[1]<zero)
    assert last == 140846273
    assert summary['replies'][1] == ['wait',140842949,140843458,140845632,140846852]
    # The next ACK grants one additional complete packet. A wait grants none.
    rx, tx, commands = (events[k] for k in ('rx','tx','commands'))
    initial = [r for r in rx if 58<=r[0]<=63]
    assert len(initial) == 102 and all(r[4]==zero+640*i for i,r in enumerate(initial,1))
    assert ack['end63']==65280 and ack['actualStart64']==max(65280,ack['lf59']+640)
    assert commands[64-15][1]-zero == ack['actualStart64']
    at = state['n57']['at']
    before = [r for r in rx if r[4]<=at]
    after = [r for r in rx if r[4]>at]
    queued = [r for r in tx if r[1]<=at<r[5]]
    in_flight = [r for r in tx if r[4]<=at<r[6]]
    assert len(queued)==state['n57']['txRing'] and len(in_flight)==state['n57']['txHardware']
    near = [r for r in d['temperatures'] if zero-32000 <= r[0] <= commands[63-15][7]]
    last_old = max(t for t,sign,high,_ in d['extruder'] if high and t<=at)
    next_e = min(t for t,sign,high,_ in d['extruder'] if high and t>at)
    latest = max(rx,key=lambda r:r[8]-r[7])
    assert latest[:2] == [230,1]
    m400 = commands[229-15]
    assert latest[7] < latest[8] and m400[7] < m400[8] < latest[8] < commands[230-15][7]
    summary.update(lastTxReti=last,previousRx=before[-1],nextRx=after[0],
                   txHardwareAt57=[r[0] for r in in_flight],txRingAt57=[r[0] for r in queued],
                   peakAgeThrough63=max((r[6]-r[4],r[:2]) for r in initial),
                   nearestE=[last_old,next_e],grantsNear=near,oldestByte=latest,
                   m400=m400,ack=ack)
    assert ack['middle']==[s.decode() for s in (windows_ack.TEMP[:-2], windows_ack.BUSY[:-2])]
    assert state['accept59']['unread']==76 and not near
    if zero==EARLY:
        assert at == 145858763 and summary['stats']['n57'][1:] == [28,5134,194,717,169,0,6,717,717,0,0,0]
        assert state['start']['motion']==3 and state['n57']['unread']==95
        assert before[-1][:2]==[92,19] and after[0][:2]==[93,1] and not queued and not in_flight
        assert initial[0]==[58,1,131,144000000,144000640,144000737,144000770,144000792,144005342]
        assert summary['peakAgeThrough63']==(381,[61,10])
        assert max(rx,key=lambda r:r[6]-r[4])[:2]==[129,5]
        assert [144149042,144149042,144150961] in d['rows']['17']
        assert [144150848,144150962,144151193] in d['rows']['21']
        assert [144151077,-1,True,53] in d['extruder']
        assert [144150804,3,5054,194,561,160,-1,0,561,563,0,-2,-2] in d['retired']
        assert [r[0] for r in d['pulses'] if r[1]==2 and r[3] and 145374678<=r[0]<=at]==[145425915,145477832]
        assert min(t for t,*_ in d['book'] if t>144150804)==145422769
        assert commands[59-15][6] < 144098904 < 144110862 < 144111258 < 144149042
        assert ack['actualStart64']==76421 and ack['idle']==1839
        assert summary['stats']['layer4']==[64,11] and summary['stats']['drains']==0
    elif zero==LATE:
        assert at == 146026834 and summary['stats']['n57'][2:] == [5134,194,717,163,0,0,717,717,0,0,0]
        assert before[-1][:2]==[60,13] and after[0][:2]==[60,14] and not near
        assert state['n57']['unread']==32 and state['n57']['fifo']==1
        assert len(queued)==16 and [r[0] for r in in_flight]==[32,66]
        assert (last_old,next_e)==(146026421,146183092)
        assert [146026112,146026306,146026537] in d['rows']['21']
        assert [146024519,146024519,146027069] in d['rows']['17']
        assert [146026041,146026539,146026621] in d['rows']['25']
        assert [146026623,146026623,146026697] in d['rows']['26']
        assert initial[37][0:2]==[60,12] and initial[37][6]==146026572
        assert not any(at<=t<146159101 for t,*_ in d['book'])
        assert min(t for t,*_ in d['book'] if t>at)==146159101
        assert commands[58-15][7] < initial[25][4] < initial[25][7] < at < initial[25][8]
        assert commands[59-15][3] > at and state['accept59']['unread']==76
        assert summary['stats']['layer4']==[71,18] and summary['stats']['drains']==1
    else:
        raise ValueError('Unpinned start')
    return summary


def prefix(a,b):
    """Compare recorded events before the first differing RX completion."""
    assert [int(d['focus']) for d in (a,b)] == [EARLY,LATE]
    cut = EARLY+640
    assert a['packets'][:43]==b['packets'][:43] and a['acks'][:43]==b['acks'][:43]
    assert a['packets'][42][0]==57 and a['packets'][43]!=b['packets'][43]
    for key in ('mode','external','bank','hold','sender'):
        assert a[key]==b[key], key
    for key in ('received','reads','pulses','extruder','book','retired','guards',
                'depths','storage','temperatures','grants','bedGrants','controllers',
                'txevents','offers','controls','switches','x44','x4','x10'):
        assert [r for r in a[key] if r[0]<cut]==[r for r in b[key] if r[0]<cut], key
    for key in ('published','checkpoints'):
        assert [r for r in a[key] if r[1]<cut]==[r for r in b[key] if r[1]<cut], key
    assert [t for t in a['commands'] if t<cut]==[t for t in b['commands'] if t<cut]
    for k in a['rows']:
        assert [r for r in a['rows'][k] if r[-1]<cut]==[r for r in b['rows'][k] if r[-1]<cut], k
    assert a['received'][:857]==b['received'][:857]
    assert a['reads'][857]==[cut,144000770,131] and b['reads'][857]==[LATE+640,146002396,131]
    assert a['pulses'][:24056]==b['pulses'][:24056]
    assert [d['pulses'][24056][0] for d in (a,b)]==[144008157,144008074]
    assert a['extruder'][:442]==b['extruder'][:442]
    assert [d['extruder'][442][0] for d in (a,b)]==[144054601,144053620]
    return dict(firstDifferentRx=858,firstDifferentPin=24057,firstDifferentE=443)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit(__doc__)
    pair = {}
    for name in sys.argv[1:]:
        data = Path(name).read_bytes()
        raw = json.loads(data)
        result = verify(raw)
        pair[result['start']] = raw
        assert sha256(data).hexdigest()==PINS[result['start']]
        print(json.dumps(result,sort_keys=True))
    if len(pair)==2:
        print(json.dumps(prefix(pair[EARLY],pair[LATE])))
