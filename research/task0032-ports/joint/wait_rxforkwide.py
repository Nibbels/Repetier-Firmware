"""X44 #2995. Release B33626 and derive the end of the X8100 hold."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfork33626 as f, wait_rxbraketx as tx

m,tr,v,grid,q=f.mt.m,f.tr,f.v,f.fg.grid,f.fg.quiet
FIRST,END,COUNT=f.FIRST,f.END,f.COUNT
POST=f.POST-FIRST
# Relative to the first byte end. No observations of X8100 or of its pulse pair.
OFF,FLAG3,RETI6,FLAG8=26240,59240,75520,(81887,82900)


def start(root,traces,directory):
    data=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    m.fork.anchors(root)
    history=m.fork.branch(data,275,m.fork.job.moves())
    assert q.commands(238,6,data)==4974+COUNT and history['low']>0
    at,_=m.fork.CUTS[275]
    rows=json.loads((directory/'275.json').read_bytes())
    raw=(directory/f'275-{at}').read_bytes()
    history['entry']=m.fork.entry(275,history,raw)
    windows=grid.windows(data,275,FIRST-v.FRAME)
    cut=m.cut.entry(275,data,rows[str(at)],raw,history,dict(windows=windows))
    assert windows[0][:4]==[238,243,FIRST,END-1919] and cut['firstByte']==FIRST
    assert history['through']==END and cut['memory']==history['entry']['memory']
    # Use only the earlier dispatcher and the pre-burst entry. Give no
    # credit for later renewals of the already programmed compare words.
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
    assert not head['fifo'] and head['queue'][-1]>0 and not cut['ticks']
    assert k==33612 and f.fg.DATE(k+1)<at<f.fg.DATE(k+2)==cut['nextB']
    assert [i for i in range(k+1,k+392) if i%391 in (0,196) and f.fg.DATE(i)<=END]==[33626]
    assert FIRST<f.POST<END<f.fg.DATE(k+392)
    p=grid.lease.prior
    horizon=END+grid.t.B_MAX
    guards=[horizon+grid.remaining(p.origin(s)-v.C,head_at,word,horizon)
            for s,word in zip(p.START,head['targets'],strict=True)]
    assert guards==[29220378,29230362]
    return cut,raw,data,guards


def consumers(root,archive,irq):
    """Check I and the interrupt delay on every live path to the two calls."""
    tools=root/'tools/task0034'
    mask=runpy.run_path(str(tools/'foreground-irq-masks.py'))
    ctx=runpy.run_path(str(tools/'contextual-stack-diagnostic.py'))
    def check(ins,labels,contexts,cost,terminal,source,sites):
        for load in (0x9f5e,0x70d4):
            pcs=[load+d for d in (0,4,6,8,12)]
            assert [ins[p][1] for p in pcs]==['lds','and','breq','sts','call']
            modes={(u[0][0],*u[1:]) for c in contexts.values() for u in c['graph'] if u[0][0] in pcs}
            assert modes=={(pc,1,False) for pc in pcs}
        return dict(openChecks=2)
    image=q.front.q.steady.Image(archive)
    with image.z,patch.dict(mask['inventory'].__globals__,analyze=check):
        report=mask['inventory'](image,q.front.q.steady.BOARD,ctx['fg'],irq,price_eeprom=True)
    assert report['openChecks']==2


def linked(root,archive):
    with patch.object(q.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c=q.fault.prepare(archive,root)
    image=q.fault.builds.inspect(archive)
    code=image.flash[:image.text_size]
    q.routes(ins,irq,g,r,c,code)
    consumers(root,archive,irq)
    # Fallthrough costs one clock even with coinciding branch arms.
    def floor(u,v,d):
        op=ins[u[0]][1]
        if op.startswith('br'):
            return 1 if v[0]==u[0]+2 else 2
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):
            assert v[0]-u[0] in (2,4,6)
            return (v[0]-u[0])//2
        return irq['cost'](op)
    prices={}
    for vector,key in ((22,'b'),(23,'overflow'),(25,'rx')):
        graph,_=q.tick.phase.irq_graph(code,vector)
        begin=q.tick.phase.timer.raw.VECTORS[vector],()
        end,=[u for u in graph if not graph[u]]
        assert ins[end[0]][1]=='reti'
        overhead=m.h.w.ADMIT+m.h.w.RETI
        prices[key]=overhead+nx.shortest_path_length(graph,begin,end,weight=floor)
        if vector==22:
            post=q.tick.POST,()
            prices['post']=(overhead+nx.shortest_path_length(graph,begin,post,weight=floor)
                            +nx.shortest_path_length(graph,post,end,weight=floor))
    assert prices==dict(b=232,post=245,overflow=80,rx=66)
    return prices


def opening(dag,op,kind):
    """A mandatory block of six opportunities strictly before the Timer1 anchor."""
    w=m.h.w
    anchor=m.h.p.one(dag,0x2d694)
    nodes=[m.h.p.one(dag,p) for p in (0x2d676,*range(0x2d678,0x2d689,4))]
    with patch.object(m.h.r.s,'RESTORE',{}):
        low,_=m.h.r.s.windows(dag,op)
    assert set(nodes)<=low and nx.has_path(dag,nodes[-1],anchor)
    assert all(list(dag[u])==[v] for u,v in zip(nodes,nodes[1:]))
    # one() excludes bypasses to RETI. Check the prefix up to the
    # counter read explicitly, including the earlier COMPA sample.
    required=nodes+[m.h.p.one(dag,0x2ee12)] if kind.startswith('subtract') else nodes
    assert all(not nx.has_path(nx.restricted_view(dag,[u],[]),w.START,anchor) for u in required)
    return w.ADMIT+nx.shortest_path_length(dag,w.START,nodes[0],weight='weight')


def motion(root,archive,cut,raw):
    lines=m.geometry(275,cut,raw)
    shape=m.trajectory(275,lines)|dict(nextT=cut['nextT'],firstByte=FIRST,through=END)
    img,g,cuts,op,cost=m.h.r.prepare(root,archive,root)
    m.h.x.prior.division(op)
    assert op(0x2ee04)==('brcc','.+8') and op(0x2eea8)==('sbrs','r22, 1')
    kinds={kind for row in shape['steps'] for kind in row['kinds']}
    groups={kind:m.path(g,cuts,op,cost,kind) for kind in sorted(kinds)}
    names,n=m.probes(img,275,raw,cut,lines,groups,cost)
    assert names==kinds and n==1200
    prefix={kind:opening(groups[kind][0],op,kind) for kind in ('subtractOld','subtractNew','down')}
    assert prefix==dict(subtractOld=668,subtractNew=686,down=556)
    return shape,{k:p for k,(_,p) in groups.items()},prefix,n


def observations(data,cut):
    base=v.C+FIRST
    timers=[tuple(x-base for x in r[:3]) for r in data['rows']['17'] if base<=r[0]<base+85000]
    a=[tuple(x-base for x in r[:3]) for r in data['rows']['21'] if base<=r[1]<base+OFF]
    if (len(timers)<22 or timers[0][0]!=cut['nextT']-FIRST or cut['xyz'][0]+1372!=8086 or
            any(not f<=s<r<=g for (f,s,r),(g,_,_) in zip(timers,timers[1:])) or
            len(a)!=2 or [r-s for _,s,r in a]!=[231,145] or
            not timers[6][1]<=a[0][1]<a[0][2]<=timers[6][2] or
            a[1][1]<a[0][1]+f.edge.rx.GAP):
        raise ValueError('Different Timer1 or initial COMPA history')
    observed=[a[1][2],timers[16][0],timers[19][2],timers[21][0]]
    if not (observed[0]<OFF and observed[1]>=FLAG3 and observed[2]<=RETI6 and
            FLAG8[0]<=observed[3]<=FLAG8[1]):
        raise ValueError('Missing timing condition',observed)
    return observed


def advance(t,low,opening,b,minimum):
    """Charge at most the first RX and first B due in the mandatory prefix."""
    # A release at t may share an admission boundary. Demand a strict
    # interior release here. No earlier RX success is assumed.
    rx=(t//v.FRAME+1)*v.FRAME
    compb=next(at-FIRST for _,at,_ in b if at-FIRST>t)
    work=0
    if rx<t+opening and rx<COUNT*v.FRAME:
        work+=minimum['rx']
    if compb<t+opening:
        work+=minimum['b']
    # Even granting one lost post-RETI opportunity, five preemptions
    # suffice if no open slot is left free. Include even the shortest
    # TX although it cannot displace an already pending RX or B.
    cheapest=min(61,minimum['rx'],minimum['overflow'],minimum['b'],min(f.mt.COST.values()))
    if not 0<minimum['b']+minimum['rx']<=5*cheapest or not 0<opening<low:
        raise ValueError('Insufficient guaranteed openings')
    return t+low+work


def limits(gate,paths,prefix,clock,b,minimum):
    lows={k:r['low'] for k,r in gate['times'].items()}
    assert (b[0][0],POST)==(33614,51941) and (33626,f.POST,349) in b
    assert clock['heavy']==495 and clock['service']['compa']==1248
    assert gate['lag']==872 and lows[8108]==3690
    own=paths['down']['minFull']
    chain=[POST+minimum['post']]
    for k in range(8100,8107):
        early=min(prefix[m.name(k,d)] for d in (0,2))
        step=lows[k] if k<8106 else own
        chain.append(advance(chain[-1],step,early,b,minimum))
    if chain[-1]<=RETI6:
        raise ValueError('B33626 might have returned before X8100 selection')

    # P = positive COMPA selection in X8100. Its sample precedes the
    # Timer1 anchor. Once ready, at most one non-nesting service can
    # delay P before the next open instruction in the owner.
    late=max(f.mt.pulse.interior(paths[m.name(8100,d)])['latest'] for d in (0,2))
    next1=m.period(8100)-4-late-clock['heavy']
    rearm=gate['limits']['rearm']
    held=rearm['pulse'][1]+clock['service']['compa']+f.mt.COST['held']
    last=RETI6-own-sum(lows[k] for k in range(8101,8106))-next1+held
    until=tr.prev.rank(0)-v.READ
    if rearm['pulse'][0]<=until or held+until>=next1+lows[8101]:
        raise ValueError('Another Timer1 pair can meet the hold')
    # The first possible reverse pulse follows the DIR selection. Use
    # the actual DIR rearm, not the minimum gap of unrelated A jobs.
    early=[FLAG3]
    for k in range(8103,8107):
        early.append(advance(early[-1],lows[k],prefix['down'],b,minimum))
    turn=early[-1]+min(paths[m.name(8107,d)]['read'][0] for d in (0,2))
    after=turn+rearm['turn'][0]
    return dict(ifPosted=chain,fromPositive=[next1,held],heldThrough=last,
                from8103=early,turn=turn,after=after,
                single=[[RETI6,FLAG8[0]-1],[FLAG8[1]+gate['lag'],FLAG8[0]+lows[8108]-1]])


def reads(calendar,clock,classes,narrow,single,bounds):
    # The held class is separate. Only rank zero with one further
    # service may use the two-case estimate for a returning X8100.
    extra=[]
    until=tr.prev.rank(0)-v.READ
    for i in range(COUNT):
        t=i*v.FRAME
        if POST<=t+until and t<=bounds['heldThrough']:
            extra.append([t,t+until])
    regular={k:r for k,r in classes.items() if k!='held'}
    result=f.reads(calendar,clock,regular,narrow,single,bounds['single'])
    if narrow[2]>single[2]:
        raise ValueError('Single price does not cover the narrow pair')
    held=f.reads(calendar,clock,dict(held=classes['held']),narrow,single,extra)
    reduced=[]
    for i,k,_ in held['singleNeeded']:
        t=FIRST+i*v.FRAME
        keep=tuple([r for r in seq if r[1]>=t-v.FRAME] for seq in calendar)
        jobs=tr.eligible(t,t+until,keep,clock['service'])
        if k!=0 or len(jobs)!=1:
            raise ValueError('Unproved held reduction',i,k,jobs)
        reduced.append(i)
    result['classes'].update(held['classes'])
    result['byRun']=list(map(max,zip(*result['classes'].values())))
    return result|dict(heldNeeded=reduced)


def prove(cut,shape,paths,prefix,minimum):
    assert (tr.s.TX,v.FRAME,v.RX,v.READ,f.edge.rx.GAP)==(84,640,82,33,2470)
    front=q.front.CURVES['bedOff']
    calendar,clock=tr.window(cut,END,paths,front)
    single=f.edge.rx.costs(paths,front,False)
    narrow=f.edge.rx.costs(paths,q.rev.CURVE,True)
    gate=f.mt.bounds(275,shape,paths,cut,clock['service']['compa'],front[0])
    bounds=limits(gate,paths,prefix,clock,calendar[0],minimum)
    anchors=dict(before=[OFF,bounds['heldThrough']+1],notBefore=FLAG3)
    dates=f.edge.ranges(shape,paths,anchors)
    assert dates[8107]<=FIRST+bounds['turn']
    dates[8107]=FIRST+bounds['turn']
    classes=f.edge.prices(shape['steps'],paths,dates,anchors,clock)
    _,end,fee,curve=classes['after']
    classes['after']=FIRST+bounds['after'],end,fee,curve
    return dict(bounds=bounds,service=clock['service'],margin=gate['margin'],
                **reads(calendar,clock,classes,narrow,single,bounds))


def run(root,archive,traces,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr):
        cut,raw,data,guards=start(root,traces,directory)
        observed=observations(data,cut)
        shape,paths,prefix,n=motion(root,archive,cut,raw)
        minimum=linked(root,archive)
        assert tx.linked(root,archive)['prices']==[61,74,78,84]
        grid.linked(root,archive)
    proof=prove(cut,shape,paths,prefix,minimum)
    measured=tr.review(data,FIRST,COUNT,proof['byRun'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,first=FIRST,through=END,count=COUNT,post=POST,guards=guards,
                observed=observed,minimum=minimum,prefix=prefix,cases=n,measured=measured,**proof)


if __name__=='__main__':
    print('WAIT_RXFORKWIDE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
