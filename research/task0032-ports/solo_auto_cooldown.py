"""X44 physical E compare. Reachable wait words at fixed interval 36.

Run from solo_auto_inventory on each image. The induction begins at a
completed resetClock with I=36 or a known settled state. No foreign writes,
torn transactions, E rearm during the RX proof, or interval changes.
"""
from collections import defaultdict
from hashlib import sha256
import heapq
from itertools import product

import solo_irq_preserve as irq

# Ranges reviewed below. Incoming edges must enter a head, the common
# OCR commit, or the bare return of startTimer. The checks include branches.
BLOCKS = (
    (0xa95a,0xa99e,'af5143d69adee8e25132572906ec05cc00936a81783d55ef0467e8b4cf68cacd'),
    (0x1ec1e,0x1ec84,'768f3ffd1afaa3c9cd615d2bff86d7f4558180651d1a67fb98336abd5b69e2c2'),
    (0x2ee16,0x2ee78,'3131ddbc76d4f0c0a4d106324469279e3e8536fcbf21cd2aa541231d7b82f625'),
    (0xd918,0xd9f2,'94253c1a7c10d43689d8e066e65d92f133f4092e72aae5860d06073556d3b3df'),
    (0xda54,0xdab8,'b1f25754c6a02249d9357ee0cca484f47450277585a5499b8bf352d51a13d908'),
    (0xdad4,0xdaee,'0d02df6e983c5ee89f17dcd5e654b8ac5341ab8eb060c1e1040321c517b8b101'),
)
WRITES = {0xa976:12,0x1ec72:24,0x2ee56:20,0xd980:24,
          0xd9e2:24,0xda6e:1,0xdaa4:20,0xdad8:1}


def incoming(code,graph,interrupts):
    rev = defaultdict(set)
    for dest,origins in graph[2].items():
        rev[dest].update(origins)
    found = set()
    for v in irq.VECTORS:
        edges = {}
        found.update(irq.audit(code,v,edges=edges)[1])
        for (src,_),dests in edges.items():
            for dest,_ in dests:
                rev[dest].add(src)
    assert found==interrupts
    return rev


def stores(code,pcs):
    result = {}
    for p in pcs:
        w = irq.word(code,p)
        if w & 0xfe0f==0x9200 and 0xa3a<=irq.word(code,p+2)<=0xa41:
            result[p] = (irq.word(code,p+2),w>>4 & 31)
    expected = {}
    for base,r in WRITES.items():
        for i in range(4):
            expected[base+4*i] = ((0xa3a if base==0xa976 else 0xa3e)+i,1 if r==1 else r+i)
    assert result==expected


def blocks(code,rev):
    for start,end,expected in BLOCKS:
        assert sha256(code[start:end]).hexdigest()==expected
        pc = start
        while pc<end:
            if pc!=start:
                outside = {p for p in rev[pc] if not start<=p<end}
                if pc==0xd996:
                    assert outside=={0xda84,0xdaec}
                elif pc==0x2ee76:
                    assert irq.word(code,pc)==0x9508
                else:
                    assert not outside
            pc += irq.width(irq.word(code,pc))
        assert pc==end
    # Foreground reset and COMPA fault share the CPI-through-STS body.
    assert code[0x1ec2e:0x1ec82]==code[0xd99e:0xd9f2]
    assert code[0x1ec1e:0x1ec2e]==code[0xd91c:0xd92c]
    # The pulse and rearm sites both subtract min(wait,254).
    assert code[0xda86:0xdab6]==code[0x2ee38:0x2ee68]
    assert irq.direct(code,0xa986)==0x1ec1e and irq.direct(code,0xa998)==0x2edac
    assert code[0xa95a:0xa95c]==b'\xf8\x94' and code[0xa99c:0xa99e]==b'\xcf\xbf'


def immediate(code,pc,group):
    w = irq.word(code,pc)
    assert w>>12==group
    return ((w>>4)&240) | (w&15)


