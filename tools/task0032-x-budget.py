#!/usr/bin/env python3
"""RF2000 queue refill sensitivity for a synthetic extension of the short V1 geometry.

Input is generated only, including the 256-frame arrival fixture. X starts at
1432 steps. Other unused spatial axes remain at zero. Time here is the sum of
requested primary periods. The two feeder clocks drive the rate estimator only. There is no
host feedback, UART, IRQ duration or physical wall clock in this part.
"""
from hashlib import sha256
from pathlib import Path
import runpy
import json
from heapq import heappop, heappush
from itertools import count
from unittest.mock import patch
from zipfile import ZipFile
import struct
import subprocess
import sys
import tempfile

HARNESS = '9aff2d78927cf559df76a688539016c52cec66277cd9304a43cd8216677887fd'
WIRE = '5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'


def series(count):
    raw = bytearray()
    for i in range(1, count+1):
        frame = struct.pack('<HHBfff', 0x1cd, i+14, 1, i/16, i/256, 4500)
        a = b = 0
        for byte in frame:
            a = (a+byte) % 255
            b = (b+a) % 255
        raw.extend(frame+bytes((a,b)))
        yield '%d 1 0 %s 0 0 1 %s 4500\n' % (i+14, i/16, i/256)
    assert len(raw) == 19*count and sha256(raw[:4864]).hexdigest() == WIRE


def assemble(root, harness, work):
    assert sha256(harness.read_bytes()).hexdigest() == HARNESS
    h = runpy.run_path(str(harness))
    events = h['EVENTS']
    for old, new in [
        ('inject=drop;', '''inject=0;
setXAxisSteps(1432,1432/scale[0]);
cartesianPlanner.setAxisSteps(0,1432);
moveTarget.setMachineMM(0,1432/scale[0]);
xyMotion.setMotorSteps(0,1432);
observed[0]=pos[0]=done[0]=1432;
unsigned requested=0;'''),
        ('    settleECompare();','    requested=unsigned(delay);\n    settleECompare();'),
        ('            for(int k=1;k<=n;k++) {','''            uint64_t ticks=0;
            const auto vMax=m.stepProfile.vMax;
            const auto vStart=m.stepProfile.vStart;
            const auto vEnd=m.stepProfile.vEnd;
            const bool same=m.joinFlags&FLAG_JOIN_GRID;
            for(int k=1;k<=n;k++) {'''),
        ('                tick();','                assert(requested>=512); if(currentLine>=79) assert(requested>=1401); ticks+=requested;\n                tick();'),
        ('            const unsigned turn=', r'''            std::printf("%d %d %d %u %u %u %u %u %u %llu %u\n",currentLine,n,dist[3],depth,
                unsigned(vMax),unsigned(vStart),unsigned(vEnd),unsigned(same),unsigned(second),
                (unsigned long long)ticks,unsigned(bool(ring.active())));
            const unsigned turn=''')]:
        events = h['once'](events, old, new)
    prod = h['once'](h['PRODUCE'],'    ++g1;', '''    if(drop) clockMs=1000+g1*19000u/unsigned(drop);
    ++g1;''')
    build=h['build']
    build.__globals__.update(PRODUCE=prod, EVENTS=events, EVENT_CHECKS='', SUMMARY='''
assert((g1==256 || g1==2560) && sent==g1 && sent==used && !zero && !resets && warm==4);
assert(done[0]==std::lround(float(g1)*scale[0]/16) && !done[1] && !done[2] && done[3]==int(g1/256)*280);
assert(!extrusionPlanner.stepRemainder() && nslot==unsigned(1422+done[0]-10));
return 0;
''')
    return build(root, work, h['PRINTER'][1], events=True)


