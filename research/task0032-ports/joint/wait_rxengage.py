"""X44 #2995. Joint deadlines across the successful activation, before the first X pulse."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsettle as s, wait_rxwakesuccess as success, wait_rxmotionfg as active

BEGIN,END = 892000,965000
PINS = {
    'SETTLE':'5ec10edb069fc984ba8438bcb64d7ff4d5bf5d7a1cbcfa75aa2c85f463819a26',
    'WAKEPATH':s.PINS['WAKEPATH'],
    'WAKESUCCESS':'d6b3f38623bfb1594d7287e42072ba977b137d3f7e53540f22227e53fe4fa7ac',
    'MOTIONFG':'1c5447b760c9c38c5bba6204f94a13899da65cca79b8f8705ff4f94e7e3d40b7',
    'WAKEZ':'61c306a88eb6c510fdd1ee8cf334c886c774fef0631d641af185907b3e565739',
}
SLOT = 'aedd37f8dde1c7afc7f7932831d8c2182cf72d5dd9dfa0a19dc99c2e1e2843f4'


def geometry(raw):
    if sha256(raw).hexdigest()!=SLOT:
        raise ValueError('Expected published N15 with all slot bytes')
    row = json.loads(raw.split(b' ',1)[1])
    assert row['cut']==s.wake.CUT and row['slot']==20
    return success.period(bytes.fromhex(row['slotBytes']))


def fees(m,pending,armed,front):
    # No fresh compare after a completed activation in this window. A
    # foreground interrupted before success still has the null pointer.
    assert pending['fresh']==armed['fresh']
    return max(s.charge(m,s.fg.QUEUED,pending,pending),
               s.charge(m,s.fg.QUEUED,pending,armed),
               s.charge(m,front,armed,None))


def times(timer,window,armed):
    lag = timer['lag']
    ready = s.wake.horizon()['earliestReady']
    assert lag+armed['head']<2001 and timer['interval'][0]==2001
    assert timer['wall']+lag+161==timer['interval'][1]
    # The prefix through the decision is shared with the retry. Even
    # its complete bound suffices to exclude an earlier successful flag.
    assert armed['millis']==546<770
    lo = ready-lag-timer['wall']
    seen = ready+window['overflow']+1
    hi = seen+timer['interval'][1]
    wall = s.wall(armed['full'],9334)
    assert lag+wall+128<armed['top']<61000
    assert armed['period']==armed['top']+1
    first = [lo+armed['period'],hi+armed['period']]
    assert BEGIN+1919<lo and hi+lag+wall+1919<first[0]<first[1]<END
    return dict(flag=[lo,hi],clockVisible=seen,wall=wall,returned=hi+lag+wall,firstX=first)


def region(prior,prices):
    assert prior['lastEnd']>BEGIN+1919
    b,o = s.cal.calendar(end=END)
    assert max(f for _,f,t in b if f<BEGIN)+prior['window']['compb']<BEGIN
    assert max(f for _,f,t in o if f<BEGIN)+prior['window']['overflow']<BEGIN
    b = [(f,t) for i,f,t in b if f>=BEGIN]
    o = [(f,t) for i,f,t in o if f>=BEGIN]
    assert max(t for f,t in b)==339 and {t for f,t in o}=={80}
    assert [f-64 for f,t in b if f%s.poll.WRAP==s.v.BP]==[f for f,t in o]
    assert max(t for f,t in b if f%s.poll.WRAP==s.v.BP)==270
    return s.envelope(prices,339,350)


def run(traces,slot,*paths):
    if not __debug__:
        raise ValueError('Enable assertions')
    prior,info,report,fg,z = [s.load(name,f.read_bytes(),pin)
                              for (name,pin),f in zip(PINS.items(),paths,strict=True)]
    pending,armed = info['paths']['retry'],report['path']
    assert geometry(slot.read_bytes())==armed['top']==47338
    assert z['positions']==1403 and z['join']==0x8d and pending['millis']==armed['millis']==546
    curve = tuple(t for t,_ in fg['curves']['queued'])
    assert curve==active.CURVES['queued']
    prices = [fees(k,pending,armed,curve) for k in range(5)]
    window = region(prior,prices)
    timer = times(prior['timer'],window,armed)
    end = timer['firstX'][0]-1
    limit = end-1919
    observed = s.packets(traces,limit,35)
    assert observed==(462,931898,966023)
    return dict(build=2995,start=BEGIN,through=end,lastEnd=limit,window=window,
                timer=timer,observed=observed,conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXENGAGE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