def sample(code):
    edges = {}
    sites = irq.audit(code,21,edges=edges)[1]
    read = {p for p in sites if irq.word(code,p)&0xf80f==0xb006 and irq.word(code,p)&0x600==0x400}
    assert read=={0xd990,0xda80,0xdae8}

    def clocks(p,q):
        # Lower bounds only. Charge other instructions at least one.
        # The pulse delay loop can exit immediately in this relaxation.
        w = irq.word(code,p)
        if w & 0xfe0f in (0x920f,0x900f,0x9000,0x9200) or w>>12==12:
            return 2
        if w & 0xff00 in (0x9600,0x9700,0x9800,0x9a00):
            return 2
        if w&0xf800==0xf000 or w&0xfc00==0x1000 or w&0xfc08==0xfc00:
            return 1+(q!=p+2)
        return 1
    todo = [(0,irq.VECTORS[21])]
    dist = {}
    while todo:
        t,p=heapq.heappop(todo)
        if p in dist: continue
        dist[p]=t
        for q,stack in edges[p,()]:
            assert not stack
            heapq.heappush(todo,(t+clocks(p,q),q))
    assert {p:dist[p] for p in read}=={0xd990:101,0xda80:137,0xdae8:119}
    # Deliberately omit the vector and entry costs.
    return min(dist[p] for p in read)


def closure(code):
    delay = immediate(code,0x1ec60,14)
    assert delay==immediate(code,0x1ec2e,3)==40
    assert (1+immediate(code,0xdaea,5)+delay)%256==0
    assert all(immediate(code,p,3)==255 and immediate(code,q,14)==254
               for p,q in ((0xd966,0xd970),(0xda8a,0xda94),(0x2ee3c,0x2ee46)))
    interval = 36

    # Independent bytewise model of the four SUB/SBC instructions.
    def take(value):
        n = min(value,254)
        carry = out = 0
        for i in range(4):
            t = ((value>>(i*8)) & 255) - (n if i==0 else 0) - carry
            carry = int(t<0)
            out |= (t&255)<<(8*i)
        assert not carry and out==value-n
        return out

    # Direction, old nonzero remainder, and OCIE0A are the only flags
    # governing resetClock. Its output no longer depends on the old size.
    seeds = {delay if d and (old or enabled) else interval
             for d,old,enabled in product(range(2),repeat=3)}
    assert seeds=={36,40}
    states = seeds.copy()
    while True:
        # No write (including a natural old compare on rearm), reset,
        # subtract a chunk, pulse, or set direction and clear all bytes.
        nxt = states | seeds | {take(w) for w in states} | {take(interval),0}
        if nxt==states:
            break
        states = nxt
    assert states=={0,36,40}
    assert all(take(w)==0 for w in states)
    # A positive remaining wait, a pulse and DIR use offsets 37 or 41.
    # An idle/fault exit disables COMPA. The guard during OFF -> ON is
    # deliberately excluded from this inter-service bound.
    offsets = {w+1 for w in states if w} | {interval+1,delay+1}
    lower = sample(code)
    gaps = {u:min(lower+64*u+edge for edge in range(1,65)) for u in offsets}
    assert gaps=={37:2470,41:2726}
    # General intervals and inherited, unreset waits do not have this property.
    assert take(255)==1 and 101+2*64+1==230
    return tuple(sorted(states)),min(gaps.values())


def verify(code,graph,interrupts):
    rev = incoming(code,graph,interrupts)
    pcs = set(graph[1]) | interrupts
    stores(code,pcs)
    blocks(code,rev)
    state = closure(code)
    controls = 0
    def reject(check,*args):
        nonlocal controls
        try:
            check(*args)
        except AssertionError:
            controls += 1
            return
        raise AssertionError('accepted changed cooldown')
    for p in (0xa986,0xd96e,0xda9c,0xdadc,0x2ee1a,0x1ec60):
        altered = bytearray(code)
        altered[p] ^= 1
        reject(blocks,altered,rev)
    for p in (0x1ec60,0xdaea,0x2ee46):
        altered = bytearray(code)
        altered[p] ^= 1
        reject(closure,altered)
    altered = bytearray(code)
    altered[0xdade] ^= 1
    reject(stores,altered,pcs)
    reject(blocks,code,rev|{0xd980:rev[0xd980]|{0xd900}})
    assert controls==11
    return state,controls
