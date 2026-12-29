"""X44. Drain 18 individual status bytes before the last two Timer1 sites."""
from argparse import ArgumentParser
from bisect import bisect_right
from hashlib import sha256
from functools import lru_cache, partial
from pathlib import Path
from unittest.mock import patch
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_bundle as bundle, wait_fresh as f

d = f.d
ISSUE,RETURN = 0x2a0ba,0x2a0cc
HIDDEN = {ISSUE:RETURN,0x1f414:0x1f4a6,0xe438:0xe414}
STEALS = 105
PREVIOUS = '93c545099f466473e631091b43013c3b877066921225177acca07470b4208efb'


def envelope(points,releases,k,step=566):
    """Upper bound on each TX choice with at most b steals, for all b through k."""
    if (type(k) is not int or k<0 or type(step) is not int or step not in (566,608)
            or not points or not releases or any(type(x) is not int or x<=0 for x in (*points,*releases))
            or any(t>=u for row in (points,releases) for t,u in zip(row,row[1:]))):
        raise ValueError('Bad release, opening or budget')
    previous = ready = [0]*(k+1)
    history = []
    # The last selection is for the empty ring after the last byte.
    for release in (*releases,releases[-1]):
        latest = []
        index = -1
        for b in range(k+1):
            # One more steal in this stage, or spend the whole allowance
            # in prior stages. Skip equality even at the UDRE boundary.
            index = max(index+1,bisect_right(points,max(previous[b],ready[b],release)))
            if index>=len(points):
                break
            latest.append(points[index])
        history.append(latest)
        if not latest:
            break
        k = len(latest)-1
        if step==566:
            ready = [max(u-32,ready[b]+step) for b,u in enumerate(latest)]
        else:
            ready = [u+608 for u in latest]
        previous = latest
    return history


def compact(fg,stop,img):
    """Project out every variable arm decision and the preceding sensor/grant masks."""
    i = next(i for i,row in enumerate(fg) if row[0]==d.STORE)
    start = fg[i+1][1]
    end = fg[stop][1]
    opens = set(d.ack.eligible(img,fg[i+1:stop]))
    omitted,closing,heaters = 0,None,0
    pubs,places = [],[]
    for pc,t,on in fg[i+1:stop]:
        if closing is not None:
            if pc!=closing:
                continue
            omitted+=t-cut
            closing = None
        if pc in HIDDEN:
            closing,cut = HIDDEN[pc],t
            heaters+=int(pc==0xe438)
            continue
        if pc==RETURN:
            pubs.append(t-start-omitted)
        if t in opens:
            places.append(t-start-omitted)
    assert closing is None and len(pubs)==18 and heaters in (0,1)
    assert end-start<=15270 and places[-1]<end-start-omitted
    return end-start-omitted,tuple(places),tuple(pubs)


def paths(img,cost,candidates,slot):
    results = {}
    for dual in (False,True):
        c = d.Loop(img)
        c.candidates = candidates
        tr = c.stream(320,2000,dual)
        d.p.reprice(c,tr,cost)
        assert c.slot==slot and c.shot[d.p.ACCEPT][1:4]==(14,14,0x98)
        assert [p for p,a,v,t in c.pubs if a==0x66a]==[d.p.HEAD-4]+18*[0x2a09e]
        fg = d.foreground(tr,cost)
        for pc in (0xe436,0xe438):
            ids = [i for i,(p,t,o) in enumerate(fg) if p==pc]
            assert len(ids)==1+dual
            for channel,i in enumerate(ids):
                key = (int(dual),channel,pc)
                results[key] = compact(fg,i,img)
    return results


def trial(prefix,timer):
    time,places,pubs = prefix
    points = places+tuple(time+t for t in timer)
    tight = envelope(points,pubs,2*STEALS)
    loose = envelope(points,pubs,STEALS,608)
    assert len(tight)==19 and len(tight[-1])>STEALS
    return dict(stop=time,points=len(points),last=points[-1],empty=tight[-1][STEALS],
                slack=points[-1]-tight[-1][STEALS],through=min(2*STEALS,len(tight[-1])-1),
                loose=len(loose)==19 and len(loose[-1])>STEALS)


