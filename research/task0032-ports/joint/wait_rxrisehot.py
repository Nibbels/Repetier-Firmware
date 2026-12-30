"""X44 #2995. B31280 during N188 and the single pending RX after X5579 in N197."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturnspan as turn, wait_rxrisegrid as grid, wait_rxshiftpost as thermal

s,v,rx,prev,tail = turn.s,turn.v,turn.rx,turn.prev,turn.tail
step,pulse = turn.step,prev.pulse
MID = 18971299
STAMP = '324a9d02f6b85384b65357c1f6f4a9b4befd8c19baec3c45fb5ccd20bd8ac268'


def capacity(period,minimum,after,front,fresh):
    """As in N123, only B31282 can interfere with OFF. Every earlier B
    precedes the pulse owner and is finished at that owner's anchor."""
    if not (period>=2761 and minimum>8206 and min(after,front,fresh)>0):
        raise ValueError('Different Timer1 or preceding B')
    margins = []
    for before in (0,pulse.OFF,339,339+pulse.OFF):
        lag = thermal.LIMIT+1-(fresh+pulse.OFF+339-before+v.READ)
        if not 0<lag<=prev.hot.selection():
            raise ValueError('Invalid suffix')
        best = None
        for distance in range(period-4,21*v.FRAME+prev.hot.selection()-minimum+1):
            duration = distance-lag
            work = after+front+pulse.PULSE+before+tail.serial(duration)['clocks']
            if work>=distance:
                raise ValueError('Possible delayed read with both Timer1 calls',distance,before)
            if best is None or distance-work<best[0]:
                best = [distance-work,distance]
        if best is None:
            raise ValueError('Missing anchor distances')
        margins.append(best)
    return margins


def n188(row,calendar,paths,front,clock,model):
    shape = model.bind(row)
    first = row['firstByte']
    b,o = calendar
    if (row['packet']!=188 or first!=grid.TIMES[0] or row['step']!=5301
            or row['nextT']!=first+1867 or row['nextA'] is not None
            or shape['first']!=5302 or shape['base']!=[5304] or shape['joins']!=[5303]
            or clock['booking']!=5304 or clock['flags'][2]<=first+8206
            or clock['flags'][-1]<=prev.hot.last(first)+rx.p.TAIL
            or tuple(front) not in (thermal.FRONT,thermal.BED)):
        raise ValueError('Different in-packet temperature event')
    if (b!=[(31279+i,first+14+i*4096,p) for i,p in enumerate((339,280,270,339))]
            or o!=[(8449,first+4046,80)]):
        raise ValueError('Different Timer0 dates')
    wide = rx.costs(paths,front,True)
    single = rx.costs(paths,front,False)
    service = tail.tail.n.response(wide,339,85,rx.GAP)
    if (clock['service']!=service or clock['wide']!=wide or clock['off']!=clock['pulse']+rx.GAP
            or first+8206+service['compb']+prev.hot.selection()>=clock['off']
            or 4046+service['overflow']>=8206 or rx.p.TAIL-v.READ+pulse.PULSE>=rx.GAP):
        raise ValueError('Earlier B, O or second COMPA could meet OFF')
    later = range(5304,shape['stop'])
    group = [paths[model.name(k,d)] for k in later for d in (0,2)]
    if not group or any(q['minimum']<=5 or not q['fresh'][1]<q['anchor'][0]
                        or not 0<q['afterProbe']<128 for q in group):
        raise ValueError('Missing pre-anchor openings')
    proof = capacity(min(model.period(k) for k in later),
                     clock['flags'][2]-first+min(q['anchor'][0] for q in group),
                     max(q['afterAnchor'] for q in group),front[2],max(q['fresh'][2] for q in group))
    by = {q:[0]*3 for q in (0,pulse.PULSE,pulse.OFF)}
    critical = []
    for i in range(22):
        t = first+i*v.FRAME
        for k in range(min(3,22-i)):
            until = t+prev.rank(k)-v.READ
            extra = (prev.eligibility(b,t,until,service['compb'])+
                     prev.eligibility(o,t,until,service['overflow']))
            choices = [(0,wide)]
            if clock['pulse']<=until:
                choices.append((pulse.PULSE,clock['inside']))
            if clock['off']<=until:
                if k==0 and extra:
                    if (extra!=[(31282,339)] or s.TX+single[2]+pulse.OFF+339+v.READ>thermal.LIMIT
                            or s.TX+wide[1]+339+v.READ>thermal.LIMIT):
                        raise ValueError('Different B or single Timer1 case')
                    by[pulse.OFF][0] = thermal.LIMIT
                    critical.append(i)
                else:
                    choices.append((pulse.OFF,wide))
            for a,curve in choices:
                if len(curve)!=6 or min(curve)<=0 or curve!=sorted(curve):
                    raise ValueError('Invalid opening curve')
                wait = s.TX+v.READ+k*v.RX+a+sum(c for _,c in extra)+curve[k+len(extra)+bool(a)]
                if wait>prev.rank(k):
                    raise ValueError('Unproved RX read',i,k,a,wait)
                by[a][k] = max(by[a][k],wait)
    return dict(byRun=list(map(max,zip(*by.values()))),classes=by,critical=critical,margins=proof)


