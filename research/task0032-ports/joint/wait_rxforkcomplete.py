"""X44 #2995. Check every restart window against the same four complete wire traces."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_endpoint_print_check as wire
from joint import wait_rxforklater as later, wait_rxforkspan as span

flat,rank,v=later.flat,later.rank,later.v
PINS={
    'LASTSPAN':rank.PINS['LASTSPAN'],
    'FORKGRID':rank.PINS['FORKGRID'],
    'FORKFGSPAN':flat.PINS['FORKFGSPAN'],
    'FORKSPAN':flat.PINS['FORKSPAN'],
    'FORKIDLEWAIT':span.PINS['FORKIDLEWAIT'],
    'FORKFLAT':'bc18c544dd550197ce8a08614c1fa03fe1c1c3dfc7861beb73fb8ccdbc4228ff',
    'FORKDECEL':'80b191bf655ba6b594d7dbfbacc7635aa4bbdc73d3c247ea2d9afcf91fec04ff',
    'FORKDOWN':'41502bf43f92a198a74631a0406ae26b1701df075411df3b8e62288636c9d981',
    'FORKCLEAR':'21cb2257d1354935ebfccead10944750b525b13e5c79e2a1b0932ccdbce1e4e5',
    'FORKRISERX':'d3991bd1c38137250e34782d65c11d692b89401003151cf2d9d586040fa691b3',
    'FORKIDLEARM':'4d0eec59620de5e46b6dbe851926eb8e428c9fd9b25ef1b217d77266bf822d61',
    'FORKIDLEUPRX':'1bd1ffd62718e85a6e24f8f4df5d053ec6ef42e0a24e47a2af484d4088b89197',
    'FORKIDLEPEAKRX':'f8b7ad25803e77269eda6c14bb36adc11a27c9eb1b9608bd534201965b5e6097',
}


def insert(rows,n,proof):
    if type(n) is not int or n in rows or not 238<=n<=273:
        raise ValueError('Duplicate or foreign receive window',n)
    prices=proof['byRun']
    if len(prices)!=3 or any(type(p) is not int or not 0<p<=q
                              for p,q in zip(prices,flat.LIMITS,strict=True)):
        raise ValueError('Missing or excessive rank price',n)
    rows[n]=proof


def before_timer(r):
    # For five packets the no-Timer1 proof ends at the last possible
    # RX return. Its nominal calendar tail can contain a Timer1.
    last=r['last']
    slack=r['nextT']-r['latestSelection']-v.RX
    if (r['first']+21*v.FRAME!=last or not last<=r['latestSelection']<=last+1279-v.READ
            or slack<=0 or slack!=r['returnMargin']):
        raise ValueError('Timer1 may precede the last RX return')
    return dict(first=r['first'],through=last+1919,byRun=r['byRun'])


def collect(ms,inputs,extra):
    """Keep the first burst whole, including starts on opposite sides of a packet edge."""
    start=inputs['FORKSPAN']['branches'][str(ms)]
    rows={}
    insert(rows,238,dict(byRun=start['firstPrices']))
    if ms in (0,200):
        for n,r in inputs['FORKFLAT']['branches'][str(ms)]['packets'].items():
            insert(rows,int(n),r)
    if ms==200:
        for n,r in inputs['FORKDECEL']['packets'].items():
            insert(rows,int(n),r['rx'])
    if ms==275:
        for n,r in inputs['FORKDOWN']['packets'].items():
            insert(rows,int(n),r['rx'])
        for n,r in inputs['FORKCLEAR']['packets'].items():
            insert(rows,int(n),before_timer(r))
        for n,r in inputs['FORKRISERX']['packets'].items():
            insert(rows,int(n),r)
    if ms==500:
        for r in inputs['FORKIDLEWAIT']['narrow']['packets']:
            insert(rows,r['packet'],r)
        insert(rows,253,inputs['FORKIDLEARM'])
        for group in ('FORKIDLEUPRX','FORKIDLEPEAKRX'):
            for n,r in inputs[group]['windows'].items():
                insert(rows,int(n),r)
    for n,r in extra.items():
        insert(rows,n,r)
    return rows


def inventory(windows,rows,previous):
    """Require exact packet and byte partitions and a real idle interval between windows."""
    if sorted(rows)!=[w[0] for w in windows]:
        raise ValueError('Missing window or burst split')
    at,n=4974,238
    for first,last,t,end,*_ in windows:
        if first!=n or not n<=last<=273 or t-v.FRAME<=previous:
            raise ValueError('Gap in packet order or previous tail still active')
        count=sum(map(flat.size,range(n,last+1)))
        r=rows[n]
        if (end!=t+(count-1)*v.FRAME or r.get('first',t)!=t or r.get('through',end+1919)!=end+1919
                or r.get('count',count)!=count or r.get('offset',at)!=at):
            raise ValueError('Window times or byte range disagree')
        yield n,at,count,t,r['byRun']
        at+=count
        previous=end+1919
        n=last+1
    if n!=274 or at!=5734:
        raise ValueError('Incomplete suffix')


def branch(ms,trace,inputs,extra,first):
    key=str(ms)
    schedule=inputs['FORKGRID']['branches'][key]
    windows=schedule['windows']
    assert windows[0][2]==first and windows[-1][3]+1919==schedule['through']==rank.grid.ENDS[ms]
    assert json.loads(json.dumps(rank.grid.windows(trace,ms,first-v.FRAME)))==windows
    cuts=inputs['FORKFGSPAN']['branches'][key]['cuts']
    assert set(cuts)=={str(w[0]) for w in windows[1:]}
    rows=collect(ms,inputs,extra)
    end=inputs['LASTSPAN']['observed'][1]+1919
    ranges=list(inventory(windows,rows,end))
    for before,w in zip(windows,windows[1:]):
        later.entry(cuts[str(w[0])],before,w)
    start=inputs['FORKSPAN']['branches'][key]
    assert start['nextPacket']==start['through']+1
    assert start['bytes']+68==later.offset(start['nextPacket'])
    assert rows[start['nextPacket']]['first']==start['nextByte']
    assert next(w[3]+1919 for w in windows if w[1]==start['through'])==start['tail']
    checks=[]
    for n,at,count,t,limits in ranges:
        assert trace['rows']['25'][at-1][-1]<v.C+t
        checks.append(flat.tr.review(trace,t,count,limits,at))
    assert trace['rows']['25'][-1][-1]<v.C+schedule['through']
    assert len(trace['rows']['25'])==len(trace['reads'])==len(trace['received'])==5734
    peak=wire.wire(trace,True,pause=ms*16000)
    assert peak==948 and trace['commands'][263]>v.C+schedule['through']
    prices=[max(r['byRun'][i] for r in rows.values()) for i in range(3)]
    tight=[sorted(n for n,r in rows.items() if r['byRun'][i]==p) for i,p in enumerate(prices)]
    return dict(windows=len(ranges),bytes=sum(r[2] for r in ranges),
                ranks=sum(3*r[2]-3 for r in ranges),byRun=prices,tight=tight,
                observed=max(q['peak'] for q in checks),joined=sum(q['joined'] for q in checks),
                acrossPackets=sum(q['cross'] for q in checks),wholeJobPeak=peak,
                v2Peak=max(t-a for a,t,_ in trace['reads'][68:]),
                tail=schedule['through'],dispatchGap=trace['commands'][263]-v.C-schedule['through'])


def run(traces,directory):
    def files(pins):
        return [directory/(name+'.out') for name in pins]
    inputs=dict(zip(PINS,rank.prior.load(PINS,files(PINS)),strict=True))
    extra=later.run(traces,*files(later.PINS))
    base=inputs['LASTSPAN']
    assert base['observed']==[4906,23071175]
    assert base['commonThrough']==rank.grid.old.END
    assert [r[0] for r in base['next238']]==[0,200,275,500]
    assert inputs['FORKRISERX']['packets']['259']['timer']['separation']==12
    branches={}
    shared=None
    for ms,start,first in base['next238']:
        trace=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        prefix,s=rank.grid.old.prefix(trace)
        assert s==start==first-v.FRAME==base['commonThrough']+1+ms*16000
        before=prefix,trace['reads'][:4974],trace['rows']['25'][:4974]
        if shared is None:
            shared=before
        assert before==shared
        branches[ms]=branch(ms,trace,inputs,extra['branches'].get(ms,{}),first)
    assert sum(r['windows'] for r in branches.values())==128
    assert sum(r['ranks'] for r in branches.values())==8736
    assert all(r['bytes']==760 for r in branches.values())
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,common=4906,v2PerRun=5666,branches=branches)


if __name__=='__main__':
    print('WAIT_RXFORKCOMPLETE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
