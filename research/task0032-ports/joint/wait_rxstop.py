"""X44 #2995. No featureTick until the last byte's read deadline."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxshift as shift, wait_rxtick as tick, wait_rxgrant as grant

FEATURE,SET,LOAD,CLEAR = 0x4d1,0xe002,0x9f5e,0x9f66
PIN = 'cd4fc018f3631f53929eb21a16ca3b7e4a52c6554236e094568f905086b708f4'


def snapshot(mem):
    if len(mem)!=8704 or mem[FEATURE] or mem[tick.TICK] or mem[tick.COUNT:tick.COUNT+2]!=b'\x2d\x00':
        raise ValueError('Different counter or pending tick')
    if sha256(mem).hexdigest()!=PIN:
        raise ValueError('Different state')
    return dict(at=shift.MARK,memory=PIN,counter=mem[tick.COUNT],feature=mem[FEATURE])


def replay(*args):
    snapshots = []
    class Check(shift.win.watch.Pause):
        def boundary(self,pc):
            if self.cy==shift.MARK:
                assert pc==self.pc==self.at_loop==0x36304 and self.idx==1
                assert not self.skip and self.moment and self.cy-self.moment>240000
                assert not self.irq and len(self.commands)==1 and len(self.reads)==4
                snapshots.append(snapshot(bytes(self.mem)))
                raise shift.Finished
            return super().boundary(pc)
    try:
        shift.win.simulate(*args,None,Check)
    except shift.Finished:
        row, = snapshots
        return row
    raise AssertionError('No grant boundary')


def anchors(ins):
    op = partial(grant.fault.dms.axes.op,ins)
    assert [op(p) for p in (SET,0x8fea,LOAD,0x9f62,0x9f64,CLEAR,0x9f6a,0x3339c)]==[
        ('sts','0x04d1, r24'),('sts','0x04d1, r1'),('lds','r24, 0x04d1'),
        ('and','r24, r24'),('breq','.+8'),('sts','0x04d1, r1'),
        ('call','0x3338e'),('call','0x32a56')]


def gates(ins,g,r,c,code):
    op = partial(grant.fault.dms.axes.op,ins)
    anchors(ins)
    grant.fault.reject_changes(anchors,ins,{SET:'0x04d0, r24',0x8fea:'0x04d1, r24',
        LOAD:'r24, 0x04d0',0x9f64:'.+4',CLEAR:'0x04d1, r24',0x9f6a:'0x33390'})
    tick.anchors(ins)
    assert tick.poll.marker.writes(op,ins,FEATURE)=={SET,0x8fea,CLEAR}
    assert not any(FEATURE in s for s in tick.poll.marker.objects.expected().values())
    tick.poll.chain(r,LOAD,0x9f62,0x9f64,CLEAR,0x9f6a)
    assert g[0x9f64]=={CLEAR,0x9f6e} and r[0x3338e]=={0x9f6a} and r[0x32a56]=={0x3339c}
    excluded = {CLEAR,0x9f6a,0x3338e,0x32a56,0x32fe2,0xa710}
    for v in tick.phase.timer.raw.VECTORS:
        pcs = tick.phase.timer.raw.audit(code,v)[1]
        assert pcs&(excluded|{SET,tick.LOAD})==({SET,tick.LOAD} if v==22 else set())
    assert grant.front.routes(ins,g,r,c)==39736
    start = {grant.d.HEAD,*grant.d.ENTRY.values()}
    f = grant.front
    skip = grant.ack.NORMAL|f.MOTION|f.HOT|f.PAUSE|f.FAILURE
    def visit(graph):
        return grant.ack.paths((ins,graph,r,c),start,skip)
    before = visit(g)
    after = visit(g|{0x9f64:{0x9f6e}})
    assert excluded<=before and not after&excluded
    assert {LOAD,0x9f6e}<=after and not {SET,tick.LOAD}&before
    assert (len(before),len(after))==(39736,37564)
    return dict(before=len(before),after=len(after),excluded=sorted(map(hex,excluded)))


def bound(counter,n):
    if type(counter) is not int or type(n) is not int or not 0<=counter<391 or n<0:
        raise ValueError('Expected counter and number of possible B visits')
    limit = 196 if counter<196 else 391
    if counter+n>=limit:
        raise ValueError('A feature tick is possible')
    return counter+n


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    from joint import wait_rxpoll as poll
    tick.host.methods()
    with patch.object(grant.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = grant.fault.prepare(archive,root)
    build = grant.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    edges = gates(ins,g,r,c,code)
    assert tick.pwm(code,ins,irq['cost'])==206
    b = tick.batch
    img = b.a.tx.w.cold_boot.linked.Image(archive,b.a.tx.w.image.BOARD)
    for count in range(tick.EVERY):
        cpu = b.Piece(img)
        cpu.put(tick.COUNT,count,2)
        cpu.put(FEATURE,0)
        cpu.part(tick.LOAD,0xe006)
        post = count+1 in (196,391)
        assert (SET in cpu.steps)==post and cpu.get(FEATURE)==int(post)
        assert cpu.get(tick.COUNT,2)==(count+1)%391

    old,seen = 25460,0
    assert shift.MARK==tick.MARK==114628895
    for ms,(pin,_) in tick.host.actual.PINS.items():
        data = tick.host.actual.load(traces/f'pause-{ms}.json',pin)
        seed = poll.seed(data)
        assert data['states'][2]['at']==shift.MARK and seed['origin']==shift.MARK+10000
        assert data['rows']['22'][old-1][-1]<shift.MARK<data['rows']['22'][old][0]
        seen += 1
    assert seen==4 and old%tick.EVERY==45 and poll.BASE-old==3
    # For each possible first late read, only earlier reads serve as witnesses.
    possible = [poll.BASE-old+len(poll.calendar(i)['b']) for i in range(64)]
    peak = bound(45,max(possible))
    assert max(possible)==13 and peak==58 and tick.END==seed['origin']+poll.SPAN
    return dict(build=2995,at=shift.MARK,memory=PIN,counter=45,feature=0,
                maxB=max(possible),maxCounter=peak,through=tick.END,paths=edges,
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    capture = sys.argv[1:2]==['replay']
    action = replay if capture else run
    args = sys.argv[2:] if capture else sys.argv[1:]
    print('WAIT_RXSTOP',json.dumps(action(*(Path(s).resolve() for s in args)),sort_keys=True))
