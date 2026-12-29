"""X44 last autonomous COMPA to next selection. SOURCE 2995.zip 1431.zip RX_REPORT.

The RX ages require an unchanged autonomous sequence. A reset, pending
old target on rearm or a change of period invalidates the translation.
Do not infer any actual TX history from an admissible age.
"""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from itertools import product
import json
import sys

import interval
from interval import inventory, native, hand, BOARD, INTERVALS

irq = native.raw
WAIT, STEP, DIR = 0xd990, 0xda80, 0xdae8
RX_MODELS = '2826ee12604529dcd223a130426e8c6aea08ec4937792838af0e93962e27e2f8'


def prefixes(code):
    """Minimum body time before each TCNT0 read. Omit the IRQ entry and JMP."""
    edges = {}
    sites = irq.audit(code,21,edges=edges)[1]
    inst = {p:irq.word(code,p) for p in sites}
    assert {p for p,x in inst.items() if x&0xfe0f==0xb406}=={WAIT,STEP,DIR}
    assert {p for p,x in inst.items() if x&0xfe0f==0xbc07}=={0xd996}
    # LDI r18,8 / DEC r18 / BRNE back, no entry after the LDI.
    assert [inst[p] for p in (0xda4a,0xda4c,0xda4e)]==[0xe028,0x952a,0xf7f1]

    def preds(q):
        return {p for (p,_),out in edges.items() if (q,()) in out}

    assert preds(0xda4c)=={0xda4a,0xda4e} and preds(0xda4e)=={0xda4c}
    assert preds(STEP)=={0xda7e,0xdab6}
    # The independent cooldown and interval checks bind the memory loads,
    # nonzero interval branch, OCR increments and flag clear to both images.
    assert inst[0xda6c]==0xf461 and inst[0xda92]==0xf020
    assert inst[0xd96e]==0xf020
    assert not any(stack for _,stack in edges)

    def cost(p,q):
        # Lower bounds only. Unknown one-cycle operations and skips
        # over a two-word instruction receive no extra credit.
        w = inst[p]
        if w&0xfe0f in (0x920f,0x9000,0x9200) or w>>12==12:
            return 2
        if w&0xd000==0x8000 or w&0xff00 in (0x9600,0x9700,0x9800,0x9a00):
            return 2
        if w&0xf800==0xf000 or w&0xfc00==0x1000 or w&0xfc08==0xfc00:
            return 1+(q!=p+2)
        return 1

    fixed = {0xda6c:0xda86,0xda92:0xda9c,0xd96e:0xd978} # 0<I<255, positive waits below 255

    def walk(p,t,left,seen):
        assert (p,left) not in seen
        if p in (WAIT,STEP,DIR):
            assert p!=STEP or left==0
            yield p,t
            return
        dests = {q for q,_ in edges[p,()]}
        forced = fixed.get(p)
        if p==0xda4e:
            assert left>0
            forced = 0xda4c if left>1 else 0xda50
        if forced is not None:
            assert forced in dests
            dests = (forced,)
        for q in dests:
            yield from walk(q,t+cost(p,q),left-(p==0xda4e),seen|{(p,left)})

    routes = list(walk(irq.VECTORS[21],0,8,set()))
    minima = tuple(min(t for q,t in routes if q==p) for p in (WAIT,STEP,DIR))
    assert len(routes)==34 and minima==(101,175,119)
    # From the *start* of IN to the end of RETI. A relaxed prefix
    # minimum is safe above. For this subtraction use exact opcodes.
    suffix = (0xbd87,0xe082,0xbb85,0xc02a)
    tails = []
    for pc,words in ((WAIT,(0xb586,0x5f8f,0x0f84)),(STEP,(0xb596,0x0f89,0xcf88)),
                     (DIR,(0xb586,0x5d87,0xcf54))):
        assert tuple(inst[p] for p in range(pc,pc+6,2))==words
        assert tuple(inst[p] for p in range(0xd996,0xd99e,2))==suffix
        spent = 0
        while pc!=0xda16:
            w = inst[pc]
            if 0xd9f2<=pc<0xda16:
                assert w&0xfe0f==0x900f or w in (0xbe0b,0xbe0f)
            spent+=2 if w>>12==12 or w&0xfe0f==0x900f else 1
            if pc==0xd99a:
                assert spent<64
            (pc,_), = edges[pc,()]
        assert inst[pc]==0x9518
        tails.append(spent+5)
    assert tails==[47,48,48]
    return minima,tuple(tails)


def codes_for(pair):
    hashes = inventory.DURABLE
    with patch.object(irq,'REV',inventory.BASES[hashes]):
        codes = [irq.image(p,(h,*pins[1:]))
                 for p,h,pins in zip(pair,hashes,irq.PINS,strict=True)]
    native.linked(*codes)
    return codes


