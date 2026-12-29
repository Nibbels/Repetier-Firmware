"""X44. Follow M117 and each nonblocking serial output to a live buffer."""
import solo_auto_rest as rest
from solo_auto_rest import previous, mem, thermal, text, PAYLOAD
from solo_qual_pointer import reach
from solo_qual_xzspill import caller_window, straight, region, word
from solo_auto_writes import suffixes

SPAN = 0x29fd2
DIRECT = {0x68b4:(0x6870,65),0x1868e:(0x17a88,78),0x18cf0:(0x17a88,78)}
MANAGER = {0x2ba64,0x2c3f0,0x2c432,0x2c620}
EMERGENCY = {0xf312:(0xf282,65),0xf6d4:(0xf4ac,71),0xfea2:(0xf4ac,71),0x3b60a:(0x3b5ac,65)}
STOP = {0x276c4:(0x27430,65),0x2770c:(0x27430,65)}
BODIES = (
    (SPAN,0x2a04a,'c3e432443d25c55cbbdc3f686a0cb00c4b4bfc12935e86d0d2da35843fbd21a6'),
    (0x2b066,0x2b0e4,'709f8eb18b68b3b77926958c923618cd7d7118f17361ec3fba323d0d80787c4d'),
    (0x3394a,0x3396a,'855536fce4fd1b065450299cf8b72a806a18a9a1a60abfd6a63018fd1072fd87'),
    (0x1037c,0x106d8,'f5afebc531e6cd3d111043b7f30be05c5b443861c9be6e4695ed0c1c6d32d0f9'),
)


def serial(code,graph,out):
    _,edges,rev,calls=graph
    for body in BODIES:
        text.block(code,graph,*body)
    thermal.incoming(graph,SPAN,{*DIRECT,*MANAGER,0xd430,0x106a8},{0x2b0e0,0x33960})
    thermal.incoming(graph,0x2b066,STOP)
    thermal.incoming(graph,0x3394a,EMERGENCY)
    # No read for zero, null, insufficient ring capacity or n >= 64.
    # CPSE, CPI/BRCC and BRCS dominate the only entrance to LD Z+.
    assert rev[0x29ff6]=={0x29ff4,0x2a008}
    assert edges[0x29fe2]=={0x29fe4,0x2a046}
    assert edges[0x29fd4]=={0x29fd6,0x29fd8}
    assert edges[0x2a008]=={0x29ff6,0x2a00a}
    # Each tail jump restores its own frame but forwards a pointer
    # to the still live caller. At most 63 bytes read from Y+1.
    slots=set()
    for p,(base,depth) in (DIRECT|STOP|EMERGENCY).items():
        straight(code,rev,p-4,'ce010196'+('0f94a59c' if p in EMERGENCY else
                 '0f943358' if p in STOP else '0f94e94f'))
        assert caller_window(code,graph,p,1,63)==(1,depth,63)
        slots.add((-base,1,63))
    assert code[0x2b08c:0x2b090]==bytes.fromhex('c62f7c01')
    region(graph,0x2b08e,0x2b0d2)
    y,_=thermal.frames(code,graph)
    for p in MANAGER:
        straight(code,rev,p-10,'21966fad2197ce0101960f94e94f')
        assert y[p]==0 and thermal.BUDGET[thermal.MANAGE]>=65
    slots.add((-thermal.MANAGE,1,63))

    # Smaller ACK and Resend callers. Count the fixed prefix, 1..10
    # decimal digits and the complete suffix before taking low byte.
    suffixes(code,graph,{})
    straight(code,rev,0xd422,'bc016e5f7f4fce010196681b790b0f94e94f')
    straight(code,rev,0x1064c,'3696ce0101966c018f01081b190b')
    assert code[0x106a4:0x106ac]==bytes.fromhex('602fc6010f94e94f')
    region(graph,0x10652,0x106a8)
    for p,base,prefix,tail in ((0xd430,0xd3c2,3,2),(0x106a8,0x1037c,9,6)):
        count=prefix+10+tail
        assert caller_window(code,graph,p,1,count)==(1,count,count)
        for n in range(1,11):
            assert 0<prefix+n+tail<=count<64
        slots.add((-base,1,count))
    out.rows[0x29ff6]={(root,pos) for root,lo,n in slots for pos in range(lo,lo+n)}
    assert len(out.rows[0x29ff6])==7*63+15+25


