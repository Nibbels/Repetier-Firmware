"""X44 #2995. Joint RX with a COMPA selection on every waiting interval in N16."""
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakehot as hot, wait_rxn16 as n

s,v,p = hot.s,hot.v,hot.p
A,GAP = 231,2470
SERVICE = dict(compa=1118,compb=1436,overflow=1521)
FIRST = (4409339,4465302,4532120,4598089)
PINS = {
    'BRAKEEND':'04d56272b316a3cda37a4e3b4a42031a15af738a1c8954e7dc3aee15b22797bd',
    'JOINCUT':'da3736bb11c3db74274e205bcfae8a8255279462853e92a7105a043e99897dee',
    'BRAKEGRID':hot.PINS['BRAKEGRID'],
    'N16':'47033cd67f4706e5a43cebc7c6e63568763620d4314c5f21072bb255c817dc6a',
}


def charge(m,front,old,fresh):
    """Same selection cost as settle.charge, extended by one displacement."""
    if type(m) is not int or not 0<=m<=5 or len(front)<=m:
        raise ValueError('Expected zero to five displacements')
    if fresh and (fresh['minimum']<=m or len(fresh['fresh'])<=m):
        raise ValueError('A fresh timer might return or lacks prices')
    if old and min(len(old[k]) for k in ('old','ret'))<=m:
        raise ValueError('Missing old prices')
    if m<=4:
        return s.charge(m,front,old,fresh)
    tail = old['ret'][:m+1] if old else (0,)
    via = max(a+front[j]+(fresh['fresh'][m-i-j] if fresh else 0)
              for i,a in enumerate(tail) for j in range(m-i+1))
    return max(old['old'][m],via) if old else via


def costs(paths,curve,both=False):
    """The RX proof excludes joint old and fresh Timer1. Timer0 need not."""
    group = list(paths.values() if isinstance(paths,dict) else paths)
    if not group or type(both) is not bool:
        raise ValueError('Expected Timer1 paths and a Boolean overlap parameter')
    pairs = [(old,new) for old,new in product([None,*group],repeat=2) if both or not (old and new)]
    return [max(charge(m,curve,a,b) for a,b in pairs) for m in range(6)]


def reads(prices,one,pair):
    """The single A also covers a partial A at the left edge."""
    if len(prices)!=6 or not 0<one<=pair or p.TAIL-v.READ+A>=GAP:
        raise ValueError('Missing opening prices or possible second COMPA')
    result = []
    for k in range(3):
        work = max(prices[k+i+j]+i*A+t for i in range(2) for j,t in enumerate((0,one,pair)))
        read = s.TX+work+v.READ+k*v.RX
        if read>min(s.poll.LIMIT+k*v.FRAME,p.TAIL):
            raise ValueError('Insufficient RX margin',k,read)
        result.append(read)
    return result


def packet(first,until,prices,service=SERVICE):
    """Until is the first excluded instant. Include all old B/O flag dates."""
    carry,span = p.horizon(service)
    last = hot.last(first)
    if last+p.TAIL>=until:
        raise ValueError('New motion class possible')
    flags = hot.grid.calendar(first-carry,last+hot.selection())
    one,pair = p.bounds(flags,span)
    return dict(first=first,last=last,one=one,pair=pair,byRun=reads(prices,one,max(one,pair[-1])))


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Assertions required')
    prefix,cut,grid,steps = [s.load(name,f.read_bytes(),pin)
            for (name,pin),f in zip(PINS.items(),reports,strict=True)]
    assert prefix['observed']==[946,4364786,FIRST[0]] and cut['cut']['at']==4398221
    assert prefix['through']<cut['cut']['at']<FIRST[0]-max(SERVICE.values())
    assert cut['off'] and cut['pending']==0 and cut['through']==grid['through']
    assert cut['clock']['timer1']==4404346 and steps['motion']['through']==n.LAST==1432
    paths,curve = steps['paths'],cut['curve']
    assert SERVICE['compa']<=steps['separation']['delay'] and min(steps['separation']['restarts'])>=GAP
    assert max(t[-1] for t in n.c.e.A.values())==A
    stop = cut['clock']['timer1']+steps['following'][0]
    assert stop==4618865<grid['through']
    prices = costs(paths,curve)
    assert prices==[385,387,388,519,576,578]
    rows = [packet(t,stop,prices) for t in FIRST]
    # Also check every flag candidate using the looser N16 service bounds.
    assert rows==[packet(t,stop,prices,steps['service']) for t in FIRST]
    assert {tuple(row['byRun']) for row in rows}=={(1217,1356,1440)}
    assert all(row['one']==339 and row['pair'][-1]==350 for row in rows)
    assert grid['adc'][6]==[27968,4424410,7621,575]
    assert rows[0]['last']+hot.selection()<4424410-64
    observed = hot.packets(traces,58,FIRST)
    assert observed==[1034,4611529,4706306]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                observed=observed,first=FIRST,prices=prices,one=339,pair=350,byRun=rows[0]['byRun'],
                overflows=[row['pair'][2] for row in rows],selection=hot.selection(),
                service=SERVICE,gap=GAP,earliestX1433=stop,margin=stop-hot.last(FIRST[-1])-p.TAIL)


if __name__=='__main__':
    print('WAIT_RXJOINRX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
