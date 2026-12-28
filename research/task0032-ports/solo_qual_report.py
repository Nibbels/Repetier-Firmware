"""X44 #2997 and #1433, Y-relative accesses in reporting helpers."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_offset import frame, irq, word, reach, straight

REPORT = {0x6828,0x6e7a,0x6e8e,0x6e98,0x6e9e,0x33958}
PANEL = {0x280c2,0x280c4,0x280da,0x280dc,0x280e4}
DECI = {0x34d0e,0x34d10,0x34d78,0x34d7a}


def pair(x,r):
    """Can an ordinary non-call change the tracked AVR register pair?"""
    if r==28:
        return bool(frame.written(x)&6)
    assert r in (14,16,20,24)
    d,g = (x>>4)&31,x&0xfc00
    if x>>8==1:
        return 2*(d&15)==r
    if x>>12 in (4,5,6,7,14):
        return 16+(d&14)==r
    if x&0xfe00==0x9600:
        return 24+((x>>3)&6)==r
    if g in (0x0800,0x0c00,0x1800,0x1c00,0x2000,0x2400,0x2800,0x2c00):
        return d&30==r
    if x&0xd000==0x8000 or g==0x9000:
        return not x&0x200 and d&30==r
    if (x&0xfe0f in (0x9400,0x9401,0x9402,0x9403,0x9405,0x9406,0x9407,0x940a)
            or x&0xfe08==0xf800 or x&0xf800==0xb000):
        return d&30==r
    # Other instructions in frame.written's closed vocabulary have no
    # destination here. Multiplication only changes r0:r1.
    frame.written(x)
    return False


def amount(x):
    return (x & 15) | ((x >> 2) & 48)


def budget(code,rev,p):
    # The low SP write ends the compiler's atomic allocation.
    assert code[p-8:p+2]==bytes.fromhex('0fb6f894debf0fbecdbf')
    sub=word(code,p-10)
    if sub&0xff30==0x9720:
        k,n=p-14,amount(sub)
    else:
        assert sub==0x09d1 and word(code,p-12)&0xf0f0==0x50c0
        k,n=p-16,frame.immediate(word(code,p-12))
    assert code[k:k+4]==bytes.fromhex('cdb7deb7')
    assert all(rev[q]=={q-2} for q in range(k+2,p+2,2))
    return n


def trace(code,graph,sites):
    _,edges,rev,calls=graph
    work,seen,found=[],set(),set()
    for p in sites:
        x=word(code,p)
        assert x&0xd008==0x8008
        work.append((p,28,(x&7)|((x>>7)&24)|((x>>8)&32)))
    while work:
        state=work.pop()
        if state in seen:
            continue
        seen.add(state)
        pc,r,q=state
        assert rev[pc] and abs(q)<512
        for p in rev[pc]:
            x=word(code,p)
            # All POPs crossed here belong to tail transfers after the
            # address is in r24:r25. No caller local is popped from Y.
            if x&0xfe0f==0x900f:
                assert r==24 and any(a<=p<b for a,b in (
                    (0x2a34e,0x2a35a),(0x2aa8a,0x2aa8e),(0x2acdc,0x2ace2),(0x357a6,0x357ba)))
            if p in calls:
                if calls[p]==pc:
                    assert r in (20,24)
                elif r==28:
                    assert calls[p] not in frame.LOOSE_Y
                else:
                    assert (r,calls[p]) in ((14,0x69bc),(16,0x67f2)), ('call',hex(p),r)
                    body=reach(calls[p],edges)
                    assert not body.intersection(calls) and not any(pair(word(code,k),r) for k in body)
            elif x==0xb7de and r==28:
                assert p==0x2e350 and 1<=q<=3
                straight(code,rev,p-4,"00d0cdb7deb7")
                found.add((p,3,q))
                continue
            elif x==0xbfcd:
                n=budget(code,rev,p)
                assert r==28 and 1<=q<=n,('bound',hex(p),q,n)
                found.add((p,n,q))
                continue
            elif pair(x,r):
                if x>>8==1:
                    work.append((p,2*(x&15),q))
                elif x&0xfe00==0x9600:
                    work.append((p,r,q+(-1 if x&256 else 1)*amount(x)))
                elif x&0xf000==0x4000:
                    lo=word(code,p-2)
                    assert rev[p]=={p-2} and lo&0xf0f0==0x5000+16*(r-16)
                    assert x&0xf0f0==0x4000+16*(r-15)
                    off=frame.signed(frame.immediate(lo)+256*frame.immediate(x),16)
                    work.append((p-2,r,q-off))
                else:
                    raise AssertionError(('lost',hex(p),r,q,hex(x)))
                continue
            work.append((p,r,q))
    assert found
    return found


def preserve(code,graph):
    # Prove preservation of r16:r17 over each finite returning call tree.
    _,edges,rev,calls=graph
    roots={0xaba8,0x3b9ba}
    work=[(r,(),3) for r in roots]
    seen=set()
    while work:
        state=work.pop()
        if state in seen:
            continue
        seen.add(state)
        p,stack,live=state
        assert len(stack)<128
        x=word(code,p)
        if p in calls:
            work.append((calls[p],(),3))
        elif x==0x9508:
            assert not stack and live==3, ('restore',hex(p),live)
        elif x==0xd000:
            stack+=3*(0,)
        elif x==0xbfcd:
            assert p==0x6edc and stack==13*(0,)
            straight(code,rev,0x6ed2,'2b960fb6f894debf0fbecdbf')
            stack=stack[:-11]
        elif x&0xfe0f==0x920f:
            stack+=(live&{0x930f:1,0x931f:2}.get(x,0),)
        elif x&0xfe0f==0x900f:
            bit={0x910f:1,0x911f:2}.get(x,0)
            live=(live&~bit)|(stack[-1]&bit)
            stack=stack[:-1]
        elif pair(x,16):
            if x>>8==1:
                live=0
            else:
                live&=~(1<<((x>>4)&1))
        work.extend((k,stack,live) for k in edges[p])
    assert len({k for k,s,m in seen})==1946


def heater(code,graph):
    _,edges,rev,calls=graph
    assert rev[0xed30]=={0xb11a,0xc028,0xbe0a,0xbefe}
    for pc in rev[0xed30]:
        assert calls[pc]==0xed30 and rev[pc]=={pc-2}
    for pc in (0xb11a,0xc028):
        straight(code,rev,pc-4,'82e693e0')
    # Both dynamic paths require current to have been initialized.
    seen,work=set(),[frame.fg.MAIN]
    while work:
        p=work.pop()
        if p not in seen and p!=0x35e8a:
            seen.add(p)
            work.extend(edges[p])
            if p in calls:
                work.append(calls[p])
    assert not {0xbde0,0xbed0}.intersection(seen)
    straight(code,rev,0x35e82,'81ea92e090939b0880939a08')
    straight(code,rev,0xbdda,'10e0ab2829f4e0919a08f0919b081081')
    assert rev[0xbdea]=={0xbde8,0xbdde}
    straight(code,rev,0xbdea,'c301b2010f94dddc20e0412f0e94d4552ee5129fc0011124b301a20188539d4f')
    straight(code,rev,0xbed0,'00919a0810919b08ef2811f001ea12e0')
    assert rev[0xbee0]=={0xbeda,0xbede}
    straight(code,rev,0xbee0,'cd2821f1c501b4010f94dddc20e0d8014c910e94d455b501a401c8018796')
    preserve(code,graph)
    # Bed controller + 10, or extruder + 39 = controller + 10.
    assert 0x362==0x358+10 and 0x2c8==0x2a1+39==0x2be+10
    straight(code,rev,0xed30,'cf93df93ec01')
    body=prior.region(graph,0xed34,0xed5c)
    assert all(not frame.written(word(code,p))&6 and calls.get(p) not in frame.LOOSE_Y for p in body)
    straight(code,rev,0xed56,'688179818a819b81')
    return set(range(0xed56,0xed5e,2))


def verify(code,graph):
    assert trace(code,graph,PANEL)=={(0x2e350,3,q) for q in (1,2,3)}
    assert trace(code,graph,DECI)=={(0x17ab0,78,q) for q in (1,2)}
    expected={(p,n,q) for p,n in ((0x6884,65),(0xf298,65),(0xf4dc,71),(0x17ab0,78),
                                   (0x27458,65),(0x2b774,139),(0x3b5c2,65))
              for q in (64,65) if q==65 or p not in (0x6884,0x27458)}
    assert trace(code,graph,REPORT)==expected
    result=REPORT|DECI|PANEL|heater(code,graph)
    assert sum(bool(word(code,p)&512) for p in result)==8
    return result


def static(path,code,graph,interrupts):
    prior.objects(path)
    # image() binds these initialized SRAM bytes to the application HEX.
    with prior.ZipFile(path) as z:
        elf=z.read(irq.BOARD+'/build/Repetier.ino.elf')
    # CRT copies the initialized segment from 0x3c614 to [0x200,0x4a8).
    assert code[0x50ce:0x50e8]==bytes.fromhex('14e0a0e0b2e0e4e1f6ec03e00bbf02c007900d92a83ab107d9f7')
    assert 0x3c614==247316 and elf[247464+0x2a1-0x200]==0
    stores={p for p in set(graph[1])|interrupts if word(code,p)&0xfe0f==0x9200 and
            word(code,p+2) in (0x2a1,0x89a,0x89b)}
    assert stores=={0x35e86,0x35e8a} and not stores&interrupts


def controls(code,graph):
    # Same instruction width and edges. Keep the graph fixed.
    cases=((0x2e34c,0x921f),   # reserve just one byte
           (0x280e4,0x838b),   # panel + 3
           (0x34d78,0x837a),   # deciC + 2
           (0x6e9a,0x5bcf),    # address beyond the report
           (0x6e6e,0x01eb),    # wrong input pair
           (0x2acca,0x018b),   # wrong channel argument
           (0xb11a-4,0xe683),  # bed address
           (0xbdda,0xe011),    # select extruder 1
           (0x66d0,0x910f))    # do not restore r17
    for p,x in cases:
        assert word(code,p)!=x
        mutated=bytearray(code)
        mutated[p:p+2]=x.to_bytes(2,'little')
        try:
            verify(mutated,graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation',hex(p)))
    return len(cases)


def run(arduino,native):
    results=[]
    for path,pins in zip((arduino,native),irq.PINS,strict=True):
        code=irq.image(path,pins)
        graph,interrupts=prior.prior.check(code)
        static(path,code,graph,interrupts)
        previous=prior.prior.targets(code,graph,prior.prior.objects(path))
        known=prior.offsets(code,graph,previous)
        result=verify(code,graph)
        assert not result.intersection(previous.keys()|known.keys())
        assert len(result)==19
        results.append({p:word(code,p) for p in result})
        print('REPORT',path.name,'write',8,'read',11,'controls',controls(code,graph),flush=True)
    assert results[0]==results[1]
    print('REPORT_BOTH','runningRemaining',44,68,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