def borrow(code,graph):
    """Bind the high flag, pointer, in-frame NUL and borrowedText stores."""
    _,edges,rev,calls=graph
    body,=(row for row in rest.BODIES if row[0]==0xf4ac)
    text.block(code,graph,*body)
    text.receiver(code,graph)
    text.binary(code,graph)
    # ASCII clears Y+1. N/G/M preserve its old high bit in r9.
    # At the shared store the other eight entries only OR lower bits.
    assert {p for p in edges if 0x5110<=p<0x54f4 and word(code,p)&0xfe0f==0x8209}=={
        0x512a,0x5254,0x52a4,0x52d4,0x531a}
    other=(0x5340,0x5356,0x536c,0x5382,0x5398,0x53b6,0x53cc,0x53e2)
    assert rev[0x531a]=={0x5318,*other}
    for p in other:
        assert code[p-6:p-2]==bytes.fromhex('88819981')
        assert word(code,p-2) in (0x6088,0x6180,0x6280,0x6480,0x6091,0x6092,0x6094,0x6098)
    # Only M117 sets bit 15. Skip digits and spaces, save the start,
    # stop on '*' or the original NUL. r14 is one throughout the scan.
    straight(code,rev,0x513e,'ee24e394')
    ps=region(graph,0x5140,0x5310)
    assert not any(text.ui.low_write(word(code,p),14) for p in ps)
    assert text.ui.restore(code,graph,{calls[p] for p in ps&calls.keys()},(14,15))==16
    straight(code,rev,0x52fc,'1ba70aa7')
    straight(code,rev,0x530c,'f8011082e0922807888199819068')
    region(graph,0x52fc,0x5318)
    # Binary success returns through f9c8. fd04/fd42 require bit 15
    # clear. The two failure entries have r11=0. fd18 follows either
    # the early M117 or ordinary text path, both bounded by rest.binary.
    assert rev[0xf9c8]=={0xf966,0xf9c6,0xfa54,0xfd04,0xfd18,0xfd42}
    assert rev[0xfd02]=={0xfb54} and rev[0xfd40]=={0xfc80,0xfca2}
    assert rev[0xfd12]=={0xfd10,0xfd60}
    for pc in (0xfd02,0xfd40):
        assert word(code,pc)==0xff37 and edges[pc]=={pc+2,pc+4}
    straight(code,rev,0xfd06,'93a782a7880d911ddc011c92')
    straight(code,rev,0xfd54,'93a782a7880d911dfc011082d8cf')
    straight(code,rev,0xfd12,'81e08093280757ce')


def queue_states():
    # The slot tagging the borrowed text is a proof variable. Retain
    # a stale lock after a pop or a failed parse until the gate clears it.
    todo=[(0,0,0,False,None)]
    seen=set()
    while todo:
        state=todo.pop()
        if state in seen:
            continue
        seen.add(state)
        read,write,count,locked,slot=state
        assert read in (0,1) and write in (0,1) and 0<=count<=2
        occupied=[(read+i)%2 for i in range(count)]
        assert write==(read+count)%2
        assert slot is None or (locked and slot in occupied)
        if count:
            pending=None if slot==read else slot
            todo.append((1-read,write,count-1,locked,pending))
        if count==2 or (locked and count):
            continue
        assert slot is None and write not in occupied
        for text_flag in (False,True):
            todo.append((read,write,count,text_flag,None))
            todo.append((read,1-write,count+1,text_flag,write if text_flag else None))
    assert len(seen)==14
    assert {(r,n,s) for r,w,n,l,s in seen if s is not None}=={
        (0,1,0),(0,2,1),(1,1,1),(1,2,0)}