def evaluate(root,values,slot,foregrounds,timers):
    _,img,ins,irq,edge = values
    @lru_cache(None)
    def cost(u,v):
        return edge(ins,irq['cost'],irq['target'],(u,),(v,))
    prefixes = paths(img,cost,foregrounds,slot)
    shapes = {}
    class Capture(f.Fresh):
        def vector(self,n):
            super().vector(n)
            if not self.get(d.ACTIVE,2):
                return
            assert n==17 and self.trace[0][:2]==(68,5)
            points = [(p,t) for (pr,_,_),(p,t,on) in zip(self.trace,self.trace[1:]) if on
                      and p!=f.a.hand.RETURN and d.p.column.chain.prior.eligible(*img.code[pr][1:3],True)]
            assert [pc for pc,t in points[-3:]]==[0xe8f4,0xe8f6,0xe802]
            key = tuple(t for pc,t in points[:-2])
            shapes[key] = shapes.get(key,0)+1
    with patch.object(f,'Fresh',Capture):
        actual = f.evaluate(root,values,slot,foregrounds,timers)
    assert sum(shapes.values())==actual['activations']==1923
    table = []
    for (dual,ch,pc),prefix in sorted(prefixes.items()):
        entries = [trial(prefix,timer) for timer in shapes]
        table.append(dict(dual=dual,channel=ch,pc=pc,through=min(r['through'] for r in entries),
                          slack=min(r['slack'] for r in entries),stop=prefix[0],
                          loose=sum(r['loose'] for r in entries),points=min(r['points'] for r in entries)))
    assert len(table)==6
    assert len(shapes)==15
    assert min(r['through'] for r in table)==140
    assert min(r['slack'] for r in table)==63
    assert [r['loose'] for r in table]==[0,0,0,0,15,15]
    return dict(parent=actual,rows=table,shapes=len(shapes))


def check(root,progress,folder,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    def get(name):
        return bundle.read(name,(Path(folder)/(name+'.json')).read_bytes())
    report = d.accept.checked(Path(progress).read_bytes(),d.accept.p.sources())
    dispatch,fresh,slow = map(get,('dispatch','fresh','slowgrant'))
    assert d.p.sources(Path(root).resolve())==fresh['source']
    slot = bytes.fromhex(dispatch['perImage']['slot'])
    assert dispatch['groups']==d.project(report,set(d.HOT))
    timers = {u for m in report['models'] for label in ('regular','conditionalZ15') for u,v in d.pairs(m[label])}
    inspect = partial(evaluate,slot=slot,foregrounds=d.sites(report),timers=timers)
    rows = d.pair.collect(root,*paths,jobs=jobs,evaluate=inspect)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert json.loads(json.dumps(per.pop('parent')))==fresh['perImage']
    t = f.wall(15270+512)
    assert t==slow['deadline']['elapsed']==42469
    assert 10+sum(t//i for i in (2470,4096,16384,640))==STEALS
    residual = {(hex(a),hex(b)) for a in f.LATE for b in (0xe436,0xe438)}
    for group in slow['groups'].values():
        assert {(a,b) for a,b,n in group['231']['rest']}==residual
    return dict(builds=list(d.pair.ORDER),source=fresh['source'],progress=d.accept.RESULT,
                parents={k:bundle.PINS[k] for k in ('dispatch','fresh','slowgrant')},
                perImage=per,distinctFetchedAddresses=len(pcs),steals=STEALS,conditional=True,
                clearedUnderConditions=len(residual),prepared=True,firstGapOnly=True,
                unconditionalPairReduction=0,runHistory=False,physicalAcceptance=False,releaseProof=False)


def run(root,observer,progress,images,folder,fresh=False):
    first = bundle.run(root,observer,progress,images,folder,fresh=fresh)
    raw = (json.dumps(first,sort_keys=True)+'\n').encode()
    if sha256(raw).hexdigest()!=PREVIOUS:
        raise ValueError('Different sixteen-report bundle')
    return check(root,progress,folder,*images)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('progress')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',required=True,help='Directory outside the repository')
    parser.add_argument('--fresh',action='store_true',help='Recompute all earlier reports too')
    args = parser.parse_args()
    print(json.dumps(run(args.source,args.observer,args.progress,args.images,args.cache,args.fresh),sort_keys=True))
