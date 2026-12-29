"""X44 #2995, actual Z wait and IN before a foreground emergency.

Use the queued-M116 premises only with a positive queue count at TX.
Keep the full no-cut branch and independent old and new Timer1 costs.
"""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_marker as marker, pending, wait_deadline as due, wait_grant as w

fault,f = marker.fault,w.f
IN,CLI = w.faults.BEFORE,w.faults.STOP
AT = 1179
OLD = 618
END,REJECT = 0x27846,0x27868
MINIMUM = (559,560,605)
LOSS = {1:756,2:754,3:730}
OFFSETS = (0,1,2,7,9,11,12)


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x36122,0x36124,0xdbca,0xdbce,0xdbfc,0xdc00)]==[
        ('ldi','r25, 0x04'),('sts','0x0091, r25'),('lds','r20, 0x0094'),
        ('lds','r21, 0x0095'),('lds','r18, 0x009a'),('lds','r19, 0x009b')]
    assert [op(p) for p in range(0xdc04,0xdc18,2)]==[
        ('subi','r18, 0x05'),('sbc','r19, r1'),('sub','r18, r20'),
        ('sbc','r19, r21'),('cpi','r18, 0xd0'),('sbci','r19, 0x30'),
        ('brcc','.+4'),('sbis','0x18, 2'),('rjmp','.+6'),('call','0xdb4e')]
    assert [op(p) for p in (0x27838,0x2783c,0x27840,0x27844,END)]==[
        ('call','0x2b444'),('call','0x246ba'),('call','0x27732'),
        ('out','0x3f, r28'),('call','0x2b4ca')]


def measure(ins,irq,g,c,gates=None):
    """Longest prefix to a bed test or shortest path to an accepted cut."""
    from pwm_sample_state import edge_cycles
    prefix = gates is None
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    @cache
    def visit(p,stack):
        if p in (REJECT,END):
            assert not stack
            return irq['cost']('call') if p==END and not prefix else None
        # A merged branch could make the maximum edge price unsafe
        # as a minimum. Exclude coincident fall-through and jump edges.
        if ins[p][1].startswith('br'):
            assert irq['target'](ins[p][2])!=p+ins[p][0]
        if p in c:
            q, = g[p]
            assert ins[p][1]=='call' and q==p+4
            edges = [(c[p],stack+(q,))]
        elif not g[p]:
            assert ins[p][1]=='ret' and stack
            edges = [(stack[-1],stack[:-1])]
        else:
            edges = [(q,stack) for q in g[p] if prefix or q==gates.get(p,q)]
        ticks = [cost((p,),(q,))+v for q,s in edges if (v:=visit(q,s)) is not None]
        if prefix and p in (0xdbca,0xdc12):
            # Include the entire LDS or skip, also when a later test is bypassed.
            ticks.append(3)
        return (max if prefix else min)(ticks,default=None)
    return visit(CLI,())


def clock(code,ins,graph):
    op = partial(fault.dms.axes.op,ins)
    watched = {0x38,0x90,0x91,0x94,0x95,0x9a,0x9b}
    writers = {p for p,(_,name,_) in ins.items() if name in ('out','sbi','cbi','sts')
               and int(op(p)[1].split(',')[0],16)+(0 if name=='sts' else 32) in watched}
    assert not any(watched&s for s in marker.objects.expected().values())
    assert not writers&fault.ticket.reachable(graph,IN,{REJECT,END})
    for v in (17,25,26):
        assert not writers&set(marker.objects.irq.audit(code,v)[1])
    assert 0xe57c in writers and 0x36124 in writers
    _,g,r,c = graph
    assert g[0xdc10]=={0xdc12,0xdc16} and g[0xdc12]=={0xdc14,0xdc16}
    assert g[0xdc14]=={0xdc1c}
    marker.chain(r,0xdbfa,0xdbfc,0xdc00,*range(0xdc04,0xdc16,2))


def fits(left):
    return ((left-5)&65535)<0x30d0


