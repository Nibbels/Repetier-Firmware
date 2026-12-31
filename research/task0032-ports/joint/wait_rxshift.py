"""X44 #2995. Fork only the interpreter. Vary the second block by one byte time."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from multiprocessing import get_context
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as observed, wait_rxwindow as win

MARK = 114628895
LINE = b'M104 S210\nM105\nG1 Z0.2 F300\nG1 X9.4 F5880\nM400\nM114\nN14 M110*22\n'
START = MARK+10000
SHIFTS = range(-320,320)
SEED = None


class Finished(Exception):
    pass


class Cut(win.Decisions):
    delta = None

    def send(self):
        super().send()
        if self.delta is not None:
            assert self.idx==2 and self.host==schedule(0)
            self.host = schedule(self.delta)

    def boundary(self,pc):
        if self.delta is None:
            if self.cy==MARK:
                assert pc==self.pc==self.at_loop==0x36304 and self.idx==1
                assert not self.skip and self.moment and self.cy-self.moment>240000
                assert not self.irq and len(self.commands)==1 and len(self.reads)==4
                sweep(self,self.folder,self.jobs)
                raise Finished
            return win.watch.Pause.boundary(self,pc)
        act = super().boundary(pc)
        if len(self.reads)==68 and len(self.rows[25][-1])==3:
            raise Finished
        return act


def schedule(delta):
    return [(START+640*i+delta,v) for i,v in enumerate(LINE)]


def branch(delta):
    u = win.snapshot(SEED)
    assert u.cy==MARK and u.pc==0x36304 and u.mem[0x626]==u.mem[0x627]==4
    u.delta = delta
    u.start_decisions()
    with redirect_stdout(StringIO()):
        try:
            u.run(u.pc,100000)
        except Finished:
            pass
        else:
            raise AssertionError('unfinished ASCII block')
    assert not u.host and not u.fifo and not u.sent and not u.rows[21]
    assert len(u.reads)==68 and len(u.rx_windows)==u.rx_status_count==64
    assert u.received[4:]==schedule(delta)==[(t,v) for t,_,v in u.reads[4:]]
    assert u.mem[0x626]==68 and not u.mem[0x629] and not u.mem[0xaa2]
    assert bytes(u.mem[0x526:0x526+68])==b'G28\n'+LINE
    assert u.states[2]['at']==MARK and list(u.states[2]['z'])==[2,0,0,13,2]
    assert not u.states[2]['lines'] and len(u.published)==796 and u.published[-1][0]==25472
    assert 1<=len(u.commands)<=7
    tail = {n:[tuple(r) for r in rows if r[1]>=MARK] for n,rows in u.rows.items()}
    return delta,u.reads,u.rx_windows,tail,u.published[-1],u.commands


def reference(folder):
    expected = None
    for ms in win.watch.DELAYS:
        raw = (folder/f'pause-{ms}.json').read_bytes()
        assert sha256(raw).hexdigest()==observed.PINS[ms][0]
        d = json.loads(raw)
        stop = d['rows']['25'][67][-1]
        rows = {int(n):[tuple(r) for r in group if MARK<=r[1]<stop]
                for n,group in d['rows'].items()}
        ref = ([tuple(r) for r in d['reads'][:68]],rows,tuple(d['published'][795]),d['commands'][:2])
        assert expected is None or expected==ref
        expected = ref
    return expected


def count(deltas):
    """Count all nondecreasing integer offsets with these inclusive bounds."""
    ways = None
    for lo,hi in deltas:
        if type(lo) is not int or type(hi) is not int or lo>hi:
            raise ValueError('bad interval')
        if ways is None:
            ways = dict.fromkeys(range(lo,hi+1),1)
            continue
        acc = 0
        new = {}
        for x in range(min(min(ways),lo),hi+1):
            acc += ways.get(x,0)
            if x>=lo:
                new[x] = acc
        ways = new
    return sum(ways.values()) if ways else 0


def partition(rows,phases):
    """One deterministic trajectory per distinct sequence of RX selections."""
    groups = {}
    assert [r[0] for r in rows]==list(phases)
    for delta,windows in rows:
        key = tuple(hi for lo,hi in windows)
        if key not in groups:
            groups[key] = ([],windows)
        shifts,prior = groups[key]
        assert windows==prior
        shifts.append(delta)
    # A constant offset in the intersection of all byte windows must
    # reproduce this very path, including every selection time.
    for shifts,windows in groups.values():
        lo = max(a for a,b in windows)
        hi = min(b for a,b in windows)
        assert phases.start<=lo<=hi<phases.stop and list(range(lo,hi+1))==shifts
    return [v[1] for v in groups.values()]


def summarize(results):
    baseline = [a for a,_ in schedule(0)]
    limits = [(a+SHIFTS.start,a+SHIFTS.stop-1) for a in baseline]
    steps = [0]+[640]*63
    classes,peaks,envelopes,ages = [],[],[],[]
    for delta,reads,windows,rows,pub,commands in results:
        block = reads[4:]
        assert [(a,v) for a,t,v in block]==schedule(delta)
        assert len(rows[25])==64 and len(block)==64 and not rows[21]
        assert all((a,s)==(e,t-33) and s<t<r for (a,s,r),(e,t,_) in zip(rows[25],block))
        assert pub[0]==25472 and 1<=len(commands)<=7
        spans = win.bounds(block,windows,limits,steps)
        classes.append((delta,tuple((lo-a,hi-a) for a,(lo,hi) in zip(baseline,spans))))
        ages.append([t-a for a,t,_ in block])
        peaks.append(max((lag,delta,i+1) for i,lag in enumerate(ages[-1])))
        envelopes.append(max((t-lo,delta,i+1)
                             for i,((_,t,_),(lo,_)) in enumerate(zip(block,spans))))
    unique = partition(classes,SHIFTS)
    fixed = max(peaks)
    first = next(p for p in peaks if p[0]==fixed[0])
    actual = [age for line in ages for age in line]
    assert len(ages)==640 and peaks[320]==(948,0,44)
    assert first==(961,148,25) and max(envelopes)[0]==961
    called = sum(len(row[-1])==2 for row in results)
    assert called==507 and sum(len(row[-1])==1 for row in results)==133
    witness = results[148-SHIFTS.start]
    at = witness[1][28][0]
    assert (at,at+961,ord('3'))==tuple(witness[1][28])
    for n,row in ((17,(-515,-515,586)),(26,(-79,-79,-5)),
                  (22,(253,588,671,927)),(25,(0,928,1010)),(25,(640,1011,1093))):
        assert tuple(at+k for k in row) in map(tuple,witness[3][n])
    return dict(dispatchedM104=called,shifts=len(ages),bytes=len(actual),firstPeak=first,
                atZero=peaks[-SHIFTS.start],maxAge=fixed[0],margin=1280-fixed[0],
                peakPhases=sum(p[0]==fixed[0] for p in peaks),
                twoPending=sum(age>=640 for age in actual),paths=len(unique),
                envelopeMax=max(envelopes)[0],schedules=sum(map(count,unique)),
                agesSha256=sha256(json.dumps(ages,separators=(',',':')).encode()).hexdigest(),
                releaseProof=False,serverProof=False)


def report(results):
    print('WAIT_RXSHIFT',json.dumps(summarize(results),sort_keys=True),flush=True)


def sweep(seed,folder,jobs):
    global SEED
    SEED = seed
    ref = reference(folder)
    zero = branch(0)
    assert (zero[1],*zero[3:])==ref
    with get_context('fork').Pool(jobs) as pool:
        results = pool.map(branch,SHIFTS,chunksize=4)
    assert zero==results[-SHIFTS.start]==branch(0)
    report(results)


def run(source,previous,loader,objdump,root,archive,out,jobs):
    if jobs<=0:
        raise ValueError('Positive number of processes required')
    class Sweep(Cut):
        folder = out
    Sweep.jobs = jobs
    try:
        win.simulate(source,previous,loader,objdump,root,archive,None,Sweep)
    except Finished:
        return
    raise AssertionError('missing cut')


if __name__=='__main__':
    parser = win.arguments()
    parser.add_argument('--jobs',type=int,default=4)
    run(**vars(parser.parse_args()))
