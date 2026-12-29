"""X44: all ordinary ACK positions at the N21 packet boundary, including the preceding PWM slot."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
import runpy
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_credit as credit, pwmprice

pair,ack = credit.pair,credit.ack
A = (185+1-213)*64
B,S = credit.B,credit.START
RX,TX,STORE = 82,74,42
FRAME = 640


def envelope(x,*,gap=5,pwm=651,start=S):
    """Overapproximate the adjacent-packet case. All times are relative to heater entry."""
    if type(x) is not int or not 1<=x<=74 or not 1<=gap<=20 or pwm<=0:
        raise ValueError('Offset, gap or PWM duration')
    third_last = start+x-2*FRAME
    # Without the blocking TX, the RX would win before the compare and
    # the previous E pulse could no longer read TCNT0==188 at +184.
    last_a = (188+1-213)*64-184
    blocked = third_last+gap<A and third_last+RX>last_a
    # One resumed instruction after the TX. A wins as soon as it is due.
    lo,hi = A-TX-gap,last_a-TX-1
    # The outgoing byte can wait behind a character already shifting at
    # TX selection, not behind one starting later (UDR is free then).
    first = lo+STORE,hi+FRAME
    # By B the previous A and N20[-3] are done. If there was no TX yet,
    # only B and N20[-2] can still delay it while UDR becomes ready.
    after_rx = last_a+231+gap+RX
    second_tx = max(B+gap+pwm,first[1])+gap+RX+gap
    prerequisites = (hi<third_last and after_rx+gap<B and B+gap<start+x-FRAME
                     and second_tx<start+x and first[1]<start)
    second = first[0]+FRAME,max(first[1]+FRAME,second_tx+STORE)
    excluded = blocked and prerequisites and second[1]<start<second[0]+FRAME
    return dict(blocked=blocked,prerequisites=prerequisites,tx=[lo,hi],first=list(first),
                latestA=last_a,latestRx=after_rx,latestTx=second_tx,second=list(second),
                excluded=excluded)


def verify(pwm):
    assert (A,B,S)==(-1728,-1280,-486)
    assert pwm==651
    # N20[-3] started before the prefix. At most two older bytes remain
    # on loss-free entry, both can be read before any blocking TX below.
    assert S+32-2*FRAME-608==-2342
    assert -2000+2*(5+RX)==-1826<A-TX-5
    release = credit.exhaustive()
    # With LF16 controlling the release, no later character than 'o'
    # could be shifting at S. The second could begin at S+x at earliest.
    for x in range(1,75):
        lf = S+x-FRAME
        assert lf<S<lf+FRAME
    rows = [envelope(x,pwm=pwm) for x in range(1,75)]
    assert [i+1 for i,r in enumerate(rows) if r['excluded']]==list(range(1,33))
    assert all(r==rows[0] for r in rows[:32])
    row = rows[0]
    assert row['first']==[-1765,-1155] and row['second']==[-1125,-490]
    assert row['latestTx']==-532 and row['latestRx']==-1402
    assert max(credit.packet.timing(*key)[1] for key in ((0,1),(0,3),(1,3)))==31
    assert not envelope(1,gap=6)['excluded']
    assert envelope(1,pwm=654)['excluded'] and not envelope(1,pwm=655)['excluded']
    # The preceding NOP is also a possible return site. Include two
    # more preceding shifts, but infer no post-TX behavior from them.
    for start in range(-489,-485):
        for x in range(1,33):
            assert start+x-FRAME<start<start+x
            assert envelope(x,pwm=pwm,start=start)['excluded']
            for r in credit.RETURNS:
                assert credit.bounds(x,r,start=start)['credit']
    return dict(release=release,adjacent=row,through=32,lastTie=31,starts=[-489,-486])


def service(root,observer,archive):
    """Collect all PCs from the existing COMPB graph while repeating its check."""
    original = pwmprice.linked
    sites = set()
    def capture(graph,*args):
        assert len(graph)==17013 and not sites
        sites.update(u[0] for u in graph)
        return original(graph,*args)
    with patch.object(pwmprice,'linked',capture):
        tables = pwmprice.check(root,observer,archive)
    assert tables==pwmprice.B and {0xdeec,0xdf88,0xe146}<=sites
    assert pwmprice.timer.RESERVE==2 and tables[1][192//64]==653
    return tables[1][192//64]-pwmprice.timer.RESERVE,sorted(sites)


def evaluate(root,inputs,*,sites):
    _,img,ins,irq,edge = inputs
    # The one-channel and two-channel examples must both stay open for
    # the longer prefix. Verify all instructions and interrupt admission.
    assert not img.code.used
    result = credit.evaluate(root,inputs)
    credit_sites = len(img.code.used)
    for pc in sites:
        assert img.code[pc]
    # Anchor the possible second selections to the executed normal
    # negative-Z prefix. Each last NOP lasts one cycle and is open.
    device = runpy.run_path(str(root/'tools/task0032/avr_peripherals.py'))['NormalTimer']
    cpu = credit.packet.Queue(img)
    paths,_ = cpu.sequence(device,pair.g.receiver(root),74,1,False)
    credit.pkt.check_cost(cpu,paths,lambda p,q:edge(ins,irq['cost'],irq['target'],(p,),(q,)))
    assert cpu.start_tx==754 and cpu.origin==794
    assert (0xec26,754+74) in cpu.trace
    for i in range(1,5):
        pc = 0xec26-2*i
        assert img.code[pc][1]=='nop' and (pc,754-i) in cpu.trace
    assert img.code[0xec26][1]=='cli' and cpu.origin-2*640==S
    counts,extended = [],[]
    for cls in (credit.Hotend,ack.Controller):
        for history in ('first','steady','slope'):
            c = cls(img)
            trace = c.profile(history)
            choices = set(ack.eligible(img,trace))
            for cli in c.starts:
                for prefix,dst in ((2000,counts),(2100,extended)):
                    times = [t for pc,t,on in trace if cli-40-prefix<=t<=cli]
                    assert times[0]<=cli-40-prefix+4 and times[-1]==cli
                    assert all(t in choices for t in times)
                    assert max(u-t for t,u in zip(times,times[1:]))==5
                    dst.append(len(times))
    return dict(controllerCounts=counts,extended=extended,credit=result,creditSites=credit_sites)


def check(root,observer,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Active assertions, four images and one to four workers required')
    root,observer,*paths = (Path(s).resolve() for s in (root,observer,*paths))
    pair.bind(paths)
    with redirect_stdout(sys.stderr):
        price,sites = service(root,observer,paths[0])
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=partial(evaluate,sites=sites))
    return summary(rows,sites,price)


def summary(rows,sites,price):
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    prior = dict(builds=list(pair.ORDER),distinctFetchedAddresses=first['creditSites'],perImage=first['credit'],
                 proof=credit.exhaustive(),conditional=True,prepared=True,runHistory=False,
                 physicalAcceptance=False,releaseProof=False)
    assert sha256((json.dumps(prior,sort_keys=True)+'\n').encode()).hexdigest()==(
        '2b6ea68272356a4d4040a8e03415743ce62ddc088d74b0bb856e51ee3de83969')
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),proof=verify(price),
                pwm=price,pwmSites=len(sites),controllerCounts=first['controllerCounts'],
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,args.observer,*args.images,jobs=args.jobs),sort_keys=True))
