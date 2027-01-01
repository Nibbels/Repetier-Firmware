"""X44 V1. How late can a TX selection leave three completions before ACK59?"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_check as focus, solo_focus_tx as uart, wait_powered
from joint.solo_focus_pins import PINS
from solo_joint_cpu import partition

FRAME, B_PERIOD = 640, 4096
RX_MIN, B_MIN = 66, 232  # linked vector minima in wait_ack.shortest
ACK = b'ok 59\r\n'


def required(last):
    """Minimum work outside RX and COMPB that excludes three more completions."""
    if type(last) is not int or last<0:
        raise ValueError('Expected nonnegative clocks to the last frame')
    end = last-2*FRAME
    if end<=0:
        return 0
    # Charge only events strictly inside (0,s). Both sources outrank TX.
    # Between successive charges, the slack increases one clock per tick.
    def slack(s):
        return s-(s-1)//FRAME*RX_MIN-(s-1)//B_PERIOD*B_MIN
    points = {end, *range(FRAME,end,FRAME), *range(B_PERIOD,end,B_PERIOD)}
    return max(map(slack,points))+1


def measured(d):
    stats = focus.check(d)
    assert d['focus']=='aligned' and stats['afterIdleTx']==1617
    rows = d['rows']
    start, = (t for t,n in d['controllers'] if n==17 and d['commands'][50]<t<d['commands'][51])
    hot,bed = [t for t,_,mask,q,en in d['temperatures']
               if start<t<d['commands'][51] and (mask,q,en)==(6,0,5)]

    # The publication of ACK59 precedes dispatch of N59. Test the actual
    # head writes and the LF on the wire, not the command timestamp alone.
    first = d['states'][4]
    raw = d['tx'][first['tx']:].encode('latin1')
    pubs,ends,stops,*_ = uart.trace(d['txevents'],first['at'],first['tx'],raw,
                                   [r for r in rows['26'] if r[1]>first['at']])
    i = raw.index(ACK)
    published = pubs[i][0]
    assert raw[i-18:i]==b'busy: processing\r\n'
    assert bytes(v for t,_,a,v,*_ in d['txevents'] if start<t<hot and a==uart.DATA)==raw[i-17:i]
    off, = (t for t in stops if start<t<hot)
    assert hot-off==1617 and pubs[i-1][0]<start<bed<published<d['commands'][51]
    wire = d['packets'][43][1]
    assert not any(wire<=t<published for key in ('extruder','pulses','book') for t,*_ in d[key])
    assert not any(wire<=t<published for _,t,_ in rows['21'])
    assert d['acks'][44]==[59,ends[i+len(ACK)-1]]
    assert d['packets'][49][:2]==[64,d['acks'][44][1]+FRAME]

    last = d['packets'][48][2]
    assert d['packets'][48][0]==63 and last-start==9770
    assert not any(last<t<=published for t,*_ in d['received'])
    assert not any(due<start<end for v in ('22','25') for due,*_,end in rows[v])
    rx = [r for r in rows['25'] if start<=r[0]<hot]
    assert [r[0] for r in rx]==list(range(last-15*FRAME,last+1,FRAME))
    assert all(r[-1]-r[1]>=RX_MIN for r in rx)
    pwm = [r for r in rows['22'] if start<=r[0]<hot]
    assert [r[0]-start for r in pwm]==[1359,5455,9551]
    assert all(r[-1]-r[1]>=B_MIN for r in pwm)
    # Check absence of a pending older RX or B at every actual TX selection.
    choices = [t for t,_,_ in d['txSelections'] if start<t<hot]
    assert len(choices)==18
    assert all(end<=s for s in choices for due,*_,end in rx+pwm if due<s)
    costs = Counter()
    for a,b,v in partition(rows,start,hot):
        costs[v]+=b-a
    assert costs=={0:6698,17:2492,22:861,23:80,25:1312,26:1319}
    return dict(entry=start,hot=hot,bed=bed,last=last-start,ackHead=published,
                ackLF=d['acks'][44][1],foreground=costs[0],txOff=off)


def check(path):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest()==PINS['aligned']
    data = measured(json.loads(raw))
    # wait_powered starts at the heater entry, 40 clocks before Timer1.
    # Its first TX is included. No RX or COMPB occurs in this prefix.
    prefix = min(wait_powered.predict(0,r,tx)['at']-40
                 for r in wait_powered.REP for tx in wait_powered.GAPS)
    need = required(data['last'])
    assert (prefix,need,need-data['foreground'])==(672,7169,471)
    assert data['foreground']+prefix>=need
    return dict(measured=data,required=need,preparedPrefix=prefix,foregroundMin=need-prefix,
                conditional=True,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the aligned trace with assertions enabled')
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
