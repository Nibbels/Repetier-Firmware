"""X44 #2995. Bind the first idle continuation to the last physical Z sample."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxstop as stop, wait_rxorigin as origin
from joint import wait_rxpair as pair

w,epoch = origin.w,origin.t.epoch

shift = stop.shift
CUT = shift.START-12
THIRD = 114631715


def replay(*args):
    sample = []
    class Probe(shift.win.watch.Pause):
        def boundary(self,pc):
            if self.cy>=shift.MARK:
                if self.cy==shift.MARK:
                    assert self.pc==pc==self.at_loop==0x36304 and self.idx==1
                    stop.snapshot(bytes(self.mem))
                if pc==0x3121c:
                    sample.append((self.cy,self.t1epoch,self.cy-self.t1epoch))
                if self.cy>=CUT and self.t==CUT:
                    assert len(sample)==1 and self.cy<shift.START
                    sample.append(dict(cut=self.cy,pc=pc,last=self.t1epoch,age=self.get(0x208,4,True),
                        skip=self.mem[0x20c],level=self.mem[0x20d],z=[self.get(k,4,True)
                        for k in (0x45e,0x46a,0x46e,0x47e)],wait=self.get(0x4ff,4),
                        pin=[self.get(a) for a in (0x100,0x101,0x102,0x109,0x10a,0x10b)],
                        state=sha256(self.mem).hexdigest()))
                    raise shift.Finished
            return super().boundary(pc)
    try:
        shift.win.simulate(*args,None,Probe)
    except shift.Finished:
        return sample
    raise AssertionError('No initial Timer1 flag')


# Keep both DIR values. The effective level and the endstop are independent.
GATES = {
    # No missed credit, unsaturated clock, clear compare flag.
    0xe62c:0xe6a4,0xe6be:0xe6c2,0xe6d8:0xe6e2,0xe796:0xe798,
    0xe858:0xe85a,0xe862:0xe864,0x31130:0x31134,0x31010:0x31014,
    0x3122a:0x3122c,0x3125a:0x31262,
    # No terminal, scan or direct movement. No active line. Residual <= 3000.
    0x310b4:0x310b8,0x310bc:0x310c0,0xec2c:0xec30,0xec34:0xec38,
    0x30f10:0x30f14,0x30f18:0x30f1c,0x30f20:0x30f24,0x30fbe:0x30fc0,
    0xe7e2:0xe7e4,0xe816:0xe822,
    # 9 or 10 outstanding, within motor limit. No reset inside level().
    0x310f0:0x31128,0x30f8e:0x30fb0,0x30ff0:0x30ff2,0xec84:0xec88,
    0xec92:0xec96,0x1fe7e:0x1fe80,0x283f6:0x283f8,0x28404:0x28408,
    0x28410:0x28412,0x2842e:0x28430,0x2843c:0x28440,0x3128e:0x31290,
    # Positive elapsed; the next deadline is ahead at the retry probe.
    0x31154:0x31158,0x31162:0x3116e,0x31042:0x31044,0x31052:0x3105c,
    0x31076:0x31078,0x3108c:0x3108e,
}


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),item,op(pc))
            pc += ins[pc][0]
    row(0x1fe56,*(f'lds r{16+j}, 0x{0x45e+j:04x}' for j in range(4)),
        *(f'lds r{20+j}, 0x{0x47e+j:04x}' for j in range(4)),
        'cp r16, r20','cpc r17, r21','cpc r18, r22','cpc r19, r23',
        'brge .-62','lds r24, 0x0100','lsr r24','andi r24, 0x01','rjmp .-58')
    row(0x1fe50,'ldi r25, 0x01','eor r24, r25','rjmp .-20')
    row(0x28408,'cpi r18, 0x92','sbci r19, 0x8e','sbci r20, 0x01','cpc r21, r1',
        'brcc .+58','mov r19, r30','andi r19, 0x0f')
    row(0x28436,'ldi r25, 0x10','sub r25, r18','cp r19, r25','brcc .+2')
    row(0x31004,'cpse r24, r1','rjmp .-120','lds r12, 0x0084')
    row(0xe83c,'lds r24, 0x0084','lds r25, 0x0085','subi r24, 0x80','sbci r25, 0xff',
        'cp r24, r18','cpc r25, r19','brcc .+2','movw r24, r18','sts 0x0089, r25',
        'sts 0x0088, r24','sbis 0x16, 1','rjmp .+6','ldi r18, 0x01',
        'sts 0x020c, r18','sbis 0x16, 1','rjmp .+1194')


def prices(h,op,cost):
    result = {}
    seen = set()
    for path in ('idle','resume'):
        g = w.restrict(h,w.ORIGIN|GATES,path)
        seen.update((u[0],v[0]) for u,v in g.edges)
        for tag,pc in (('early',0x3119c),('denied',0x311b2),('pulse',0x311e8)):
            if path=='resume' and tag=='early':
                continue
            pivot, = [u for u in g if u[0]==pc]
            q = g.subgraph(nx.ancestors(g,pivot)|nx.descendants(g,pivot)|{pivot})
            order = list(nx.topological_sort(q))
            openings = w.guaranteed(q,order,op)
            at = {w.START:(8,8)}
            for u in order[1:]:
                at[u] = tuple(f(at[p][k]+cost(p,u) for p in q.pred[u])
                              for k,f in enumerate((min,max)))
            def one(addr):
                t, = [at[u] for u in q if u[0]==addr]
                return t
            slots = [at[u] for u in order if u in openings]
            curve = w.curves(q,op,cost)
            assert curve['minimum']==len(slots)==10
            assert at[w.END][1]+5==curve['full']==one(0xe83c)[1]+113
            assert curve['ret'][0]==curve['full']-slots[-1][1]
            result[path+'-'+tag] = dict(slots=slots,step=one(0x31128),retry=one(0x31008),
                probe=one(0xe83c),reti=curve['full'],tail=curve['ret'][0])
    assert GATES.items()<=seen
    return result


def linked(root,archive):
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    epoch.paths(code,ins,irq)
    origin.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x1fe80:'r24, 0x0109',0x1fe50:'r25, 0x00',
        0x28408:'r18, 0x91',0x2843c:'.+0',0x31004:'r24, r2',0xe844:'r24, 0x7f'})
    h,_ = w.work.phase.irq_graph(code,17)
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    for path in ('idle','resume'):
        origin.measure(w.restrict(h,w.ORIGIN,path),op,cost,path)
    paths = prices(h,op,cost)
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    return paths,img


SEED = [(114631740,114631196,544),
        dict(age=4141,cut=114638884,last=114635882,level=12,pc=0x90d6,
             pin=[255,56,135,255,71,130],skip=0,wait=0,z=[3,13,3,256000],
             state='d83688ef0780c5ca9a32bdf3272fa6b990b7fe32f2e6c7affc7396f812da66f2')]
F11,F12,PLAIN,END = 32999,34861,36000,41599


def start(seed):
    raw = ('WAIT_RXPHASE '+json.dumps(seed,sort_keys=True)+'\n').encode()
    if sha256(raw).hexdigest()!='d40143c301af0670c80c52d173c826772310a4e8a6df6fa7caea2bf202455727':
        raise ValueError('Different Timer1 or Z prefix')
    (sample,flag,phase),row = seed
    assert row['cut']==CUT+1 and row['last']==CUT-3001
    assert sample==THIRD+25==flag+phase
    assert row['age']==row['last']-sample-1
    assert row['pin'][4]&row['pin'][5]&2 and not row['pin'][1]&2
    age = row['age']+epoch.PERIOD*12
    assert F11==epoch.PHASE+epoch.PERIOD*11
    ticks = epoch.cadence.cadence()[row['level']]
    assert (age,ticks)==(40153,42014)
    assert F11+ticks-age+1==F12 and F11+3001==PLAIN
    return age


def carry():
    """Before +32999 only 52..54 can be charged, even as a second byte."""
    prev = pair.before_idle()
    assert pair.FG[:3]==(208,210,212)
    assert (pair.t.RX,pair.t.READ,pair.t.STEP,pair.t.LIMIT)==(82,33,640,1279)
    # From +32074, even a TX from before 51 has completed. Byte 49
    # cannot survive that cut. Account through RX51 including its RETI.
    cut = 50*640+74
    assert 48*640+1279+49<cut
    done = max(prev['reti'],cut)+6+pair.FG[2]+2*82+pair.publish.QUIET[7]
    assert done==32953<F11
    return done


def split(profile):
    """No fourth TX write. An empty TX inside Timer1 is final."""
    last = profile['slots'][-1][1]
    assert last==440 and profile['probe'][1]==914
    # One carry plus nine admissions can precede the last opening.
    through = F11+last+214+10*82
    assert through<min(36177,36241)
    ends = [i*640 for i in range(51,64) if i*640<=through]
    assert ends==[32640,33280,33920]
    # Before a potential fourth write there is at most one empty
    # (carry) and the other three writes. All writes have offset 42.
    upper = F11+last+214+len(ends)*82+3*74+61
    lower = F11-74+2*640
    assert (upper,lower)==(34182,34205) and upper<lower
    other = 214+len(ends)*82+3*74+2*61
    # First prove retryAt() cannot see an overdue clock even with
    # the wider early-path price from wait_rxorigin.
    assert F11+937+other+4<F12-1
    raised = F11+profile['probe'][1]+other+133
    assert raised==34850<F12
    return dict(done51=carry(),last=through,earlierRx=ends,write4=[upper,lower],
                raisedBy=raised,flags=[F12,PLAIN])


def later(profiles):
    """Only idle decisions after the split, both switch outcomes allowed."""
    cal = pair.b.poll.calendar(63)
    assert [r['flag'] for r in cal['b'][-3:]]==[32145,36241,40337]
    assert cal['o'][-1]['flag']==36177 and cal['o'][-1]['cycles']==80
    assert pair.publish.QUIET[-2:]==(493,381)
    # Up to eleven services, replacing two of them by the two B prices
    # when needed. O fits inside the 82 price.
    budget = 214+11*82+493-82
    resume = max(v['probe'][1] for k,v in profiles.items() if k.startswith('resume-'))
    assert resume==1006
    end = F12+budget+resume+133
    assert end==37527<40337
    # Unsplit +36000 has no additional correction split after service.
    assert PLAIN+budget+1089+133<PLAIN+3001<40337
    double = budget+381-82
    assert double+937+133<3001
    last = end+3001
    assert last==40528 and PLAIN+6002>END
    denied = F11-40153+17*3001
    emitted = F12+13*3001
    assert last+3001<denied<emitted
    assert END-(F11-40153)<102034
    return dict(afterResume=[PLAIN,end],nextIdle=[PLAIN+3001,last],
                noSplitBefore=[denied,emitted],deadline=END)


def slices(img):
    """Exercise both endstop reads independently on the linked instructions."""
    class Slice(w.batch.Piece):
        def boundary(self,pc):
            if pc==0x1fe80:
                self.put(0x100,next(self.endswitch))
            if pc in (0x31128,0x31008,0x3121c,0xe83c):
                self.put(0x84,self.clock[pc],2)
            return super().boundary(pc)
    count = 0
    for first,step,retry,direction in product((0,2),repeat=4):
        cpu = Slice(img)
        for a,v in ((0x673,4),(0x488,1),(0x109,direction),(0x10b,direction),
                    (0x20d,12),(0x6e,5)):
            cpu.put(a,v)
        for a,v in ((0x46a,13),(0x46e,3),(0x45e,3),(0x47e,256000),(0x208,40153-3001)):
            cpu.put(a,v,4)
        cpu.put(0x484,320,2)
        cpu.put(0x88,3000,2)
        cpu.endswitch = iter((first,step,retry))
        cpu.clock = {0x31128:287,0x31008:729,0xe83c:1718}
        cpu.part(0xe61e,0xe666)
        assert (cpu.get(0x88,2),cpu.get(0x4ff,4))==((1861,1139) if first else (3000,0))
        assert not cpu.get(0x20c) and cpu.get(0x20d)==12 and cpu.get(0x46e,4)==3
        cpu.clock = {0x31128:314,0x3121c:560,0x31008:905,0xe83c:1120}
        cpu.part(0xe61e,0xe666)
        assert next(cpu.endswitch,None) is None
        assert cpu.get(0x88,2)==(1248 if first else 3000)
        assert not cpu.get(0x4ff,4) and not cpu.get(0x20c)
        assert cpu.get(0x20d)==(11 if step else 15)
        assert cpu.get(0x46e,4)==cpu.get(0x45e,4)==(4 if step else 3)
        assert (0x311e8 in cpu.steps)==bool(step)
        assert (0x311e2 in cpu.steps)==bool(step and not direction)
        assert cpu.get(0x208,4,True)==(-560 if step else 40153+(1862 if first else 3001))
        count += 1
    # Counterexamples outside the bound. A guard lift is observable, and
    # a missing credit on the first flag would suppress the split.
    assert epoch.slice_case(img,40153,12,1733)==(1861,1139,3)
    assert epoch.slice_case(img,40153,12,1734)==(1862,1138,3)
    assert epoch.slice_case(img,40153-3001,12,1718)==(3000,0,3)
    return count


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    assert epoch.pinned(traces)==7168 and epoch.RISES[-1]==THIRD
    with redirect_stdout(sys.stderr):
        paths,img = linked(root,archive)
        cases = slices(img)
    return dict(build=2995,prefix=SEED,age=start(SEED),split=split(paths['idle-early']),
                paths=paths,continuations=later(paths),cases=cases,conditional=True,
                earlierRxLossExcluded=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    capture = sys.argv[1:2]==['replay']
    args = sys.argv[2:] if capture else sys.argv[1:]
    result = (replay if capture else run)(*(Path(s).resolve() for s in args))
    if capture:
        start(result)
    print('WAIT_RXPHASE',json.dumps(result,sort_keys=True))