def measure(exe, limit, count, rate=0):
    payload = (f'{limit} {rate}\n'+''.join(series(count))).encode()
    out = subprocess.check_output([exe,'queue-grid'],input=payload)
    rows = [tuple(map(int,r.split())) for r in out.splitlines()]
    assert len(rows)==count
    for i,(line,n,e,d,cap,start,end,grid,second,ticks,join) in enumerate(rows,1):
        assert line==i+14 and (n==1422 if i==1 else n in (9,10))
        assert e in (1,2) and 1<=d<=limit and 0<cap<=31250
        assert grid in (0,1) and second in (0,1) and join in (0,1)
        assert ticks>=n*512
        if line>=79:
            assert cap<=11428 and ticks>=n*1401
    mid = rows[64:192]
    slots = sum(r[1] for r in mid)
    ticks = sum(r[9] for r in mid)
    budget = 128*19*800
    speed = 16_000_000*slots/(ticks*152.38)
    assert slots==1219 and sum(r[2] for r in mid)==140 and all(r[7] and r[10] for r in mid)
    assert sum(r[8] for r in mid)==6
    if rate:
        assert rate in (4000,20000)
        if limit in (7,15,26,28,33,40):
            print('SUPPLY',rate,limit,ticks,round(16_000_000*128*19/ticks,2),
                  min(r[4] for r in mid),max(r[4] for r in mid),flush=True)
        return rows
    assert (ticks<=budget)==(limit>=26) and (ticks==slots*1401)==(limit>=32)
    if count==256 and limit in (5,10,11,20,24,25,26,32,40):
        print('HOST',limit,slots,ticks,budget,round(16_000_000*128*19/ticks,2),round(speed,3),flush=True)
    return rows


def paths(g, root, ins, extra):
    serial = count()
    seen = {root:0}
    queue = [(0,next(serial),root)]
    while queue:
        d,i,x = heappop(queue)
        if seen[x]!=d:
            continue
        nd = d+1+(ins[x[0]][1] in extra)
        for y in g.successors(x):
            if y not in seen or nd<seen[y]:
                seen[y]=nd
                heappush(queue,(nd,next(serial),y))
    assert len(seen)==len(g)
    return seen

def inspect(z, board, root_path):
    summary=json.loads(z.read('summary.json'))
    elf=sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
    assert summary['targets'][board]['elf_sha256']==elf
    tr=json.loads(z.read('task0032/linked-transport.json'))['boards'][board]
    assert tr['elf_sha256']==elf
    listing=z.read(board+'/disassembly.txt')
    assert sha256(listing).hexdigest()==tr['disassembly_sha256']
    irq=json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]['17']
    assert irq['conditionalOwnCpuBudget']['completedSlotBound']['maximumCompletedSlots']==1
    for name in ('Pins.h','Printer.h','FastIO.h','Motion.h','StepExecutor.cpp','CompareDeadline.h','HAL.cpp'):
        data=z.read(board+'/build/sketch/'+name).split(b'\n',1)[1]
        assert data==(root_path/'Repetier'/name).read_bytes()
    # Actual pin identity. Direct and guarded actors are excluded here.
    pin=z.read(board+'/build/sketch/Pins.h')
    assert pin.count(b'#define X_STEP_PIN 54\n')==pin.count(b'#define X_STEP_PIN ')==2
    assert b'Pin<54> : detail::PortPin<detail::Port::F, 0>' in z.read(board+'/build/sketch/FastIO.h')
    assert b'constexpr int FOR_QUEUE = 1;' in z.read(board+'/build/sketch/Motion.h')
    found=[]
    sys.path.insert(0,str(root_path/'tools/task0034'))
    src=runpy.run_path(str(root_path/'tools/task0034/irq-mask-cfg.py'))
    namespace=src['inventory'].__globals__
    original=namespace['admission_blocked_states']
    syms={name:(int(a,16), int(size,16)) for a,size,typ,name in
          (s.split(None,3) for s in z.read(board+'/symbols.txt').decode().splitlines() if len(s.split(None,3))==4)}
    root_pc=syms['__vector_17'][0]
    (move,size), = [v for k,v in syms.items() if k.startswith('long StepExecutor::performMove<(unsigned char)1>')]
    def capture(g,ins):
        root=next(iter(g))
        if root[0]==root_pc:
            pins={p[0] for p in g if ins[p[0]][1]=='sbi' and ins[p[0]][2].startswith('0x11, 0')}
            rises=sorted(pc for pc in pins if move<=pc<move+size)
            assert len(g)==irq['states'] and len(pins)==2 and len(rises)==1
            rise,=rises
            assert ('%x:\t88 9a' % rise).encode() in listing
            # Every opcode costs at least one cycle. Charge a second one
            # only for PUSH, LDS and STS in the ATmega2560 model.
            def verify(extra, expected):
                d=paths(g,root,ins,extra)
                best=min(d[x] for x in d if x[0]==rise)
                assert best==expected, (board,best,expected)
                return d
            assert len(verify(set(),228))==len(g)
            d=verify({'push','lds','sts'},318)
            # Inject an impossible entry-to-pulse shortcut and remove loads
            # from the charge separately. Both must invalidate the result.
            for fake,extra in ((True, {'push','lds','sts'}),(False,{'push','sts'})):
                sentinel=next(x for x in d if x[0]==rise)
                if fake:
                    assert not g.has_edge(root,sentinel)
                    g.add_edges_from([(root,sentinel)])
                try:
                    verify(extra,318)
                except AssertionError:
                    pass
                else:
                    raise AssertionError('changed prefix accepted')
                finally:
                    if fake:g.remove_edge(root,sentinel)
            found.append((rise,318))
        return original(g,ins)
    with patch.dict(namespace,admission_blocked_states=capture):
        src['inventory'](z,board,constant_pwm=True)
    (pc,minimum),=found
    print('PREFIX',board,hex(pc),228,minimum,'controls=2',flush=True)
    return minimum


