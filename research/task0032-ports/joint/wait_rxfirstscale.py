"""X44 #2995. Neutral DigitCompensation speed scale after publication of N15."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfront as front, wait_rxstop as stop, wait_rxwakeup as wake

SPEED,FACTOR,SCALE = 0x346,0x352,0x356
ONE = 0x3f800000
SETTER = 0x1a11e
READS = {0x2cce2,0x2cce6,0x2dd54,0x2dd58}
SAMPLE = wake.sample
ROW = dict(at=wake.CUT,memory=wake.PIN,speed=0,factor=ONE,scale=0)


def fields(mem):
    if len(mem)!=8704 or mem[SPEED] or mem[FACTOR:SCALE+2]!=bytes.fromhex('0000803f0000'):
        raise ValueError('Expected zero speed percent, unit feedrate and neutral scale')
    return ROW.copy()


def sample(meta,mem,regs):
    assert SAMPLE(meta,mem,regs)['cut']==77695
    return fields(mem)


def replay(*args):
    with patch.object(wake,'sample',sample):
        return wake.replay(*args)


def window(raw):
    if raw!=('WAIT_RXSCALECUT '+json.dumps(ROW,sort_keys=True)+'\n').encode():
        raise ValueError('Expected bound neutral scale at the first return after N15')
    return ROW.copy()


def source(files):
    order = wake.w.job.mesh.ordered
    calls = {name:text.count('.setFlowProfile(') for name,text in files.items() if '.setFlowProfile(' in text}
    assert calls=={'StartLine.cpp':2,'UiSettings.cpp':4,'GCodeMotion.cpp':1,'EepromZoneLive.cpp':1}
    order(files,'DigitCompensation.h','void setFlowProfile(','profile_ = profile;',
          'uint16_t intervalScale() const { return intervalScale_; }',
          'if (bedCompensation)','if (filter(digits))','updateFlow(flowAllowed());',
          'neutralizeFactors();','publishIntervalScale(feedrateFactor_ == 1.0f',
          'if (profile_.speedPercent)','} else {','feedrateFactor_ = 1.0f;',
          'void neutralizeFactors()','feedrateFactor_ = 1.0f;',
          'if (intervalScale_ != scale)','InterruptProtectedBlock lock;','intervalScale_ = scale;')
    order(files,'StepExecutor.cpp','queuedCadenceScale=UINT16_MAX;',
          'Printer::digitCompensation.intervalScale()','queuedCadenceScale=scale;',
          'Printer::digitCompensation.intervalScale()')
    return calls


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0xafae,'movw r16, r24','movw r26, r24','adiw r26, 0x06','ld r14, x+','ld r15, x')
    row(0x1a15c,'ldi r24, 0x06','movw r30, r28','adiw r30, 0x01','ldi r26, 0x41',
        'ldi r27, 0x03','ld r0, z+','st x+, r0','dec r24','brne .-8')
    one = ('ldi r24, 0x00','ldi r25, 0x00','ldi r26, 0x80','ldi r27, 0x3f')
    row(0x2079a,'rjmp .+400')
    row(0x207e6,*one,*(f'sts 0x{0x34e+i:04x}, r{24+i%4}' for i in range(8)),'rjmp .+284')
    row(0x208c0,'lds r22, 0x0346','and r22, r22','brne .+2','rjmp .+330')
    row(0x20a14,*one,'rjmp .-544','ldi r23, 0x00','ldi r22, 0x00','rjmp .-180')
    row(0x2092c,*(f'lds r{12+i}, 0x{FACTOR+i:04x}' for i in range(4)),
        'ldi r18, 0x00','ldi r19, 0x00','ldi r20, 0x80','ldi r21, 0x3f',
        'movw r24, r14','movw r22, r12','call 0x3b9ac','and r24, r24','brne .+2','rjmp .+204')
    row(0x20988,'lds r24, 0x0356','lds r25, 0x0357','cp r24, r22','cpc r25, r23',
        'breq .+14','in r24, 0x3f','cli ','sts 0x0357, r23','sts 0x0356, r22')
    row(0x2cce2,'lds r16, 0x0356','lds r17, 0x0357')
    row(0x2dd54,'lds r24, 0x0356','lds r25, 0x0357')


def slices(archive):
    batch = wake.w.batch
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    cpu = batch.Piece(img)
    for speed in range(256):
        cpu.put(SPEED,speed,1)
        cpu.part(0x208c0,0x208ca,0x208c8)
        assert cpu.pc==(0x208ca if speed else 0x208c8)
    cpu.put(SPEED,0,1)
    paths = {}
    for entry in (0x2079a,0x207e6,0x208c0):
        for old in (0,65535):
            cpu.put(FACTOR,ONE,4)
            cpu.put(SCALE,old,2)
            cpu.part(entry,0x209a4)
            assert cpu.get(FACTOR,4)==ONE and cpu.get(SCALE,2)==0
            assert (0x20998 in cpu.steps)==bool(old)
            if not old:
                paths[entry] = [p for p in cpu.steps if p<0x3b9ac]+[0x209a4]
    return paths


def routes(ins,g,r,c,code,paths):
    d = front.d
    op = partial(front.fault.dms.axes.op,ins)
    prefix = set(range(d.MACHINE,0xafb8,2))
    assert all(g[p]=={p+2} for p in prefix)
    def record(p):
        prefix.add(p)
        return op(p)
    assert set(d.ENTRY)=={104,105,110,114,400}
    assert {m:d.dispatch(record,g,m) for m in d.ENTRY}==d.ENTRY and not prefix&c.keys()
    roots = {d.HEAD,*d.ENTRY.values()}
    def reach(gates,skip=frozenset((d.MACHINE,d.ACTION))):
        return prefix|front.ack.paths((ins,g|gates,r,c),roots,skip)
    full = reach({})
    assert {p for p in full if not g[p] and ins[p][1]!='ret'}=={0x70ca}
    callers = {0xc7fc,0x13f2e,0x35522,0x378c0,0x37c70}
    assert r[SETTER]==callers and all(c[p]==SETTER for p in callers)
    profile = callers|{SETTER,0x1a168}
    assert not profile&full
    assert callers&reach({},{d.MACHINE})=={0x13f2e,0x35522}
    assert callers&reach({},{d.ACTION})==callers-{0x13f2e}
    writes = stop.tick.poll.marker.writes
    assert not writes(op,ins,SPEED)
    stores = set()
    for i in range(4):
        pcs = writes(op,ins,FACTOR+i)
        assert pcs=={p+4*i for p in (0x207fe,0x2091c,0x20a02,0x37c8c)}
        stores.update(pcs)
    assert writes(op,ins,SCALE)=={0x2099e,0x37cb0} and writes(op,ins,SCALE+1)=={0x2099a,0x37cac}
    publish = {0x2099a,0x2099e,0x37cac,0x37cb0}
    reads = {p for p in ins if ins[p][1]=='lds' and op(p)[1].endswith((', 0x0356',', 0x0357'))}
    assert reads==READS|{0x20988,0x2098c,0x37c9c,0x37ca0}
    raw = stop.tick.phase.timer.raw
    for vector in raw.VECTORS:
        pcs = raw.audit(code,vector)[1]
        assert not pcs&(profile|stores|publish)
        assert pcs&reads==(READS if vector==17 else set())
    assert stores&full==stores-set(range(0x37c8c,0x37c9c,4))
    assert publish&full=={0x2099a,0x2099e}
    steps = guard_paths(g,r,paths,reach,stores,publish)
    return dict(setterCalls=len(callers),steps=steps)


def guard_paths(g,r,paths,reach,stores,publish):
    # Check every incoming edge at each step before using that step's branch result.
    assert set(paths)=={0x2079a,0x207e6,0x208c0}
    gates = {}
    prior = 0
    for p in (0x208c6,0x2094e,0x20978,0x20982,0x20994):
        seen = reach(gates)
        if p==0x2094e:
            assert stores&seen==set(range(0x207fe,0x2080e,4))
        incoming = {}
        for path in paths.values():
            if p not in path:
                assert p==0x208c6
                continue
            end = path.index(p)
            start = path.index(prior) if prior in path else 0
            for a,b in zip(path[start:end],path[start+1:end+1]):
                assert gates.get(a,g[a])=={b}
                incoming.setdefault(b,set()).add(a)
            assert len(g[p])==2 and path[end+1] in g[p]
            assert gates.setdefault(p,{path[end+1]})=={path[end+1]}
        assert incoming and all(r[b]&seen==ps for b,ps in incoming.items())
        prior = p
    assert not reach(gates)&publish
    return {hex(p):hex(next(iter(to))) for p,to in gates.items()}


def run(root,archive,sources,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    row = window(report.read_bytes())
    calls = source(wake.w.job.sense.sources(sources))
    with patch.object(front.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = front.fault.prepare(archive,root)
    build = front.fault.builds.inspect(archive)
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x1a162:'r26, 0x42',0x208c0:'r22, 0x0345',
        0x20a18:'r26, 0x81',0x2094e:'.+4',0x20994:'.+12',0x2cce2:'r16, 0x0355'})
    result = routes(ins,g,r,c,build.flash[:build.text_size],slices(archive))
    return dict(build=2995,cut=row,calls=calls,scale=0,conditional=True,
                physicalAcceptance=False,releaseProof=False,**result)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions')
    args = [Path(s).resolve() for s in sys.argv[2:]]
    if sys.argv[1]=='replay':
        print('WAIT_RXSCALECUT',json.dumps(replay(*args),sort_keys=True))
    elif sys.argv[1]=='check':
        print('WAIT_RXFIRSTSCALE',json.dumps(run(*args),sort_keys=True))
    else:
        raise ValueError('Expected replay or check')
