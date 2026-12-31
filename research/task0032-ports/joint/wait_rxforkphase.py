"""X44 #2995. Continuous N238..243 train with fixed Timer0 and 640 UART phases."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkwide as w, wait_rxforkforward as forward
from joint import wait_rxforkpair32 as pair, wait_rxforklate8 as late

f,m,tr,v,grid=w.f,w.m,w.tr,w.v,w.grid
FIRST,SHIFTS=w.FIRST,forward.SHIFTS
END=w.END+max(SHIFTS)
OFF,FLAG3,RETI6=26055,59495,75260
PIN='308a55f3660bc16d407de6878cf35260483d25697f503ee7f2e416ebabd00186'


def posted(delta,gate,paths,prefix,b,minimum):
    """Earliest RETI6 assuming B33626 had already returned on entry to X8100."""
    shifted=[(n,t-delta,p) for n,t,p in b]
    t=w.POST+minimum['post']
    for k in range(8100,8107):
        early=min(prefix[m.name(k,d)] for d in (0,2))
        low=gate['times'][k]['low'] if k<8106 else paths['down']['minFull']
        t=w.advance(t-delta,low,early,shifted,minimum)+delta
    if t<=RETI6:
        raise ValueError('Post could precede X8100',delta,t)
    return t


def prepare(cut,shape,paths,prefix,minimum):
    assert (tr.s.TX,v.FRAME,v.RX,v.READ,f.edge.rx.GAP,w.COUNT)==(84,640,82,33,2470,132)
    assert SHIFTS==pair.SHIFTS==range(-320,320) and pair.INDICES==range(115,124)
    assert FLAG3>=pair.FLAG3 and RETI6==late.RETI6<=pair.RETI6 and late.LOW8>=pair.FLAG8
    front=w.q.front.CURVES['bedOff']
    calendar,clock=tr.window(cut,END,paths,front)
    single=f.edge.rx.costs(paths,front,False)
    narrow=f.edge.rx.costs(paths,w.q.rev.CURVE,True)
    gate=f.mt.bounds(275,dict(shape,through=END),paths,cut,clock['service']['compa'],front[0])
    # Only the inequality from P is phase independent. Recompute the
    # contradiction about B33626 individually, even in the nominal run.
    base=w.limits(gate,paths,prefix,clock,calendar[0],minimum)
    chain=[(posted(d,gate,paths,prefix,calendar[0],minimum),d) for d in SHIFTS]
    assert base['fromPositive']==[1944,4032] and chain[320][0]==base['ifPosted'][-1]
    held=base['heldThrough']-w.RETI6+RETI6
    anchors=dict(before=[OFF,held+1],notBefore=FLAG3)
    dates=f.edge.ranges(shape,paths,anchors)
    classes=f.edge.prices(shape['steps'],paths,dates,anchors,clock)
    for name in ('plain','turn','after'):
        lo,_,fee,curve=classes[name]
        classes[name]=(FIRST+min(SHIFTS) if name=='plain' else lo,END+1,fee,curve)
    assert classes['after'][0]>FIRST+114*v.FRAME+max(SHIFTS)+tr.prev.rank(2)-v.READ
    assert held==58396 and narrow[2]<=single[2]
    summary=dict(heldThrough=held,earliestIfPosted=min(chain),margin=gate['margin'])
    return calendar,clock,classes,narrow,single,summary


def early(delta,calendar,clock,classes,narrow,single):
    maxima={name:[0]*3 for name in classes}
    held=[]
    for i in range(115):
        t=i*v.FRAME+delta
        for k in range(3):
            end,jobs=pair.eligible(t,k,calendar,clock['service'])
            for name,(lo,hi,fee,curve) in classes.items():
                if lo>FIRST+end or hi<=FIRST+t:
                    continue
                j=k+int(bool(fee))+len(jobs)
                fixed=tr.s.TX+k*v.RX+v.READ+fee+sum(p for _,p in jobs)
                if name not in ('positive','turn') and end<w.POST:
                    curve=narrow
                price=fixed+curve[j]
                if price>tr.prev.rank(k):
                    if name!='held' or k or len(jobs)!=1 or j!=2 or end<w.POST:
                        raise ValueError('Unexpected hold',delta,i,k,name,jobs)
                    price=fixed+max(single[j],narrow[j])
                    held.append(jobs[0][0])
                if price>tr.prev.rank(k):
                    raise ValueError('Early deadline',delta,i,k,name,price)
                maxima[name][k]=max(maxima[name][k],price)
    return dict(byRun=list(map(max,zip(*maxima.values()))),classes=maxima,held=held)


def prove(cut,shape,paths,prefix,minimum):
    cal,clock,classes,narrow,single,summary=prepare(cut,shape,paths,prefix,minimum)
    middle=pair.prove(cut,shape,paths,prefix,minimum)
    maxima=[[0]*3,middle['byRun'],[0]*3]
    counts={}
    for d in SHIFTS:
        left=early(d,cal,clock,classes,narrow,single)
        right=late.reads(d,cal,clock,classes,paths,single)
        for b in left['held']:
            counts[b]=counts.get(b,0)+1
        for j,r in ((0,left),(2,right)):
            maxima[j]=list(map(max,zip(maxima[j],r['byRun'],strict=True)))
    assert counts=={33626:1887,33627:1887}
    return dict(byRun=list(map(max,zip(*maxima))),sections=maxima,heldCases=counts,
                pairMargin=middle['pairMargin'],late=right['bounds'],
                cases=len(SHIFTS)*(3*w.COUNT-3),**summary)


def conditions(d,row):
    if type(d) is not int or d not in SHIFTS:
        raise ValueError('Different phase')
    off,f3,r6,f8=(row[k]+d for k in ('stop8093','flag8103','return8106','flag8108'))
    if (off>=OFF or f3<FLAG3 or r6>RETI6 or
            not max(late.LOW8,late.REL8+d)<=f8<=late.HIGH8):
        raise ValueError('Missing timing condition',d,off,f3,r6,f8)
    return off,f3,r6,f8


def compare(rows):
    report=forward.summarize(275,rows)
    if report['digest']!=PIN or report['length']!=132:
        raise ValueError('Different phase sweep')
    spans=[conditions(d,rows[d]) for d in SHIFTS]
    return dict(observed=[[min(r),max(r)] for r in zip(*spans)],
                relative8=report['ranges']['flag8108'],peak=report['worst']['peak'],
                earlier=sum(r['flag8108']<w.FLAG8[0] for r in rows.values()))


def replay(*args,jobs=1):
    """Boot anew. The extra check forbids a credit gap before N243."""
    from unittest.mock import patch
    verify=forward.verify_wire
    def continuous(cpu,delta):
        peak,i,through=verify(cpu,delta)
        if through!=forward.C+w.END+delta:
            raise ValueError('Gap in N238..243')
        return peak,i,through
    rows={}
    class Trial(forward.Flight):
        def consume(self,entry):
            assert entry.ms==275
            with patch.object(forward,'verify_wire',continuous):
                rows.update(forward.sweep(entry,jobs))
            raise forward.boot.boot.Captured
    if not __debug__ or len(args)!=6 or jobs<1:
        raise ValueError('Expected six boot inputs with assertions enabled')
    with redirect_stdout(forward.Quiet()):
        try:
            forward.win.simulate(*args,None,Trial)
        except forward.boot.boot.Captured:
            compare(rows)
            return rows
    raise AssertionError('Incomplete boot')


def entry(root,directory):
    """Use exactly two pre-burst samples. No later timer or queue image."""
    m.fork.anchors(root)
    at,_=m.fork.CUTS[275]
    rows=json.loads((directory/'275.json').read_bytes())
    raw=(directory/f'275-{at}').read_bytes()
    row=m.cut.boot.checked(275,rows[str(at)],raw)
    m.cut.tc.timer(row)
    next_t=m.cut.retire(row,raw)
    m.cut.previous(row,22,4096,row['nextB'])
    m.cut.previous(row,23,16384,row['nextO'])
    prior=dict(at=row['last17'][-1],x=8086,z=251,head=233,depth=3,remaining=21,
               first=FIRST+min(SHIFTS),nextT=next_t,lastX=8111,through=END)
    assert m.fork.entry(275,prior,raw)['memory']==row['memory']
    level=m.cut.plateau(275,row,raw,prior)
    cut=dict(row,firstByte=FIRST,plateau=level)
    assert cut['reads']==cut['received']==4974 and not cut['ticks']
    assert cut['counter']==33613%391 and not cut['flags3']&3
    assert cut['mask3']==2 and not cut['mask5'] and cut['txenabled']==0x98
    assert cut['temperature']==[190.,210.] and cut['bed']==dict(channel=1,target=0,request=0)
    head_at=f.fg.HEADS[275]
    head=rows[str(head_at)]
    mem=(directory/f'275-{head_at}').read_bytes()
    if (sha256((json.dumps(head,sort_keys=True)+'\n').encode()).hexdigest()!=f.HEAD or
            len(mem)!=8736 or sha256(mem).hexdigest()!=head['memory']):
        raise ValueError('Different dispatcher')
    k=f.fg.state(head)
    assert head['at']==head_at<at and head['samples']==cut['samples']==2
    assert head['targets']==cut['targets'] and head['cleared']==cut['cleared']>=head['wrap']==cut['wrap']
    assert END<head['wrap']+grid.t.poll.T3 and head['mask3']==2 and not head['mask5'] and not head['flags3']&3
    assert head['commands']==cut['commands']==230 and head['reads']==head['received']==4974
    assert not head['fifo'] and head['queue'][-1]>0 and cut['queue'][-1]==3
    assert k==33612 and f.fg.DATE(k+1)<at<f.fg.DATE(k+2)==cut['nextB']
    assert [i for i in range(k+1,k+392) if i%391 in (0,196) and f.fg.DATE(i)<=END]==[33626]
    assert FIRST<f.POST<END<f.fg.DATE(k+392)
    p=grid.lease.prior
    horizon=END+grid.t.B_MAX
    guards=[horizon+grid.remaining(p.origin(s)-v.C,head_at,word,horizon)
            for s,word in zip(p.START,head['targets'],strict=True)]
    assert guards==[29220378,29230362]
    return cut,raw,guards


def run(root,archive,directory,sweep):
    if not __debug__:
        raise ValueError('Enable assertions')
    observed=compare({int(k):r for k,r in json.loads(sweep.read_bytes()).items()})
    with redirect_stdout(sys.stderr):
        cut,raw,guards=entry(root,directory)
        shape,paths,prefix,n=w.motion(root,archive,cut,raw)
        minimum=w.linked(root,archive)
        assert w.tx.linked(root,archive)['prices']==[61,74,78,84]
        grid.linked(root,archive)
        witness=late.linked(root,archive)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,first=FIRST,through=END,guards=guards,probes=n,
                witness=witness,phases=len(SHIFTS),**observed,**prove(cut,shape,paths,prefix,minimum))


if __name__=='__main__':
    if sys.argv[1:2]==['replay']:
        rows=replay(*(Path(s).resolve() for s in sys.argv[3:]),jobs=int(sys.argv[2]))
        print(json.dumps(rows,sort_keys=True))
    else:
        print('WAIT_RXFORKPHASE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