def horizon(prefix):
    # TX and the old suffix have no further admission. At IN the
    # waiting RX outranks Timer3, and no A, T, B or O can intervene.
    assert w.price(w.Z,'due')==OLD and w.OLD[w.Z]==625
    assert due.bound(AT)['tx']==1817 and due.age_limit(1817,AT)==3002
    assert 84+625+due.SKEW<AT
    assert all(not f.chain.COMMON&f.chain.phase.visible(tag,1531) for tag in (2,4))
    assert 84+625+1+82<AT<1532 and prefix==487
    end = 74+625+1+82+prefix
    assert end==1269
    steps = {(end+phase)//256 for phase in range(256)}
    assert steps=={4,5}
    assert all(fits(n)==(5<=n<=12500) for n in range(65536))
    low = 5+max(steps)
    assert low==10 and not fits(low-1-max(steps))
    assert all(fits(n-d) for n in range(low,12501) for d in range(6))
    return dict(lastTest=end,bedMin=low,bedMax=12500)


def check_graph(code,original,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x36122:'r25, 0x03',0xdbca:'r20, 0x0095',
        0xdbfc:'r18, 0x0098',0xdc04:'r18, 0x04',0xdc0c:'r18, 0xd1',
        0xdc10:'.+2',0xdc12:'0x18, 1',0x27838:'0x246ba'})
    pre = marker.check_graph(code,ins,irq,g,r,c)
    assert pre['queuedHeatWait']==['M116'] and pre['queuedM116TX']==74
    assert {a&~b for a,b in pre['participantLoss']}==set(LOSS)
    assert pre['heatWaitByLoss']=={0:795,1:783,2:754,3:730}
    clock(code,ins,(None,g,r,c))
    guards = horizon(measure(ins,irq,g,c))
    routes = ({0x27816:0x27818,0x2781e:0x27820,0x27822:0x27824},
              {0x27816:0x27818,0x2781e:0x27870},
              {0x27816:0x27850,0x2781e:0x27820,0x27822:0x2787e})
    assert tuple(measure(ins,irq,g,c,row) for row in routes)==MINIMUM
    assert measure(ins,irq,g,c,{})==min(MINIMUM)
    proof = original(ins,irq,g,r,c)
    assert tuple(proof.curves[CLI][1])==tuple(795+t for t in OFFSETS)
    rev = w.faults.revoke
    assert rev.prepare(ins,irq,g,c)['broad'][0xdc9c]==288
    # Both samples are unreserved. A hotend loss leaves only the
    # bed test. Count its two possible failure sites before excluding
    # them using the separately checked Timer3 condition.
    assert not {IN,CLI}&rev.live((None,g,r,c))
    assert c[0x27838]==0x2b444 and g[0x2b44e]=={0xdc98}
    marker.chain(r,0x27838,0x2783c,0x27840,0x27844,END)
    # The full cut always includes this same heater pair. No other
    # caller in the cut can contribute a second copy of this cost.
    assert 0xdc98 not in fault.ticket.reachable((None,g,r,c),IN,{REJECT,END,0x2b44e})
    assert not g[0xdcae] and g[0xdc98]=={0xdc9a} and g[0xdc9a]=={0xdc9c}
    hot = g|{0xdbd8:{0xdbf4}}
    a,b = (rev.solve(ins,irq,hot,c,0xdc9c,tight=True,recent=k) for k in (False,True))
    assert (a,b)==(276,249)
    assert pre['heatWaitByLoss'][1]-a+b==LOSS[1]
    fees = w.faults.prices(ins,irq,g,r,c)
    assert w.faults.ceiling(IN,fees['any'],'nonHeatWait')==719
    assert w.faults.ceiling(IN,fees['bothZero'],'all')==730
    return dict(minimum=MINIMUM,loss=LOSS,nonHeatWait=719,txM116=74,**guards)


def check(archive,root):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = fault.builds.inspect(archive)
    inspect = partial(check_graph,build.flash[:build.text_size],fault.check_graph)
    with patch.object(fault,'check_graph',inspect):
        return fault.prepare(archive,root)


def trial(case,split,p,price,old=OLD):
    key = w.Z,p
    assert case[:3] in (('broad',74,1),('broad',84,1))
    assert p in (IN,CLI) and p not in case[5] and p not in split
    assert case[3][key]==f.chain.COMMON and case[10][w.Z]=={0:625}
    assert 0<old<=625 and 0<price<=795
    def row(value):
        i = int(p==IN)
        return ((1,)*i+tuple(i+value+t for t in OFFSETS))[:7]
    assert tuple(case[4][p])==row(795)
    assert all(x<=y for x,y in zip(w.faults.heat.PROOF['off'][0][p],row(price),strict=True))
    alt = (*case[:4],{p:row(price)},*case[5:10],{w.Z:{0:old}},*case[11:])
    return w.faults.independent(w.timer.Proof({}).rectangles,alt,key,split,verify=True)


def audit(case,split):
    tx = case[1]
    def open_at(p,price,old=OLD):
        data = trial(case,split,p,price,old)
        n = data.get((f.LIMIT,f.LIMIT),0).bit_count()
        assert bool(n)==(not f.covered(data,AT,AT))
        return n
    before,stop = 1531-82-1-OLD-tx,1279-33-OLD-tx
    assert before==830-tx and stop==628-tx<min(MINIMUM)
    assert not open_at(IN,before) and open_at(IN,before+1)==4
    assert not open_at(CLI,stop) and open_at(CLI,stop+1)==10196
    assert all(open_at(CLI,n)==10196 for n in MINIMUM)
    assert not open_at(IN,719,625) and not open_at(IN,730,625)
    if tx==74:
        assert all(not open_at(IN,n) for n in LOSS.values())
        assert open_at(IN,783)==108 and open_at(IN,756,625)==28
    else:
        assert open_at(IN,756)==40
    return dict(tx=tx,maxIN=before,maxCLI=stop,openCLI=10196,
                openINAt783=open_at(IN,783))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('wait_cut.py SOURCE 2995.zip CHECKPOINT.pending')
    root,archive,checkpoint = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(*args):
        assert due.linked(*args,archive=archive)['withoutFallback']==OLD
    due.solo_tx_phase.run(root,archive,follow=inspect)
    result = check(archive,root)
    cases,split,_ = pending.read(checkpoint)
    rows = [audit(cases['broad',tx,1][0],split) for tx in (74,84)]
    print(json.dumps(dict(**result,rows=rows,conditional=True,releaseProof=False),sort_keys=True))
