"""X44. Wire completion before the last physical X of a credited V2 move."""
from contextlib import redirect_stdout
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_booking_scope as scope
from joint import wait_forward as end, wait_xdrain as drain

x,job = drain.x,drain.x.job
FRAME,GAP,LAST,SPAN = x.FRAME,1570,47338,22
FIRST,FINAL,STOP = 15,270,273
PACKETS = dict(enumerate(job.binary.packets(),FIRST))
CLOCK = {n:len(data)*FRAME for n,data in PACKETS.items()}
ACK = {n:('ok %d\r\n'%n).encode() for n in PACKETS}


def host(pauses):
    """Run all five credits with prescribed additional release delays."""
    with patch.object(job.binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        h = job.binary.Stream(None,None,None)
    h.idx,h.cy,h.host,h.fifo = 2,0,[],[]
    h.snapshot = lambda:None
    h.send()
    assert [n for n,_,_ in h.sent]==list(range(FIRST,FIRST+5))
    with patch.object(job.binary.Print,'write',lambda *args:None):
        previous = 0
        for n in PACKETS:
            assert h.sent[n-FIRST][0]==n
            wire = max(previous,h.sent[n-FIRST][2])+len(ACK[n])*FRAME+pauses.get(n,0)
            h.output,h.tx_end = ACK[n],wire
            h.write(0xc6,10)
            previous = wire
    assert len(h.sent)==len(h.acked)==259
    before = 10000
    for n,begin,finish in h.sent:
        trigger = 0 if n<20 else h.acked[n-FIRST-5][1]+FRAME
        assert begin==max(before,trigger) and finish-begin==CLOCK[n]
        before = finish
    assert h.host==[(t+i*FRAME,b) for n,t,_ in h.sent for i,b in enumerate(PACKETS[n],1)]
    return dict((n,(t,u)) for n,t,u in h.sent)


def geometry():
    xs = job.moves()
    sizes = {n:abs(b-a) for n,(a,b) in enumerate(zip(xs,xs[1:]),FIRST)}
    assert sizes[15]==1402 and sizes[16]==31 and sizes[17]==30
    assert sum(sizes.values())==9174 and list(sizes.values()).count(30)==133
    assert list(sizes.values()).count(31)==122
    assert set(CLOCK)==set(range(FIRST,STOP+1))
    assert [len(PACKETS[n]) for n in CLOCK]==[22]*256+[10,10,14]
    assert all(int.from_bytes(PACKETS[n][4:6],'little')==n for n in CLOCK)
    assert [len(ACK[n]) for n in ACK]==[7]*85+[8]*174
    return sizes


def remaining(edges,window,standing):
    """Lower time to the last X. Window 0 uses the start of the first SBI."""
    if type(edges) is not int or type(window) is not int or type(standing) is not bool or not (
            2<=edges and 0<=window<edges):
        raise ValueError('Expected an interior X window or the initial cut')
    periods = edges-max(1,window)
    return (periods-1)*GAP+(LAST if standing else GAP)-SPAN*bool(window)


def flow(line,edges,depth,standing,plan=0):
    """End margins for the next five packets. No credit from a future ACK."""
    if not all(type(v) is int for v in (line,edges,depth,plan)) or not (
            FIRST<=line<=FINAL and len(ACK[line])<=depth<=63 and plan>=0):
        raise ValueError('Bad line, TX depth through LF or planner duration')
    # At publication N has already arrived. Either the wire tail dominates
    # or some earlier LF controls the next start. Keep margins, not dates.
    initial = remaining(edges,0,standing)+plan
    budget = initial
    marks,rows = [],[]
    for n in range(line+1,min(line+5,STOP)+1):
        ack = n-5
        if ack>=FIRST:
            behind = sum(len(ACK[k]) for k in range(ack+1,line+1))
            old = max(0,depth-behind)
            # Ignore later publications behind LF. The first ledger can be
            # lost to an occupied UDR. Only a write is needed, not TX off.
            window = drain.windows(old)-1 if old else 0
            marks.append((ack,old,window))
            if window>=edges:
                break
            before = remaining(edges,window,standing) if window else initial
            budget = min(budget,before-3*FRAME)
        budget -= CLOCK[n]
        rows.append((n,budget))
    return dict(initial=initial,credits=marks,packets=rows)


def prefix(row):
    """Stop at a tie, an unfinished credit, or the end of the actual job."""
    return [n for n,t in row['packets'] if t>0]


def follow(row):
    """Beyond the five credits, price only a separately assumed continuous suffix."""
    line,margin = row['packets'][-1]
    if margin<=0:
        raise ValueError('Need a strict completion margin')
    available = margin-1
    while line<STOP and available>=CLOCK[line+1]:
        available -= CLOCK[line+1]
        line += 1
    return dict(complete=line,bytes=0 if line==STOP else available//FRAME,spare=available)


def linked(root,observer,*paths):
    original = x.motion
    gaps = []
    def inspect(g,start,ins,irq):
        with ZipFile(paths[0]) as z:
            p,e,t = scope.edge_floor.check(z,x.BOARD,irq,g,start,ins,triple=True)
            assert (p[0],e[0],t[0])==(383,471,27)
            gaps.append(scope.cadence(z,dict(withE=e[0],afterX=t[0])))
        return original(g,start,ins,irq)
    with patch.object(x,'motion',inspect),redirect_stdout(sys.stderr):
        result = drain.check(root,observer,*paths)
    assert gaps==[GAP] and result['timing']['span']==SPAN
    assert result['proof']['regular']['excluded'] and result['proof']['oneShort']['excluded']
    assert end.end.G==457140 and end.end.ceil(2*end.end.CLOCK,isqrt(end.end.G))==LAST
    return result


def cut(row):
    """The first unproved wire byte, without crossing a new credit."""
    n = prefix(row)[-1]
    margins = dict(row['packets'])
    more = (max(0,margins[n+1]+CLOCK[n+1]-1)//FRAME) if n+1 in margins else 0
    assert n==STOP or more<len(PACKETS[n+1])
    offset = 68+sum(len(PACKETS[i]) for i in range(FIRST,n+1))+more
    return dict(complete=n,extra=more,nextOffset=offset,index=offset%256)


def compare():
    sizes = geometry()
    early,late = host({}),host({18:10**7})
    assert all(early[n]==late[n] for n in range(15,23))
    assert early[23][0]==early[22][1]<late[23][0]
    # Exercise both max arms at all further ACKs, including the final Stop.
    slow = host(dict.fromkeys(PACKETS,100000))
    assert all(slow[n][0]>slow[n-1][1] for n in range(20,274))
    h = sha256()
    weakest,limits = [],{}
    for n,edges in sizes.items():
        count = min(5,STOP-n)
        for standing in (False,True):
            row = flow(n,edges,28,standing)
            h.update(json.dumps([n,edges,row],sort_keys=True).encode()+b'\n')
            need = count if standing else min(3,count)
            assert prefix(row)[:need]==list(range(n+1,n+1+need))
            if standing:
                weakest.append((row['packets'][-1][1],n))
        limit = min(63,edges-2+sum(len(ACK[k]) for k in range(n+count-4,n+1)))
        assert len(prefix(flow(n,edges,limit,True)))==count
        if limit<63:
            assert len(prefix(flow(n,edges,limit+1,True)))<count
        limits[n] = limit
    assert min(weakest)==(18978,19)
    assert limits[15]==63 and all(limits[n]==sizes[n]-2 for n in range(16,269))
    assert (limits[269],limits[270])==(36,45)
    examples = {}
    for key,standing,plan,depth in (('moving',False,0,18),('planner',False,17378,18),
                                    ('standing',True,0,28),('tooMany',True,0,29)):
        row = flow(17,sizes[17],depth,standing,plan)
        examples[key] = dict(**row,cut=cut(row))
    assert [r['cut']['nextOffset'] for r in examples.values()]==[205,232,244,222]
    assert [r['cut']['complete'] for r in examples.values()]==[20,21,22,21]
    assert prefix(flow(17,30,23,False,17378))[-1]==21
    assert prefix(flow(17,30,24,False,17378))[-1]==20
    onward = follow(examples['standing'])
    assert onward==dict(complete=23,bytes=10,spare=6817)
    return dict(lines=len(sizes),perLineHash=h.hexdigest(),worstStanding=min(weakest),
                depthLimits=[limits[n] for n in (15,16,17,269,270)],examples=examples,
                continuousOnly=onward,firstNewCredit=23,firstNewDependency=18)


def check(root,observer,*paths):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Need assertions and four images')
    root,observer,*paths = (Path(p).resolve() for p in (root,observer,*paths))
    files = job.sense.sources(root)
    end.anchors(files)
    job.mesh.ordered(files,'GCodeInput.cpp','struct PendingAck', "reply[0]='o'; reply[1]='k'; reply[2]=' ';",
                     'DecimalDigits::append(reply+3,reply+sizeof(reply)-2,line);',
                     r"*end++='\r'; *end++='\n';",'UsbSerial::tryWriteSpan(reply,uint8_t(end-reply))')
    rows = compare()
    result = linked(root,observer,*paths)
    digest = sha256((json.dumps(result,sort_keys=True)+'\n').encode()).hexdigest()
    assert digest=='7a701aef6fbbddb672fbe925e01fe30a72fa49e313a580aa62d9fd4645902406'
    return dict(builds=list(x.pair.ORDER),source=job.sense.DIGEST,xdrain=digest,
                gap=GAP,last=LAST,profile=rows,conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
