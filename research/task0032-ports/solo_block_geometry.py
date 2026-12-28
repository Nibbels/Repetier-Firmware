"""Independent geometry and extrusion history for Solo absolute mixed blocks."""
from collections import Counter
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import solo_block_edges as blocks
import solo_block_serial as serial


def f(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]


def bits(x):
    return struct.unpack('<I',struct.pack('<f',x))[0]


def geometry():
    # Work in 1/20 mm units, independently of repeated decimal additions.
    units=200
    prev_x=10.
    prev_e=carry=0.
    x0=last=1524
    net=0
    ties=Counter()
    deviation=0.
    inputs=[]
    profiles=[]
    bases=[]
    for i in range(256):
        if i:
            units+=1 if (i-1)//32%2 else 4
        x,e=f((200+units)/20),f(units/320)
        inputs.append((x,10.,e))
        end=math.floor(f(x*f(152.38))+.5)
        assert end==((200+units)*15238+1000)//2000
        dx=end-last
        wanted=f(f(e-prev_e)*280)
        count=math.floor(wanted+.5)
        carry=f(f(wanted-count)+carry)
        if carry>=.5:
            count+=1
            carry=f(carry-1)
        elif carry<-.5:
            count-=1
            carry=f(carry+1)
        assert 0<=count<dx and -.5<=carry<.5
        net+=count
        # The float32 coordinates lie on a binary lattice. For this route
        # successive E products and the retained fractions sum exactly.
        assert net+carry==e*280
        ties[(7*units)%8==4,net-(7*units+4)//8]+=1
        deviation=max(deviation,abs(e*280-7*units/8))
        raw=f(f(x-prev_x)*f(152.38))
        diff=abs(raw-dx)
        adjust=wanted<=1 and raw>=1 and diff<1 and diff<=f(.125*raw) and diff>f(f(.01)*raw)
        gain=int(f(f(wanted/(raw if adjust else dx))*f(20*f(65.536))))
        profiles.append((end-x0,dx,count,net,bits(carry),gain))
        # E starts at phase zero. Record the X counter before each X rise.
        bases.extend(last-x0+k*dx//count for k in range(count))
        prev_x,prev_e,last=x,e,end
    assert ties=={(False,0):176,(True,0):48,(True,-1):32} and deviation==2.6702880859375e-05
    assert (last-x0,net,carry)==(6392,734,0.1250133514404297)
    assert Counter(p[-1] for p in profiles)=={147:60,150:128,152:68}
    assert [p[:4] for p in profiles[158:161]]==[(4876,31,4,560),(4906,30,4,564),(4937,31,3,567)]
    assert profiles[159][-1]==152 and bases[560:564]==[4876,4883,4891,4898]
    return inputs,profiles,bases


def wire(feed,inputs,packets,intervals):
    assert len(packets)==len(intervals)==259
    for i,((x,y,e),packet) in enumerate(zip(inputs,packets[:256],strict=True)):
        assert len(packet)==22 and y==10
        a,b=packet[-2:]
        body=packet[:-2]
        assert a==sum(body)%255 and b==sum((20-j)*v for j,v in enumerate(body))%255
        assert struct.unpack('<HHHHfff',body)==(0x11cd,0,15+i,1,x,e,feed)
        delay=0 if not i else 4000 if i<=16 else 2500+(150000 if i%64==33 else 0)
        assert intervals[i]==16*delay


def controls(feed,inputs,packets,intervals):
    # One low bit of each field of G1 160 with recomputed check bytes.
    for offset in (0,2,4,6,8,12,16,20,21,None):
        trial,spacing=packets.copy(),intervals.copy()
        if offset is None:
            spacing[161]-=16
        else:
            changed=bytearray(trial[159])
            changed[offset]^=1
            trial[159]=serial.stream.encoded(bytes(changed[:20])) if offset<20 else bytes(changed)
        try:
            wire(feed,inputs,trial,spacing)
        except AssertionError:
            continue
        raise AssertionError(('missed wire change',offset))


def instrument(tmp):
    blocks.instrument(tmp)
    path=tmp/'trace_replay.inc'
    mark='            const auto& tail=ring.slot(last);'
    path.write_text(blocks.replace(path.read_text(),mark,mark+r"""
            std::printf("geometry %d %u %u %u %u %u %u %u\n",
                int(x-x0step),unsigned(tail.delta[X_AXIS]),unsigned(tail.delta[E_AXIS]),
                MotionNumericDomain::bits(Printer::extrusionPlanner.stepRemainder()),
                unsigned(tail.stepProfile.advanceL),MotionNumericDomain::bits(c.X),
                MotionNumericDomain::bits(c.Y),MotionNumericDomain::bits(c.E));"""))


def host(binary,feed,inputs,profiles,bases):
    lines=subprocess.check_output([binary,'trace'],input=blocks.job(feed),text=True,
        env=dict(os.environ,SOLO_DETAIL='1'),timeout=30).splitlines()
    measured=[]
    net=lead=0
    booked=[]
    for line in lines:
        if line.startswith('geometry '):
            x,dx,de,carry,gain,xx,yy,ee=map(int,line.split()[1:])
            assert (xx,yy,ee)==tuple(map(bits,inputs[len(measured)]))
            net+=de
            measured.append((x,dx,de,net,carry,gain))
        elif line.startswith('edge 1 '):
            _,_,x,delta,_,new,*_=map(int,line.split()[1:])
            if new==lead:
                assert delta==1
                booked.append(x)
            lead=new
    assert measured==profiles and booked==bases


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    root,archive=(Path(x).resolve() for x in sys.argv[1:])
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    inputs,profiles,bases=geometry()
    with blocks.space.build(root,archive,None,instrument) as binary:
        for feed in serial.FEEDS:
            packets,intervals=serial.commands(feed)
            wire(feed,inputs,packets,intervals)
            controls(feed,inputs,packets,intervals)
            host(binary,feed,inputs,profiles,bases)
    print(len(serial.FEEDS),'feeds, 256 absolute targets, 734 base requests and ten negative controls each, releaseProof=False')