def ceiling(rows, prefix):
    # The admitted 127-byte host charges complete frames. Round outstanding
    # UP, allow two FIFO entries, another in flight and two moves per slot.
    pending=(127+19-1)//19 + 2 + 1 + 2*40
    assert len(rows)==2560 and pending==90
    completed=rows[64:-pending]
    assert len(completed)==2406 and all(r[10] for r in completed)
    slots=sum(r[1] for r in completed)
    assert slots==22914 and all(r[9]>=1401*r[1] for r in completed)
    # First to last X rise only. No credit for the initial motion, the
    # first period, any trailing retirement or other work. Clamp and CMP
    # must preserve the nominal delay. No clock counted twice.
    clocks=(slots-1)*(1401+prefix)
    chars=len(rows)*19
    assert clocks>chars*800
    return clocks,chars,chars*16_000_000/clocks


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    source,checkout,harness,sha,digest=sys.argv[1:]
    root=Path(checkout).resolve()
    assert sha256(Path(source).read_bytes()).hexdigest()==digest
    with ZipFile(source) as z:
        a=json.loads(z.read('summary.json'))
        assert a['sha']==json.loads(z.read('task0032/irq-cpu.json'))['testedMerge']==sha
        assert sha==json.loads(z.read('task0032/linked-transport.json'))['candidate_sha']
        assert not a['failures'] and len(a['targets'])==4
        bounds={b:inspect(z,b,root) for b in sorted(a['targets'])}
    with tempfile.TemporaryDirectory() as work:
        exe=assemble(root,Path(harness),Path(work))
        for limit in range(5,41):
            short=measure(exe,limit,256)
            long=measure(exe,limit,2560)
            assert short[64:192]==long[64:192]
            clocks,chars,rate_ceiling=ceiling(long,bounds['RF2000'])
            for rate in (4000,20000):
                paced=measure(exe,limit,2560,rate)
                assert [r[:3] for r in paced]==[r[:3] for r in long]
                assert ceiling(paced,bounds['RF2000'])==(clocks,chars,rate_ceiling)
            try:
                ceiling(long,0)
            except AssertionError:
                pass
            else:
                raise AssertionError('no entry charge should be inconclusive')
        print('RF2000 conditional only',sha,clocks,chars,round(rate_ceiling,2),'releaseProof=False')
