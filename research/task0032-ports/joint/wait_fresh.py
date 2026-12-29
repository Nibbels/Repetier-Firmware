"""X44. Follow the published N17 slot into the first normal Timer1 activation."""
from functools import lru_cache, partial
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_dispatch as d, wait_activation as a, wait_resume as timing

DISPATCH = 'fa89782a3ee183c2dff4065bb4f224674d59c6e8b526baf0ceb8fb14e569c21c'
MODES = ((5,0),(7,0),(7,2))
EARLY = (0xe7a8,0xec24,0xec26,0xe8f4)
LATE = (0xe8f6,0xe802)
NOMINAL,ACTIVATE = 47338,3400
SKEW,QUIET = 4,1532


def wall(own,tx=84):
    """Stop at a second Timer1 selection or at the grant, whichever comes first."""
    if type(own) is not int or own<0 or type(tx) is not int or tx not in (74,84):
        raise ValueError('Bad prefix')
    base = own+ACTIVATE+18*(tx+61)
    t = base
    while True:
        work = (2+t//2470)*231+(2+t//4096)*850+(2+t//16384)*87+(4+t//640)*82
        if base+work==t:
            return t
        assert t<base+work
        t = base+work


def deadline(own,tx=84):
    t = wall(own,tx)
    top = t+3000+QUIET+SKEW
    assert top<=NOMINAL
    return dict(elapsed=t,top=top,reserve=NOMINAL-top,
                maxAge=[timing.d.ticks(k)-top for k in range(16)])


def bound(tail,points,tx=84,compa=231):
    """At most one A before the first quiet RX. Charge it before every bound."""
    if (len(points)!=4 or any(type(x) is not int or x<=0 for x in points)
            or any(v>=w for v,w in zip(points,points[1:]))
            or any(type(x) is not int or x<0 for x in (tail,tx,compa))):
        raise ValueError('Bad opening prices')
    selected = [tx+tail+compa+points[k+1]+k*82 for k in range(3)]
    reads = [t+33 for t in selected]
    ends = [t+82 for t in selected]
    ok = all(r<(i+2)*640 for i,r in enumerate(reads)) and ends[-1]<min(QUIET,3*640,2470)
    return dict(reads=reads,ends=ends,covered=ok)


def budgets(fg,timer):
    assert set(timer)==set(EARLY+LATE+(0x31478,))
    assert set(fg)==set(d.HOT)
    early = max(timer[k] for k in EARLY)
    tail = max(timer[k] for k in LATE)
    openings = [max(col) for col in zip(*fg.values(),strict=True)]
    assert early<=167 and tail<=485 and openings==[392,394,396,398]
    cut = bound(tail,openings)
    assert cut['covered'] and cut['reads'][0]==1227 and cut['ends'][-1]==1444
    return dict(first=84+early+231+82,late=cut,openings=openings)


def inputs(progress,dispatch):
    report = d.accept.checked(progress,d.accept.p.sources())
    if sha256(dispatch).hexdigest()!=DISPATCH:
        raise ValueError('Unverified N17/foreground intersection')
    parent = json.loads(dispatch)
    assert parent['progress']==d.accept.RESULT and parent['groups']==d.project(report,set(d.HOT))
    return report,parent


def foreground(img,cost,candidates,expected):
    """Count only opportunities strictly after the interrupted instruction."""
    class Sense(d.Loop):
        def write(self,addr,value):
            if self.active and addr==d.COUNT:
                self.published = tuple(self.get(v,4,True) for v in (0x428,0x42c,0x6c8))
            return super().write(addr,value)
    maxima = {}
    for dual in (False,True):
        c = Sense(img)
        c.candidates = candidates
        tr = c.stream(320,2000,dual)
        d.p.reprice(c,tr,cost)
        assert c.slot==expected and c.published==(0,1280,256),c.published
        fg = d.foreground(tr,cost)
        assert fg[-1][0]==d.g.GAP
        for pc in range(d.g.GAP,d.g.GAP+6,2):
            assert img.code[pc][1]=='pop' and cost(pc,pc+2)==2
            fg.append((pc+2,fg[-1][1]+2,1))
        times = tuple(d.ack.eligible(img,fg))
        for pc,t,on in fg:
            if pc not in d.HOT:
                continue
            assert on
            points = [v-t for v in times if v>t][:4]
            assert len(points)==4
            maxima[pc] = list(map(max,zip(maxima.get(pc,points),points)))
    assert set(maxima)==set(d.HOT)
    return maxima


class Fresh(a.hand.Cpu):
    def read(self,addr):
        if addr==0x84:
            self.put(addr,self.cy,2)
        return super().read(addr)

    def boundary(self,pc):
        if pc==68:
            self.cy = 5
        return super().boundary(pc)


def activation(img,slot,diff,mask,flag,cost,candidates):
    c = Fresh(img,q=-2 if mask==7 else 0,direction=-1,armed=mask==7)
    c.mem[d.QUEUE:d.QUEUE+65] = slot
    for addr,v,n in ((0x78b,1,1),(0x88,3000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),
                     (0x488,1,1),(0x484,320,2),(0x46a,diff,4),(0x462,256,4),(0x45e,256,4),(0x20d,15,1),
                     (0x428,0,4),(0x42c,1280,4),
                     (0x208,0,4),(a.hand.E+4,70,1),(d.COUNT-1,1,1),(d.COUNT,1,1),(0x35,flag,1)):
        c.put(addr,v,n)
    assert c.get(0x6e)==mask and c.get(d.ACTIVE,2)==c.symget('stepperWait',4)==0
    before = c.state()
    c.vector(17)
    assert c.trace[0][:2]==(68,5) and c.trace[-1][0]==a.hand.RETURN
    for (p,t,_),(q,u,_) in zip(c.trace,c.trace[1:]):
        if q==a.hand.RETURN:
            assert img.code[p][1]=='reti' and u==t+5
        else:
            assert u-t==cost(p,q)
    assert c.state()==before and not c.edges and c.get(d.COUNT)==1
    assert c.get(d.QUEUE+60,4)==30 and c.get(0x208,4)==3001
    assert c.get(0x6f)==2 and not c.get(0x36)&2 and not c.symget('stepperWait',4)
    if abs(diff)>320:
        assert c.get(d.ACTIVE,2)==0 and c.get(0x88,2)==3000
        return None
    assert c.get(d.ACTIVE,2)==d.QUEUE and c.get(0x88,2)==NOMINAL
    assert c.get(a.RATE,2)==0 and c.cy<=ACTIVATE
    assert (c.get(0x428,4),c.get(0x42c,4))==(256,1280)
    pts = [(q,u) for (p,t,_),(q,u,on) in zip(c.trace,c.trace[1:]) if on and q!=a.hand.RETURN
           and d.p.column.chain.prior.eligible(*img.code[p][1:3],True)]
    start = {pc:i for i,(pc,_) in enumerate(pts) if pc in candidates}
    assert set(start)==set(EARLY+LATE+(0x31478,))
    assert len(start)==sum(pc in candidates for pc,_ in pts)
    assert [pc for pc,t in pts[-3:]]==[0xe8f4,*LATE]
    result = {}
    for pc,i in start.items():
        here = pts[i][1]
        result[pc] = pts[i+2][1]-here if pc not in LATE else c.cy-here
    return c.cy,result


def evaluate(root,values,slot,foregrounds,timers):
    _,img,ins,irq,edge = values
    @lru_cache(None)
    def cost(u,v):
        return edge(ins,irq['cost'],irq['target'],(u,),(v,))
    assert img.addr('PrintLine::queue')==d.QUEUE and img.find('StepExecutor::performQueueMove(')==a.MOVE
    fg = foreground(img,cost,foregrounds,slot)
    prices,visits = set(),{}
    for diff,(mask,flag) in product(range(-321,322),MODES):
        trial = activation(img,slot,diff,mask,flag,cost,timers)
        if trial is not None:
            duration,start = trial
            prices.add(duration)
            for pc,t in start.items():
                visits[pc] = max(visits.get(pc,0),t)
    return dict(foreground=fg,timer=visits,prices=sorted(prices),activations=641*3,controls=6)


def classify(data,fg,timer,tx):
    found,early,late,other = [],[],[],[]
    for (a0,b),n in data.items():
        if b not in d.HOT:
            continue
        found.append(n)
        if a0 in EARLY:
            assert tx+timer[a0]+231+82<640
            early.append(n)
        elif a0 in LATE:
            assert bound(timer[a0],fg[b],tx)['covered']
            late.append(n)
        else:
            assert a0 not in timer
            other.append(n)
    assert sum(found)==sum(early+late+other)
    return [[len(v),sum(v)] for v in (found,early,late,other)]


def check(root,progress,dispatch,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    report,parent = inputs(Path(progress).read_bytes(),Path(dispatch).read_bytes())
    assert d.p.sources(Path(root).resolve())==parent['source']
    slot = bytes.fromhex(parent['perImage']['slot'])
    assert len(slot)==65 and int.from_bytes(slot[48:52],'little')==228570
    timers = {u for m in report['models'] for label in ('regular','conditionalZ15') for u,v in d.pairs(m[label])}
    assert len(timers)==14
    examine = partial(evaluate,slot=slot,foregrounds=d.sites(report),timers=timers)
    rows = d.pair.collect(root,*paths,jobs=jobs,evaluate=examine)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    fg,timer = per['foreground'],per['timer']
    groups = []
    for m in report['models']:
        for name in ('regular','conditionalZ15'):
            counts = classify(d.pairs(m[name]),fg,timer,m['model'][1])
            groups.append(dict(model=m['model'],case=name,split=counts))
    clocks = {k:[deadline(t) for t in v['through']] for k,v in parent['perImage']['rows'].items()}
    assert [(r['split'][0][0],r['split'][1][0],r['split'][2][0],r['split'][3][0])
            for r in groups if r['case']=='regular' and r['model'][2]==1]==[(40,12,8,20),(41,13,8,20)]*2
    assert max(per['prices'])==3307 and clocks['2000/1'][-1]['top']==45166
    assert timing.first(NOMINAL,timing.d.ticks(15)-3001)==NOMINAL
    return dict(receive=budgets(fg,timer),source=parent['source'],builds=parent['builds'],dispatch=DISPATCH,progress=parent['progress'],
                perImage=per,distinctFetchedAddresses=len(pcs),groups=groups,clocks=clocks,prepared=True,
                conditional=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