def probes(path,minimum,tail):
    img = hand.cold_boot.linked.Image(path,BOARD)
    assert img.find('__vector_21')==0xd8cc
    count = 0
    for i,sign,d in product(INTERVALS,(-1,1),(-1,0,1)):
        for w in interval.wait_words(i):
            c = hand.Cpu(img,q=2*sign,direction=d,armed=True)
            c.put(hand.E+5,i,4)
            c.put(hand.E+9,w,4)
            interval.compare(c,i)
            k = 0 if w else 1 if d==sign else 2
            at = {p:t for p,t,_ in c.trace}
            stamp = at[(WAIT,STEP,DIR)[k]]
            assert stamp-at[0xd8cc]>=minimum[k]
            assert c.cy-stamp==tail[k], (k,c.cy,stamp,tail[k])
            assert c.mem[0x47]==(c.mem[0x46]+(w,i,40)[k]+1)%256
            count+=1
    assert count==84
    return count


def gaps(minimum,tail):
    # From selection, or from RETI. Keep the two origins separate.
    for i in INTERVALS:
        for k,(kind,n) in enumerate((('wait',i),('step',i),('dir',40))):
            after = 64*(n+1)+1
            by_selection,by_return = minimum[k]+after,after-tail[k]
            # Exhaust all counter states and prescaler phases. The first
            # counter change may come one clock after the sample. The flag
            # is set one tick after the equality with the new OCR value.
            flags = set()
            for now in range(256):
                ocr = (now+n+1)%256
                ticks = (ocr-now)%256
                flags.update(edge+64*ticks for edge in range(1,65))
            assert flags==set(range(after,after+64))
            assert by_selection>=2470 and by_return>=2321
            yield i,kind,by_selection,by_return


def coverage(report,rows):
    data = json.loads(report.read_bytes())
    assert data['independentChecks'] is True and data['releaseProof'] is False
    models = data['models']
    assert sha256(json.dumps(models,sort_keys=True,separators=(',',':')).encode()).hexdigest()==RX_MODELS
    # Compare every original pair against the group corners. A longer age
    # gives a weaker guarantee. Empty curves remain separate throughout.
    checks = 0
    for model in models:
        name,tx,first = model['model']
        if first!=1:
            continue
        for variant in ('regular','conditionalZ15'):
            values = model[variant]
            common = values['timingGroups']['common']
            all_rows = values['timerBounds']['byPair']
            curves = [points for _,_,_,points in all_rows if points]
            assert common['unresolved']==[[p,q] for p,q,_,points in all_rows if not points]
            assert len(all_rows)==len(curves)+len(common['unresolved'])==values['open'][0]
            for a,t in common['sufficientExceptUnresolved']:
                # Invert each individual curve at fixed T independently.
                need = [min(x for x,y in points if y<=t) for points in curves]
                assert max(need)==a
                for i,kind,start,end in rows:
                    for delay in (start,end):
                        limit = delay-a
                        assert min(delay-x for x in need)==limit
                        if limit>=0:
                            assert all(delay-limit>=x for x in need)
                            assert any(delay-(limit+1)<x for x in need)
                        else:
                            assert any(delay<x for x in need)
                        checks+=1
                    if tx==84 and variant=='regular' and a==t:
                        assert (len(curves),len(common['unresolved']),a)==(
                            (316,12,1415) if name=='broad' else (259,0,1398))
                        print('RX_AGE',name,i,kind,'T',t,'selection',start-a,'return',end-a)
    assert checks==930
    return checks


def controls(code):
    # Change pulse delay, loop, compare splits, OCR writes and the final RETI.
    edits = (0xda4a,0xda4c,0xda4e,0xda6c,0xda92,0xd96e,0xd994,0xd996,0xdaea,0xda16)
    for p in edits:
        bad = bytearray(code)
        bad[p] ^= 1
        try:
            prefixes(bad)
        except AssertionError:
            continue
        raise AssertionError(('accepted timing mutation',hex(p)))
    return len(edits)


def run(root,arduino,other,report):
    interval.sources(root)
    sys.path[:0] = [str(root/x) for x in ('tools/task0034','tools/task0032',
                                          'research/task0044-lookahead')]
    pair = arduino,other
    results = []
    for path,code in zip(pair,codes_for(pair),strict=True):
        minimum,tail = prefixes(code)
        rows = list(gaps(minimum,tail))
        assert interval.clocks(code)==[s for i,k,s,r in rows if k=='wait']
        print('SPACING_AVR',path.name,minimum,tail,probes(path,minimum,tail),controls(code))
        results.append(rows)
    assert results[0]==results[1]
    checks = coverage(report,results[0])
    interval.sources(root)
    assert tuple(sha256(p.read_bytes()).hexdigest() for p in pair)==inventory.DURABLE
    print('SPACING_DONE',BOARD,checks,'conditional=True','releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
