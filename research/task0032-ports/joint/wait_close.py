"""X44. Intersect the prior stationary Timer1 return with the three entry cases."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_return as ret, wait_settle as settle

span = settle.span
PIN = '980199c61dd4572b5bb26a10465baa7823b8675c304e4b47691bbefc70d5da1e'
ARM = '09a583058de7f17f709dc7df0eda825c11b29844be5d5237d65dba218c8c7f9e'
D,B,O,R = 183,423,111,82
FRAME,START = 640,608
FIRST,OPEN,TAIL = 209,36,207
SAMPLE = 163


def uart(b,tx=84):
    """Stop just before the first excess RX/TX or the last opening."""
    if type(b) is not int or b not in (0,1) or tx not in (74,84):
        raise ValueError('Expected zero or one B, normal or marker TX')
    rx,send = 4,2+b
    prefix = D+OPEN+b*B+rx*R+send*tx
    # Three completed bytes imply the shift register is occupied.
    # With two, the first new completion may be immediate.
    next_rx = min((rx-2)*FRAME,START+(rx-3)*FRAME)
    # The first writing TX can only follow D. Even a final empty
    # vector requires UDR to have moved into the shift register.
    next_tx = D+(send-1)*FRAME
    assert prefix<min(next_rx,next_tx)
    return dict(rx=rx,tx=send,latest=prefix,nextRx=next_rx,nextTx=next_tx,
                matchBy=prefix-OPEN+TAIL+SAMPLE)


def coarse(tx=84):
    """No other A can precede the immediate next Timer1 match."""
    if tx not in (74,84):
        raise ValueError('Bad TX cost')
    seats = len(ret.PLACES)-1
    assert seats==16 and O>=max(tx,R) and B>=O
    # At most one outstanding flag and one more arrival per timer
    # before the first repetition. Count all 16 remaining positions.
    total = D+2*B+2*O+(seats-4)*max(tx,R)
    admission = OPEN+total
    match = TAIL+SAMPLE+total
    assert admission<match<min(2744,4096,16384)
    assert 119+41*64+1==2744  # direction-to-next-A floor, even without vector entry
    assert max(1001-391,SAMPLE)<match
    return dict(seats=seats,lastOpening=admission,matchBy=match)


def carry():
    # The last three open boundaries before releasing the lead. A
    # is off there. An O cannot lose all three selections to B.
    assert 4+2*B<4096
    # The new D is due no later than 193 clocks after first opening
    # even if we give no credit for the instructions since TCNT0.
    # An ISR straddling this flag can run to its end, then at most
    # the 36 clocks of the full open interval until the winning slot.
    overflow = 4+3*B+FIRST+3*64+1+B+OPEN
    # If B is still pending after D, it could not have been waiting
    # at L. From its arrival only a single lower service can finish.
    pwm = B+FIRST+OPEN+1
    assert (overflow,pwm)==(2134,669)
    return dict(overflow=overflow,pwm=pwm)


def bound(k,tx=84):
    if k not in (15,16):
        raise ValueError('Expected the next match at 15 or 16')
    grid = span.Z.grid()
    match = span.MATCHES[k]
    prev = max(t for t in grid['pwm'] if t<match)
    limit = coarse(tx)['matchBy']
    age = carry()
    assert match-limit-grid['overflow']>age['overflow']
    assert grid['overflow']+16384>match
    # Only the last B could survive to the window after D. If due
    # before D it can be at most 669 clocks old. If due after D,
    # its occurrence supplies an even stronger lower age for D.
    assert match-limit-(prev-4096)>age['pwm'] and prev+4096>match
    need = match-prev-age['pwm']
    one,none = uart(1,tx),uart(0,tx)
    assert need>one['matchBy']
    return dict(match=match,b=prev,withBAtLeast=need,withBAtMost=one['matchBy'],
                afterReturn=1001-391,withoutBAtMost=none['matchBy'],
                latest=max(1001-391,none['matchBy']))


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    a = settle.bounds()
    assert span.PRICE['D']==D and span.s.BMAX==B and span.Z.O==O and span.Z.R==R
    assert span.s.F==FRAME and span.s.TX==74
    assert (ret.PLACES[-1],ret.clock()['untilCompare'])==(OPEN,SAMPLE)
    rows = {k:bound(k) for k in (15,16)}
    cases = []
    for r in a['paths']:
        k = r['entry']
        margin = r['age']-rows[k]['latest']
        assert margin>0
        cases.append(dict(entry=k,remaining=r['pending'],history=r['path'],
                          required=r['age'],margin=margin))
    assert len({(r['entry'],r['remaining']) for r in cases})==3
    assert [r['margin'] for r in cases]==[37,478,3038,478]
    return dict(coarse=coarse(),carry=carry(),cuts=rows,cases=cases,
                tx={t:[uart(b,t) for b in (0,1)] for t in (74,84)},
                conditional=True,immediate=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


def combine(timer,release):
    digest = ret.clear.wait_replay.digest
    assert digest(timer)==PIN and digest(release)==ARM
    data = timer['returnPath']
    assert data['places']==list(ret.PLACES) and data['release']==FIRST
    assert data['untilRead']==TAIL and data['prefix']==391 and data['clock']==ret.clock()
    assert release['proof']['paths']==settle.bounds()['paths']
    assert timer['builds']==release['builds']==list(ret.pair.ORDER)
    return dict(builds=timer['builds'],timer=PIN,release=ARM,**bounds())


def check(root,*paths,jobs=4):
    return combine(ret.check(root,*paths,jobs=jobs),settle.check(root,*paths,jobs=jobs))


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
