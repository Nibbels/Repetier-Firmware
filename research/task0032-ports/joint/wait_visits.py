"""X44 #2995. Also log the comparisons actually executed and Timer1 return sites."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_observe as watch

SITES = frozenset((0x28454,0x2ca4e,0x2d216,0x31464,0x31478,0x3147c,0xe7a8,
                   0xe7f4,0xe7f6,0xe802,0xe8f4,0xe8f6,0xec24,0xec26))
BUSY,IDLE,UPDATE = 0xf440,0xf572,0xf48e


class Visits(watch.Observed):
    def __init__(self,*args,**kwargs):
        self.decisions,self.sites,self.fg = [],[],None
        super().__init__(*args,**kwargs)

    def boundary(self,pc):
        if pc in SITES and self.sent:
            # Snapshot before arbitration. A returning nested ISR may
            # expose this same boundary again.
            snapshot = (self.cy,pc,self.fg,self.flag(7),self.skip,self.mem[0xc1],self.mem[0xc0],
                        self.mem[0x66a],self.mem[0x66b],self.mem[0x168f],self.get(0x168b,2))
        act = super().boundary(pc)
        if act and self.pc==4*17:
            self.fg = pc
        if pc in SITES and self.sent:
            self.sites.append((*snapshot,self.pc//4 if act else 0))
        if not act and pc in (BUSY,IDLE,UPDATE) and self.sent:
            now = int.from_bytes(self.r[12:16],'little')
            self.decisions.append((self.cy,pc,now,self.get(0x217,4),self.get(0x21b,4),
                                   self.mem[0x724],self.mem[0x21f],self.pair(28)))
        return act

    def record(self,bank):
        data = super().record(bank)
        with self.side.with_suffix('.visits').open('x') as out:
            out.write(json.dumps([self.decisions,self.sites],separators=(',',':'))+'\n')
        return data


PINS = {
    0: '8a6c8bd01037b7f3ee2371bae875c606d521bb72839a752c2cb854415bb8c86c',
    200: '889e043983a5e28b7bfe87c4382b2de54065378723aa95ed899f5f6ab4ee31e3',
    275: '57fce05884984ed9950f24d2db7cb860d7025c20ff2e4584058d2b4e6cf06fbc',
    500: 'db9a7ee2acb2e5dc9356e785a190e2c5d62b69392ba99d56db4e4e3208e70e73',
}


def checked(root,ms):
    from joint.wait_actual import load
    if type(ms) is not int or ms not in watch.DELAYS:
        raise ValueError('Expected one of the four checked visits')
    return load(Path(root)/f'pause-{ms}.visits',PINS[ms])


def selected(row):
    t,pc,fg,enabled,skip,mask,status,head,tail,count,ptr,vector = row
    if (pc not in SITES or not 0<=head<64 or not 0<=tail<64 or not 0<=count<=40
            or vector not in (0,21,22,23,25,26)):
        raise ValueError('Bad Timer1 sample')
    if not enabled or skip:
        assert not vector
        return False
    if vector==26:
        # TX-ready might have been raised in the arbitration itself.
        assert mask&32
    return True


def classify(d,rows,broad,recent):
    from bisect import bisect_right
    from joint.wait_grants import distance
    assert {pc for pc,_ in broad}==SITES and recent<=broad
    assert SITES-{pc for pc,_ in recent}=={0x31478,0x3147c}
    start,stop = d['packets'][0][1],d['acknowledgements'][-1][1]
    timers = d['rows']['17']
    times = [t for _,t,_ in timers]
    assert all(v[2]<=w[1] for v,w in zip(timers,timers[1:]))
    actions = {t:(int(n),r[-1]) for n in ('21','22','23','25','26') for r in d['rows'][n] for t in [r[1]]}
    assert len(actions)==sum(len(d['rows'][n]) for n in ('21','22','23','25','26'))
    fgmap,actual,meet = {},[],[]
    interruptible,armed,unavailable = 0,0,0
    prev = -1
    for row in rows:
        t,pc,fg,enabled,skip,mask,status,head,tail,count,ptr,vector = row
        assert prev<t
        prev = t
        i = bisect_right(times,t)-1
        assert i>=0 and times[i]<t<timers[i][2]
        assert fgmap.setdefault(i,fg)==fg
        assert vector==actions.get(t,(0,))[0]
        if vector:
            assert actions[t][1]<timers[i][2]
        live = selected(row)
        if not start<=t<=stop:
            continue
        if not live:
            unavailable += int((pc,fg) in broad)
            continue
        interruptible += 1
        armed += bool(mask&32)
        if vector==26:
            assert ptr and count
            actual.append((t,pc,actions[t][1]-t))
        if (pc,fg) in broad:
            assert (pc,fg) in recent
            assert not vector and mask==0x98 and status==32 and head==tail
            delta,n = distance(t,t,d['packets'])
            assert delta>0
            meet.append((t,pc,fg,i,ptr,count,delta,n))
    assert [(t,pc) for t,pc,_ in actual]==[(t,pc) for t,pc,*_ in d['nested'] if start<=t<=stop and pc in SITES]
    assert all(cost in (61,74) for _,_,cost in actual)
    assert min(r[-2] for r in meet)==9612
    return dict(ms=d['ms'],interruptible=interruptible,armed=armed,nested=len(actual),
                writes=sum(c==74 for t,pc,c in actual),masked=unavailable,
                matched=len(meet),timers=len({r[3] for r in meet}),active=sum(bool(r[4]) for r in meet),
                empty=sum(not r[5] for r in meet),events=meet)


def run(root,progress):
    from joint import accept, wait_actual as actual
    from joint.wait_dispatch import pairs
    if not __debug__:
        raise ValueError('Assertions required')
    source = accept.checked(Path(progress).read_bytes(),accept.p.sources())
    tables = {r['model'][0]:set(pairs(r['regular'])) for r in source['models'] if r['model'][1:]==[84,1]}
    assert len(tables['broad'])==273 and len(tables['recent'])==214
    data = actual.run(root)
    cases = []
    for ms in watch.DELAYS:
        d = actual.load(Path(root)/f'pause-{ms}.json',actual.PINS[ms][0])
        decisions,rows = checked(root,ms)
        assert all(r[1] in (IDLE,BUSY,UPDATE) for r in decisions)
        cases.append(classify(d,rows,**tables))
    assert [(r['matched'],r['timers'],r['active'],r['empty']) for r in cases]==[
        (3,3,3,0),(6,4,6,0),(7,5,7,0),(10,6,7,3)]
    # Wire distances depend on *future* host choices. A shared visit
    # at the same clock is still the same local observation.
    events = {tuple(r[:6]) for result in cases for r in result['events']}
    assert len(events)==12 and len({r[0] for r in events})==12
    pairsSeen = sorted({(hex(pc),hex(fg)) for t,pc,fg,*_ in events})
    assert len(pairsSeen)==8 and {r[1] for r in pairsSeen}=={'0x91de','0x91e0','0x93a8','0x93aa'}
    return dict(binary=data['binary'],progress=accept.RESULT,runs=cases,pairs=pairsSeen,
                uniqueEvents=len(events),simulated=True,build=2995,physicalAcceptance=False,
                unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    mode = sys.argv[1]
    if mode=='check':
        print(json.dumps(run(*sys.argv[2:]),sort_keys=True))
    elif mode in map(str,watch.DELAYS):
        with patch.object(watch,'Observed',Visits):
            watch.run(mode,*(Path(n).resolve(strict=True) for n in sys.argv[2:]))
    else:
        raise SystemExit('Expected check or a pause in ms and paths from wait_observe.py')
