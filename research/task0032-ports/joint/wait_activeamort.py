"""X44 #2995. Amortised Timer1 own time over a frozen X queue."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import timer_phase as phase, wait_activeack as ack, wait_activepath as active

START = (0xe5ba,())
ARM = 0x2ee72
MINIMUM = 149
FULL = 12935+3*231
INIT,FINISH,REST,SCALE = 1,2,4,8
TAGS = {0x2ceb2:INIT,0x2cfa6:FINISH,0x2cbaa:REST,0x2cd24:SCALE}
REGULAR = active.NORMAL | {0xe884:0xe8ae,0xe8b2:0xe8b6,0xe8b6:0xe8ba,
                            0xe8c0:0xe8c2,0xecec:0xecf0,0xecf4:0xecf8}
OMIT = {0x287e2,0x2848a,0x2d362,0x2d86c,0x246cc}
PLAN = '8efaec77dd0156ac68938c08ae84f917738664304f9458093e43624de492940f'


def bound(n,total=None,minimum=30,slots=40):
    """Selected n calls among total contiguous calls. Includes 231 per ARM."""
    if total is None:
        total = n
    if (any(type(i) is not int for i in (n,total,minimum,slots)) or
            not 0<=n<=total or not 1<=slots<=40 or minimum<1):
        raise ValueError('Bad Timer1 count or segment parameters')
    m = min(2*slots,1+total//minimum)
    return min(11180*n,5322*n+5959*m+781*(m+1))


def anchors(ins):
    op = partial(ack.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xebec,'lds r24, 0x168f','cpse r24, r1')
    row(0x2d32c,'cli ')
    row(0x2d35c,'ldd r24, y+3','sbrs r24, 5','rjmp .+1182')
    row(0x2d86c,'sts 0x020d, r24')
    row(0x2d94a,'ldd r24, y+60','ldd r25, y+61','ldd r26, y+62','ldd r27, y+63',
        'sbiw r24, 0x01','sbc r26, r1','sbc r27, r1','std y+60, r24','std y+61, r25',
        'std y+62, r26','std y+63, r27','cbi 0x11, 0','cbi 0x11, 6','cbi 0x11, 3',
        'sei ','nop ')
    for pc in (0x2d454,0x2d4f4):
        row(pc,'lds r22, 0x006e','sbrs r22, 1','call 0x2edac')
    row(0x2ee70,'ori r19, 0x02','sts 0x006e, r19')
    row(0x2cce2,'lds r16, 0x0356','lds r17, 0x0357','lds r24, 0x0790','lds r25, 0x0791',
        'cp r24, r16','cpc r25, r17','breq .+56','sts 0x0791, r17','sts 0x0790, r16')
    row(0x2cef2,'sts 0x0791, r25','sts 0x0790, r24')
    row(0x2cd24,'call 0x3c278')
    row(0x2ce2a,'lds r24, 0x06ab','lds r25, 0x06ac','add r24, r10','adc r25, r11',
        'sbiw r24, 0x00','breq .+110','call 0x2ca54')
    row(0x2cea8,'movw r22, r16','movw r24, r28','call 0x2cbaa')


def inputs(files):
    ordered = partial(ack.d.job.mesh.ordered,files)
    ordered('MoveQueue.h','uint8_t capacity = 40','++count_;','void retireFront()','--count_;')
    ordered('DigitCompensation.h','minimumIntervalScale = 1024','maximumIntervalScale = 20480')
    ordered('PreparedQueuedProfile.h','inline uint32_t boundedReducedEnergy(',
            'if(target>cap)target=cap;', 'return diff<=drop?target:before+drop;',
            'diff<=drop?target:before-drop;','return end<=cap?end:invalidEnergy;')
    ordered('StepExecutor.cpp','clock.steps=falling ? UINT32_MAX : 0;',
            'StepExecutor::initializeQueuedEnergy(',
            'queuedCadenceScale=UINT16_MAX;', 'maximum<=31250','armQueuedEnergy(move)',
            'StepExecutor::armQueuedEnergy(','queuedCadenceScale!=scale','queuedCadenceScale=scale;',
            'queuedCadencePeriod=scale','uint16_t(clock.peak+nextRoot)','denom?queuedEnergyPeriod',
            'queuedRestPeriod(move,scale)','clock.peak=nextRoot;',
            'StepExecutor::finishQueuedSegment(','(FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT',
            'move.flags |= FLAG_REPEAT_DONE;','move.stepsRemaining=move.delta[move.primaryAxis];',
            'return initializeQueuedEnergy(move,queuedRate)','return initializeQueuedEnergy(*next,entry)',
            'move->stepsRemaining--;','const bool finished=move->isNoMove() || move->stepsRemaining<=0;',
            'if (pendingNominalExtrusion()) return 1000;','return finishQueuedSegment(*move,directAnchor);')
    xs = ack.d.job.moves()
    sizes = [abs(b-a) for a,b in zip(xs,xs[1:])]
    assert len(sizes)==256 and sizes[0]==1402 and set(sizes[1:])=={30,31}
    return sorted(set(sizes))


def witnesses(archive):
    with ZipFile(archive) as z:
        data = json.loads(z.read('task0032/irq-cpu.json'))
    t = data['boards']['RF2000-X44']['17']['conditionalOwnCpuBudget']
    assert t['elfSha256']==phase.timer.m.ELF and t['closedConditionalGraph']
    assert not t['includesNestedIrqTime'] and t['bodyUpperCyclesByAssumedMaxGroup']=={'1':12925}
    slots = t['completedSlotBound']
    assert slots['maximumCompletedSlots']==1 and slots['markers']==['0x294b2','0x2d968']
    paths = t['pathBudget']
    assert paths['closedConditionalPaths'] and paths['byAssumedMaxGroup']['1']['bodyUpperCycles']==12851
    marks = paths['landmarks']
    assert {int(marks[k][0],16) for k in ('queueInitialize','queueFinish',
           'queueRestPeriod','queueScaleDivide')}==set(TAGS)
    assert {int(marks[k][0],16) for k in ('directExecutor','directEnergyPlan',
           'queueNominalY','queueNominalZ')}==OMIT-{0x246cc}
    cuts = {}
    for w in t['loopComponentsAtGroup1']:
        key = int(w['from'],16),int(w['to'],16)
        if key in cuts:
            assert cuts[key]['priority']==w['priority'] and cuts[key]['backedgeBudget']==w['backedgeBudget']
        cuts[key] = w
    assert len(cuts)==9 and len(t['loopComponentsAtGroup1'])==130
    return cuts


def retained(g,end,rules):
    assert rules.items()<={(u[0],v[0]) for u,v in g.edges}
    view = nx.subgraph_view(g,filter_node=lambda u:u[0] not in OMIT,
                            filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    nodes = (nx.descendants(view,START)|{START}) & (nx.ancestors(view,end)|{end})
    return view.subgraph(nodes).copy()


def two_arms(g,op):
    # The two inlined call sites in the pulse transaction cannot both arm A.
    def unique(pc):
        u, = (v for v in g if v[0]==pc)
        assert not g.has_edge(u,u) and not nx.descendants(g,u)&nx.ancestors(g,u)
        return u
    cli,first,second = map(unique,(0x2d32c,0x2d45a,0x2d4fa))
    assert not {first,second}&nx.descendants(nx.restricted_view(g,[cli],[]),START)
    region = nx.descendants(g,cli)&nx.ancestors(g,second)
    assert first in region and len(region)==198
    for p,s in region:
        instr,args = op(p)
        assert instr not in ('sei','reti','bset','st','std','xch','lac','las','lat')
        if instr=='out':
            assert args.split(',')[0] in ('0x15','0x27')
        if instr=='sts':
            assert p==ARM or int(args.split(',')[0],16)>=0x200
    for p,q in ((0x2ee70,ARM),(0x2d4f4,0x2d4f8),(0x2d4f8,0x2d4fa)):
        assert {u[0] for u,v in g.edges if v[0]==q}=={p}
    removed = {u:(-1,u[1]) for u in g if u[0]==ARM and u[1][-1][0] in (0x2d45e,0x2d4fe)}
    assert len(removed)==2 and len(removed.keys()&region)==1
    assert phase.count(nx.relabel_nodes(g,removed),{ARM})==1
    return 2


def verify_costs(rows):
    for k,t in rows.items():
        limit = (10718 if k&INIT else 4961 if k&FINISH else
                 4860+781*bool(k&SCALE)+1297*bool(k&REST))
        if not (0<=k<16 and 0<t<=limit):
            raise ValueError(('Timer1 overrun',k,t))


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    sizes = inputs(ack.d.job.sense.sources(sources or root))
    cuts = witnesses(archive)
    with patch.object(ack.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = ack.fault.prepare(archive,root)
    import timer1_path_budget as path
    from pwm_sample_state import edge_cycles
    assert sha256(Path(path.__file__).read_bytes()).hexdigest()==PLAN
    active.anchors(ins,irq)
    anchors(ins)
    ack.fault.reject_changes(anchors,ins,{0xebec:'r24, 0x1690',0x2d35e:'r24, 4',0x2d952:'r24, 0x02',
        0x2d4f8:'r22, 0',0x2ee70:'r19, 0x01',0x2ee72:'0x006f, r19',0x2ccf6:'.+54',
        0x2ccfc:'0x0791, r16',0x2ce38:'.+108',0x2ceac:'0x2ca54'})
    build = ack.fault.builds.inspect(archive)
    g,pcs = phase.irq_graph(build.flash[:build.text_size],17)
    end, = (u for u in g if not g[u])
    assert len(g)==22101 and end==(0xe6a2,()) and ins[end[0]][1]=='reti'
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    assert not any(ins[p][1].startswith('br') and irq['target'](ins[p][2])==p+ins[p][0] for p in pcs)
    least = 8+nx.shortest_path_length(g,START,end,weight=lambda u,v,d:edge(u,v))+5
    assert least==MINIMUM and irq['cost']('reti')==5
    assert phase.count(g,{0x294b2,0x2d968})==1
    assert phase.count(g,{ARM})==3 and sum(p==ARM for p,s in g)==13
    op = partial(ack.fault.dms.axes.op,ins)
    peers,_ = phase.reentry.clock.wait.nested(ins,irq,archive)
    assert not any(ack.h.writes(op,peers,p) for p in (0x168b,0x168c,0x168f))
    for i in range(2):
        assert not ack.h.writes(op,pcs|peers,0x356+i)
        assert ack.h.writes(op,pcs|peers,0x790+i)=={0x2ccfc-4*i,0x2cef6-4*i}
    # Check the two active-pointer reads before splitting the graph.
    common = retained(g,end,REGULAR)
    second, = (u for u in common if u[0]==0x313ce)
    without = nx.subgraph_view(common,filter_node=lambda u:u[0]!=0xebe0)
    assert not nx.has_path(without,START,second)
    prior = {v[0] for v in nx.ancestors(g,second)}
    assert not any(ack.h.writes(op,prior,p) for p in (0x168b,0x168c))
    for p,q in ((0x2ce38,0x2cea8),(0x2cea8,0x2ceaa),(0x2ceaa,0x2ceac),(0x2ceac,0x2cbaa)):
        assert {u[0] for u,v in g.edges if v[0]==q}=={p}
    costs = {}
    for moving,gate in ((True,{0xebea:0xebec,0xebf0:0xebf2,0x313d8:0x313da}),
                        (False,{0xebea:0xec0e,0x313d8:0x313dc})):
        h = retained(g,end,REGULAR|gate)
        assert len(h)==(11845 if moving else 5267),len(h)
        assert phase.count(h,{ARM})==(3 if moving else 1)
        if moving:
            assert two_arms(h,op)==2
        charges = {u:max([edge(u,v) for v in h[u]] or [5]) for u in h}
        rows = path.Plan(h,cuts).run({START:{0:10}},charges,TAGS,1)[end]
        verify_costs(rows)
        costs['active' if moving else 'null'] = rows
    a = costs['active']
    assert [a[k] for k in (0,2,4,8,12,15)]==[4859,4960,6156,5640,6937,10714]
    assert bound(393)==2186687 and FULL==13628
    return dict(archive=ack.fault.m.ARCHIVE,states=len(g),minimum=least,full=FULL,armMax=3,
                xArmMax=2,xSizes=sizes,own=costs,charged393=bound(393),conditional=True,
                physicalAcceptance=False,runHistory=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEAMORT',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