def lifetime(code,graph):
    _,edges,rev,calls=graph
    text.queue(code,graph)
    thermal.incoming(graph,0xf4ac,{0x103b6,0x1047c})
    thermal.incoming(graph,0xaf78,{0x34a96})
    assert code[0x3b384:0x3b390]==bytes.fromhex('1092ea161092eb161092ec16')
    # Neither a full queue nor (borrowedText && count) can reach f552
    # to clear the lock. The static append is downstream of this gate.
    assert rev[0xf542]=={0xf4fe} and rev[0xf552]=={0xf548,0xf54e}
    assert edges[0xf4fe]=={0xf500,0xf542} and edges[0xf550]=={0xf500}
    region(graph,0xf552,0xf772)
    publish={0x1009c,0x1029c}
    assert code[0x10084:0x100a0]==bytes.fromhex(
        '2091eb162f5f2093eb16223011f41092eb162091ec162f5f2093ec16')
    assert code[0x10284:0x102a0]==bytes.fromhex(
        '8091eb168f5f8093eb16823011f41092eb168091ec168f5f8093ec16')
    releases={0xf552,0x1021a,0x102ac,0x10340}
    changes=publish|releases|{0xf3c4,0xf772,0x33c1e,0x5110,0x530e,0xfd10,0xfd5e}
    blocked=reach(0xf4ac,edges,0xf552)
    assert not changes & (blocked|text.transitive(graph,blocked))
    assert not (publish|releases|{0xf3c4,0xf772}) & text.transitive(graph,reach(0xf4ac,edges))
    # From successful parse to either publication and on to return.
    # The apparent release at 10340 would require r11==0 at 10348.
    # TST preserves r11. Its only later POP is in the return epilogue.
    assert edges[0xf9da]=={0xf9dc,0xf9de} and rev[0xf9de]=={0xf9da}
    assert edges[0x10348]=={0x10340,0x1034a} and edges[0x1034a]=={0xf91e}
    live=set()
    for site in publish:
        region(graph,0xf784,site)
        before=region(graph,0xf9de,site)
        after=reach(site,edges,0x10348)
        assert {0x10346,0xf91e,0xf540}<=after
        assert changes & (before|after)=={site}
        live.update(before|after)
    assert {p for p in live if text.ui.low_write(word(code,p),11)}=={0x10346,0xf530}
    assert text.ui.restore(code,graph,{calls[p] for p in live&calls.keys()})==90
    # The write head follows the occupied interval modulo two. A
    # borrowed slot can be behind an older command. Popping that older
    # command leaves count positive and thus the lock effective.
    queue_states()
    # The selected command stays live through the M dispatch. Stop
    # just before each nested call and check its prefix separately.
    assert edges[0x364c2]=={0x364c6} and calls[0x364c6]==0xf3c4
    assert rev[0xc858]=={0xb0c8}
    straight(code,rev,0xb0c0,'85e7e816f10411f40c942c64')
    for a,b in ((0x36456,0x364c0),(0x34218,0x34a94),(0xaf78,0xc858)):
        ps=region(graph,a,b)
        assert not changes & (ps|text.transitive(graph,ps))
    interrupts=set().union(*(mem.irq.audit(code,v)[1] for v in mem.irq.VECTORS))
    direct={p for p in set(edges)|interrupts if word(code,p)&0xfe0f==0x9200 and
            (0x728<=word(code,p+2)<=0x788 or 0x1690<=word(code,p+2)<=0x16ec)}
    assert direct==publish|releases|{0x5310,0xfd14,0xf3d6,0xf3e0,0xf3e6,
                                      0x1008a,0x10092,0x1028a,0x10292}
    assert not direct & interrupts


def display(code,graph,commands,out):
    for p,k in ((0xc85a,0),(0xc85c,1),(0xc876,42),(0xc878,43)):
        assert commands[p]=={(0x1690,x+k) for x in (0x1690,0x16bd)}
    assert code[0xc858:0xc892]==bytes.fromhex(
        'd8018d919c91119797fd02c00c94fd578091340a982f907184fd14c09a962d913c91abe3bce0'
        'f90181919f01882329f0943119f09f5f8d93f6cf')
    region(graph,0xc858,0xc880)
    assert graph[2][0xc87e]=={0xc87c,0xc890}
    borrow(code,graph)
    lifetime(code,graph)
    # *txt precedes i<20. Include the possible 21st load and the NUL.
    for start in range(96):
        for end in range(start,96):
            assert start+min(20,end-start)<=end
    out.add(0xc880,PAYLOAD[:1],range(96))


def verify(code,graph,objects,commands,remaining):
    out=previous.Targets(code,objects)
    serial(code,graph,out)
    display(code,graph,commands,out)
    assert out.rows.keys()<=remaining and mem.counts(code,out.rows)==(0,2)
    return out.rows


def controls(code,graph,objects,commands,remaining):
    def reject(c=code,g=graph,rows=commands):
        try:
            verify(c,g,objects,rows,remaining)
        except AssertionError:
            return
        raise AssertionError('changed line buffer accepted')
    mutations=(0x29fe0,0x2a008,0x1064c,0x2b08e,0x3395a,0xd422,0x2c430,0xc888,
               0x52fc,0xfd10,0xfd54,0xf54e,0x1009c,0x1029c,0x10348)
    for p in mutations:
        copy=bytearray(code)
        copy[p]^=1
        reject(c=copy)
    tables,edges,rev,calls=graph
    for p in (SPAN,0x2b066,0x3394a,0xaf78):
        changed=rev.copy()
        changed[p]=rev[p]|{0xd432}
        assert changed[p]!=rev[p]
        reject(g=(tables,edges,changed,calls))
    reject(rows=commands|{0xc876:{(0x1690,0x1690+42)}})
    return len(mutations)+5