def split(row,mid,model):
    """X5579 returns with exactly one byte still unread, after the pulse."""
    first = row['firstByte']
    count = 68+22*(197-15)
    if (row['packet']!=197 or row['step']!=5578 or first!=grid.TIMES[9]
            or row['reads']!=count or row['received']!=count or row['fifo']
            or row['nextA'] is not None or row['nextT']!=first-910):
        raise ValueError('Different start before X5579')
    turn.cut.timer(mid)
    expected = model.initial(197,5579,row['queue'][-1])
    expected.update(firstByte=first,at=MID,memory=STAMP,pc=0x3438c,sp=8612,irq=0,enabled=1,skip=False,
                    reads=count+2,received=count+3,fifo=1,sticky=False,txenabled=0x98,
                    flags=0,neutral=True,xyz=[4207,0,251],z=[251,256,0,-5,-5],ticks=0,
                    last=first-910,top=4095,nextA=first+2785,nextB=first+3425,
                    nextO=first+3361,nextT=first+3186,targets=[54605,54616],samples=1,
                    successor=row['successor'],following=row['following'])
    turn.cut.same(mid,expected)
    if (mid['n']!=row['n']
            or mid['nextA']-mid['compa'][-1][1] not in range(2553,2617)
            or mid['last17'][-1]!=first+1320 or MID!=first+1322):
        raise ValueError('Different timer or UART state after X5579')
    for i,field in enumerate(('descriptorNow','successor','following')):
        n = mid['n']+i
        model.validate_slot(bytes.fromhex(mid[field]),n,mid['remaining'] if not i else model.plan(n)['dx'])


def right(first,mid,paths,front,clock,model,stop):
    """Only OFF remains. No RX run beginning on byte four can meet a
    second Timer1 after this cut while still affected by OFF."""
    due,flag = mid['nextA'],mid['nextT']
    b,o = grid.calendar(MID,prev.hot.last(first)+rx.p.TAIL)
    if (b[0]!=(31520,first+3425,495) or o!=[(8509,first+3361,80)]
            or max(c for _,_,c in b)!=495 or due>=o[0][1] or due>=flag):
        raise ValueError('Different ADC pair or A compare')
    if stop<5581 or any(k in model.BASE for k in range(5580,stop)):
        raise ValueError('Another pulse or insufficient coverage')
    group = [paths[model.name(k,d)] for k in range(5580,stop) for d in (0,2)]
    if any('arm' in q or not 0<q['afterProbe']<128 for q in group):
        raise ValueError('Unpriced later Timer1')
    interval = min(model.period(k) for k in range(5580,stop))-4+min(q['anchor'][0] for q in group)
    second = flag+interval
    if flag+(stop-5580)*interval<=prev.hot.last(first)+rx.p.TAIL:
        raise ValueError('Possible subsequent segment')
    wide = clock['wide']
    single = rx.costs(group,front,False)
    service = tail.tail.n.response(wide,495,85,rx.GAP)
    if service!=clock['service'] or any(a>b for a,b in zip(rx.costs(group,front,True),wide,strict=True)):
        raise ValueError('Different Timer1 or COMPA response')
    done = due+service['compa']+pulse.OFF
    by = [pulse.price(k,wide,pulse.OFF,495,575) for k in range(3)]
    absent = pulse.price(0,wide,0,495,575)
    prices = []
    for i in range(3,22):
        t = first+i*v.FRAME
        if t<due:
            # Even a complete OFF cannot delay selection to the next T or O.
            delay = s.TX+front[1]+pulse.OFF
            if t+delay>=min(flag,o[0][1]):
                raise ValueError('Earlier Timer1 or overflow possible')
            prices.append(delay+v.READ)
        elif t<=done:
            # OFF pending or active at t implies continuous waiting since due.
            if t+prev.hot.selection()>=second:
                raise ValueError('Second Timer1 may interfere')
            active = pulse.price(0,single,pulse.OFF,495,575)-(t-due)
            prices.append(max(absent,active))
        else:
            prices.append(absent)
    by[0] = max(prices)
    if any(not 0<x<=prev.rank(k) for k,x in enumerate(by)):
        raise ValueError('Unproved right-hand read')
    return dict(byRun=by,done=done,second=second,prices=prices)


def observed(traces,complete):
    checks = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        q = data['rows']['25']
        i = 68+22*(197-15)+2
        old,end,select,ret,new = [t-v.C for t in (q[i-1][-1],*q[i],q[i+1][0])]
        read = data['reads'][i][1]-v.C
        if not (old<end<MID<=select<read<ret<=complete<new and read-select==v.READ):
            raise ValueError('Different pending RX in the replay')
        checks.append([end,select,read,ret,new])
    assert checks==[[18971257,MID,18971332,18971381,18971897]]*4
    return checks[0]


def n197(row,mid,calendar,paths,front,clock,model,traces):
    shape = model.bind(row)
    first = row['firstByte']
    if (tuple(front[:6])!=tail.FRONT or shape['base']!=[5579] or clock['booking']!=5579
            or clock['wide']!=rx.costs(paths,front,True)
            or calendar!=grid.calendar(row['at'],prev.hot.last(first)+rx.p.TAIL)):
        raise ValueError('Different foreground, ADC calendar or pulse')
    split(row,mid,model)
    # From the verified point, RX wins within one foreground opening.
    complete = MID+front[0]+6+v.RX
    if complete>=min(first+3*v.FRAME,mid['nextT'],mid['nextA'],mid['nextB'],mid['nextO']):
        raise ValueError('RX could remain active on byte four')
    head = step.reads(first,grid.calendar(row['at'],MID),clock,None,None,count=3)
    rest = right(first,mid,paths,front,clock,model,shape['stop'])
    return dict(byRun=list(map(max,zip(head['byRun'],rest['byRun']))),
                head=head,rest=rest,complete=complete,observed=observed(traces,complete))

