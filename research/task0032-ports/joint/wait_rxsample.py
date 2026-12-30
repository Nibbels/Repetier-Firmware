"""X44 #2995. Published channel 0 after G28 and the first nine variable samples."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxgrant as grant, wait_rxsum as adc

z,pub,fault = adc.z,adc.pub,adc.fault
CUT = bytes((0,23,157,9))
VALUE,RAIL,VALID = 0x880,0xe074,0xe07a
BATCH,FRAME = 25472,25473


def limits(data):
    if data!=CUT:
        raise ValueError('Different channel, count or sum')
    index,n = data[:2]
    base = int.from_bytes(data[2:],'little')
    assert index==0 and base==23*107 and 32-n==9
    high = base+(32-n)*1023
    assert (base,high)==(2461,11668) and 32*1023<65536
    assert (base>>3,high>>3)==(307,1458)
    return base,high


def snapshot(mem):
    if len(mem)!=8704 or sha256(mem).hexdigest()!=z.SEED[1]['state']:
        raise ValueError('Different phase cut')
    assert z.start(z.SEED)==40153
    data = bytes(mem[pub.POSITION:adc.SUM+2])
    lo,hi = limits(data)
    return dict(phase=z.CUT,memory=z.SEED[1]['state'],bytes=list(data),sums=[lo,hi])


def replay(*args):
    """Observe the very same pre-admission memory as wait_rxphase."""
    rows = []
    def observe(data):
        if len(data)==8704:
            rows.append(snapshot(data))
        return sha256(data)
    with patch.object(z,'sha256',observe):
        seed = z.replay(*args)
    assert seed==z.SEED
    row, = rows
    return row


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),item,op(pc))
            pc += ins[pc][0]
    row(0xe042,'lds r17, 0x04cc','ldi r23, 0x03','lsr r15','ror r14','dec r23','brne .-8',
        'movw r24, r28','adiw r24, 0x01','call 0xde4e')
    row(0xe068,'movw r18, r14','subi r18, 0x01','sbc r19, r1','cpi r18, 0xfb',
        'sbci r19, 0x0f','brcs .+6','ld r25, z','andi r25, 0x04','st z, r25',
        'ldd r20, y+1','ldd r21, y+2','movw r18, r12','add r18, r18','adc r19, r19')
    row(0xe0cc,'subi r18, 0x80','sbci r19, 0xf7','movw r30, r18',
        'std z+1, r15','st z, r14','call 0x8b54')
    row(0xe0fa,'sts 0x04cf, r1','sts 0x04ce, r1','sts 0x04cd, r1')
    row(0x8eb8,'ldi r24, 0x02','call 0xdd54')
    row(0xdd54,'movw r18, r20','in r25, 0x3f','cli ','mov r30, r24','ldi r31, 0x00',
        'movw r26, r30','add r26, r26','adc r27, r27','subi r26, 0x80','sbci r27, 0xf7',
        'ld r20, x+','ld r21, x')
    row(0x1f420,'mov r14, r11','mov r15, r1','movw r18, r14','add r18, r18',
        'adc r19, r19','std y+13, r19','std y+12, r18','movw r30, r18',
        'subi r30, 0x80','sbci r31, 0xf7','ld r24, z','ldd r25, z+1')
    row(0x1f580,'call 0xdd54')
    assert 65536-0xf780==VALUE


def readers(graph,code,img,firmware):
    files = z.w.job.sense.sources(firmware)
    def names(text):
        return {name:s.count(text) for name,s in files.items() if text in s}
    assert names('temperatureAdcValues')=={'HAL.cpp':5}
    assert names('readAdcBatchLocked(')=={'HAL.cpp':3}
    assert names('HAL::temperatureAdcSample(')=={'HAL.cpp':2,'TemperatureSensors.cpp':1}
    name, = (k for k in img.symbols if 'temperatureAdcValues' in k)
    assert img.addr(name)==VALUE
    ins,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    sites = {pc for pc in ins if op(pc)[0] in ('lds','sts')
             and int(op(pc)[1].split(', ')[op(pc)[0]=='lds'],0) in (VALUE,VALUE+1)}
    assert not sites
    bases = {pc for pc in ins if op(pc)[0]=='subi' and op(pc)[1].endswith(', 0x80')
             and pc+2 in ins and op(pc+2)[0]=='sbci' and op(pc+2)[1].endswith(', 0xf7')}
    assert bases=={0xdd64,0xe0cc,0x1f430,0x35ee4}
    d = grant.d
    grant.anchors(ins)
    cold,_ = grant.restrict(graph,{d.HEAD},{d.ACTION})
    assert r[0x1f166]=={0x2b84e,0x38f84,0x3921a,0x39714}
    assert not ({0x1f166,0x1f420,0x1f430,0x1f434,0x1f580,0x35ee4}|r[0x1f166]) & cold
    assert r[0xdd54]=={0x8eba,0x1f580} and {0x8eb8,0x8eba,0xdd54,0xdd68}<=cold
    for pc in [0x8eba,*range(0xdd56,0xdd6c,2)]:
        assert r[pc]=={pc-2}
    for v in pub.phase.timer.raw.VECTORS:
        found = pub.phase.timer.raw.audit(code,v)[1]&bases
        assert found==({0xe0cc} if v==22 else set())
    return dict(channel=2,readAt=VALUE+4,cold=len(cold))


def flow(code,ins):
    """Sample data in r14:r15 is still live through the publication stores."""
    op = partial(fault.dms.axes.op,ins)
    g,_ = pub.phase.irq_graph(code,22)
    blocked = pub.q.SYNC|{0xde68,RAIL}
    h = nx.subgraph_view(g,filter_node=lambda u:u[0] not in blocked,
                         filter_edge=lambda u,v:u[0]!=adc.RESTART)
    nodes = nx.descendants(h,(0xe050,()))|{(0xe050,())}
    assert nx.is_directed_acyclic_graph(h.subgraph(nodes))
    assert {u[0] for u in nodes if not h[u]}=={adc.RESTART}
    assert {pc for pc,_ in nodes if {'r14','r15'}&set(op(pc)[1].split(', '))}=={
        0xe068,0xe0d2,0xe0d4}
    assert {pc for pc,_ in nodes if op(pc)[0]=='call'}=={0xe054,0xe0d6}
    assert {v[0] for v in g[0xe072,()]}=={RAIL,VALID}
    for pc in (0xe068,0xe072,VALID,0xe080,0xe0d2,0xe0d4,0xe102):
        blocked_pc = nx.restricted_view(h,[(pc,())],[])
        assert (adc.RESTART,()) not in nx.descendants(blocked_pc,(0xe050,()))
    assert [adc.live(g,op,r) for r in adc.DIES]==[99,99,32]
    return len(nodes)


def prices(g,start,ins,cost,target):
    """Complete returns, distinguishing paths taking or skipping the rail mask."""
    from pwm_sample_state import edge_cycles
    checks = (0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc)
    quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in checks)}
    block = pub.q.STOP|pub.q.SYNC|{0xde68,0xdefc,0xe020}|pub.cuts(BATCH)
    assert len(g)==17013 and block|quiet|{0xe072,RAIL}<={u[0] for u in g}
    pending,totals = {start:{(False,False,False):8}},{}
    for u in nx.topological_sort(g):
        rows = pending.pop(u,{})
        pc = u[0]
        if pc in block:
            continue
        for (tested,rail,other),elapsed in rows.items():
            state = tested or pc==0xe072,rail or pc==RAIL,other or pc in quiet
            if not g[u]:
                assert ins[pc][1]=='reti' and state[0]
                totals[state] = max(totals.get(state,0),elapsed+cost('reti'))
            for v in g[u]:
                out = pending.setdefault(v,{})
                dt = edge_cycles(ins,cost,target,u,v)
                out[state] = max(out.get(state,0),elapsed+dt)
    assert not pending
    normal = [max(t for (_,r,_),t in totals.items() if r==rail) for rail in (False,True)]
    idle = [totals[True,r,False] for r in (False,True)]
    assert normal==[525,pub.NORMAL[8]] and idle==[489,pub.QUIET[8]]
    return dict(normal=normal,quiet=idle)


def linked(root,archive,firmware):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,*rest = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = pub.batch.a.tx.w.cold_boot.linked.Image(archive,pub.batch.a.tx.w.image.BOARD)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xe046:'r23, 0x02',0xe06e:'r18, 0xfa',
        0xe072:'.+4',0xe0d4:'z, r15',0x8eb8:'r24, 0x00',0x1f430:'r30, 0x7f'})
    return readers((ins,*rest),code,img,firmware),flow(code,ins),img


def slices(img):
    """One representative ADC addition for every possible aggregate value."""
    low,high = limits(CUT)
    cpu = pub.batch.Piece(img)
    cpu.r[28:30] = (0x2000).to_bytes(2,'little')
    def trial(prior,value):
        cpu.put(0x78,value,2)
        cpu.put(0x7a,0x97)
        cpu.put(0x38,0)
        cpu.put(0x88f,1)
        cpu.put(0x4d7,1)
        cpu.put(0x4d8,0)
        cpu.put(0x94,100,2)
        cpu.put(0x4f1,50,2)
        cpu.put(pub.POSITION,0)
        cpu.put(0x88c,0x4c)
        cpu.put(adc.COUNT,31)
        cpu.put(adc.SUM,prior,2)
        before = cpu.cy
        cpu.part(adc.SAMPLE,adc.END)
        assert cpu.get(VALUE,2)==(prior+value)>>3
        assert cpu.get(pub.POSITION)==1 and not cpu.get(adc.COUNT) and not cpu.get(adc.SUM,2)
        assert 0xe332 in cpu.steps and cpu.steps.count(0xe048)==3
        return cpu.cy-before
    # Positive and negative controls at both domain edges.
    for total,expected in ((7,255),(8,251),(32735,251),(32736,255)):
        value = min(total,1023)
        assert trial(total-value,value)==expected
        assert (RAIL in cpu.steps)==(expected==255)
    path = None
    for total in range(low,high+1):
        prior = min(total,low+8*1023)
        assert 0<=total-prior<=1023 and trial(prior,total-prior)==251
        if path is None:
            path = cpu.steps
            assert RAIL not in path and VALID in path
        assert cpu.steps==path and cpu.get(0x88c)==0x4f
    # The last B in the 64-byte interval starts a fresh batch.
    for value in range(1024):
        cpu.put(0x78,value,2)
        cpu.put(0x7a,0x97)
        cpu.put(adc.COUNT,0)
        cpu.put(adc.SUM,0,2)
        before = cpu.cy
        cpu.part(adc.SAMPLE,adc.END)
        assert cpu.cy-before==30 and cpu.get(adc.COUNT)==1 and 0xe042 not in cpu.steps
        assert cpu.get(adc.SUM,2)==value and cpu.get(VALUE,2)==high>>3
    return high-low+1


def run(root,archive,firmware,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    assert z.start(z.SEED)==40153 and z.END==41599
    assert adc.window(23,36240)==31
    table = pub.poll.calendar(63)
    assert [(v['n'],v['flag'],v['count']) for v in table['b'][-2:]]==[
        (BATCH,36241,31),(FRAME,40337,0)]
    original,seen = pub.prices,[]
    def inspect(*args):
        seen.append(prices(*args))
        return original(*args)
    with redirect_stdout(sys.stderr),patch.object(pub,'prices',inspect):
        report = pub.run(root,archive,traces)
        assert report['quiet']==pub.QUIET
        readers_seen,area,img = linked(root,archive,firmware)
        count = slices(img)
    timing, = seen
    lo,hi = limits(CUT)
    return dict(build=2995,phase=z.CUT,memory=z.SEED[1]['state'],bytes=list(CUT),
                sums=[lo,hi],raw=[lo>>3,hi>>3],cases=count,lastSamples=1024,
                timing=timing,consumers=readers_seen,through=z.END,nodes=area,
                conditional=True,serverProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    action = sys.argv[1]
    if action=='cut':
        assert len(sys.argv)==3
        result = snapshot(Path(sys.argv[2]).read_bytes())
    elif action=='replay':
        result = replay(*(Path(s).resolve() for s in sys.argv[2:]))
    else:
        result = run(*(Path(s).resolve() for s in sys.argv[1:]))
    print('WAIT_RXSAMPLE',json.dumps(result,sort_keys=True))
