"""X44 #2995. No waitForMotion or standby in the quiet G1-only restart."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxstop as stop, wait_rxfirstrevoke as rev

tick,front,feed=stop.tick,rev.front,rev.feed
fault,d=front.fault,front.d


def job():
    """The first binary M is not part of any N238 burst."""
    assert len(d.job.moves())==257
    stream=d.job.binary
    with patch.object(stream.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        host=stream.Stream(None,None,None)
    d.suffix(host.packets)
    return b''.join(host.packets[:256])


def commands(first,count,data):
    if (type(first) is not int or first!=238 or type(count) is not int or
            not 1<=count<=270-first+1):
        raise ValueError('Expected only the consecutive G1 moves from N238')
    raw=job()
    start=68+22*(first-15)
    stop_at=start+22*count
    if (start!=4974 or len(raw)!=5632 or
            bytes(b for _,b in data['received'][68:stop_at])!=raw[:stop_at-68]):
        raise ValueError('Unexpected packet bytes')
    return stop_at


def routes(ins,irq,g,r,c,code):
    stop.gates(ins,g,r,c,code)
    tick.anchors(ins)
    tick.foreground(code,ins,(None,g,r,c))
    assert tick.pwm(code,ins,irq['cost'])==206
    quiet=feed.routes(ins,g,r,c)
    assert d.ENTRY[400]==0xb346 and front.WAIT==0x9fe0 and d.HEAD==0x36304
    skip=front.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    roots={d.HEAD,*d.ENTRY.values()}
    graph=ins,g,r,c
    wait={0x9f90,front.WAIT,0xb34e}
    normal=front.ack.paths(graph,roots,skip)
    without=front.ack.paths(graph,roots-{d.ENTRY[400]},skip)
    assert wait<=normal and wait.isdisjoint(without)
    # The quiet graph keeps the ordinary G1 publication and planner,
    # and is otherwise agnostic to the current queue size.
    assert {0x22b16,0x1707a,front.WAIT}<=quiet
    assert {0x32bb4,feed.MOTOR,feed.FEATURE,feed.FEED,front.HEAT}.isdisjoint(quiet)
    # TOV3 may still be set at the loop head before N247. No masked
    # foreground caller can carry its synchronization across the clear.
    assert {0xe478,0x1f46a,0xde4e,0xd13e}.isdisjoint(quiet)
    # A post cannot be serviced without clearing the corresponding byte.
    assert r[tick.poll.MANAGE]=={tick.CLEAR+4} and r[0x3338e]=={stop.CLEAR+4}
    return dict(quiet=len(quiet),withM400=len(normal),withoutM400=len(without),
                noWait=sorted(map(hex,wait)),setters=[tick.POST,stop.SET],
                consumers=[tick.CLEAR,stop.CLEAR])


def linked(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr),patch.object(fault,'check_graph',lambda *args:args):
        graph=fault.prepare(archive,root)
        img=fault.builds.inspect(archive)
        return routes(*graph,img.flash[:img.text_size])


def run(root,archive,traces):
    graph=linked(root,archive)
    lengths={}
    for ms,(pin,_) in tick.host.actual.PINS.items():
        data=tick.host.actual.load(traces/f'pause-{ms}.json',pin)
        lengths[ms]=commands(238,{0:1,200:6,275:6,500:7}[ms],data)-4974
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,graph=graph,bytes=lengths,narrow=rev.CURVE,zeroE=feed.CURVE)


if __name__=='__main__':
    print('WAIT_RXFORKFGQUIET',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
