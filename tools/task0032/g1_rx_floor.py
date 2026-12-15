"""Offline R2/R4 Timer1 path minima and a separate frozen G1 branch census.
Run from the parent of build-r2 and build-r4 with the R2 credit-96
capture as the single argument. No simulation or build.
These are conditional minima to named instructions, not legal schedule
credits. Omit hardware entry, nesting and stalls. Relax all data branches
while retaining concrete return PCs. No other owner, retry or wrap proof.
"""
import heapq, json, re, sys, zlib
from hashlib import sha256
from pathlib import Path

BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
DIGESTS = {
 'r2': ('53fe56ee0115333eb1c4fc3179315d79d0c6edbf22782a1a21f482b80115e575',
        'd5ebaab358b0e544baebca14c3e3a5ee393314c714f7d37ca687c1ae23875a1a',
        '525709af28e9186da7009e412a7e06415a87009343ceb735cfb293bc0193df7d',
        '29d9da4c38f302d264c833f76fca27da628fee32e43930743b5f67eab2df2fb7'),
 'r4': ('b54c8be0cf71f6da984274e87d4a1473ae2b42c6cb84689ca69212ee4ed34b9c',
        '3e467f37b43bf3a91638bbc7f89f483a99a5bb6e5190a8c2720175d2e2c5ea5f',
        '6774222739987ef56e28e0cc45cca789276b0fd44e03ad7a3aa07c6d6b16fe3f',
        '3bf7feefb775e2117cbbbfbf1b8535734f1a027039d5e2091f4142ef30bdaf50')}
TWO = set('ld ldd lds st std sts sbi cbi adiw sbiw mul muls mulsu'.split())
ONE = set('adc add and andi asr bld bst clc cli clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out ror sbc sbci sec sei sub subi swap tst'.split())
ORDER = ('queue','slot','probe','error','X','Y','E')

def terms(root, code, sites, avr_cost):
    # Costs on ATmega2560. Lower variant charges ordinary data operations
    # only one clock, retaining pushes, pops and control-flow costs.
    found, seen, pending = {}, set(), [(0,root,())]
    while pending and len(found)<len(ORDER):
        d,pc,stack=heapq.heappop(pending)
        if (pc,stack) in seen: continue
        assert d<700 and len(stack)<20,found
        seen.add((pc,stack))
        if pc in sites: found.setdefault(sites[pc],(d,hex(pc)))
        w,op,arg=code[pc]; nxt=pc+w
        def add(at,cost,path=stack):
            heapq.heappush(pending,(d+cost,at,path))
        if op=='reti': continue
        if op=='ret': add(stack[-1],5,stack[:-1])
        elif op in ('sbrc','sbrs','sbic','sbis','cpse'):
            width=code[nxt][0]
            add(nxt,1); add(nxt+width,1+width//2)
        elif op in ('jmp','rjmp','call','rcall') or op.startswith('br') and op!='break':
            dest=int(re.search(r';\s*0x([0-9a-f]+)\s*<',arg)[1],16)
            if op.startswith('br'): add(nxt,1); add(dest,2)
            elif op.endswith('jmp'): add(dest,2 if op=='rjmp' else 3)
            else: add(dest,4 if op=='rcall' else 5,stack if dest==nxt else stack+(nxt,))
        elif op in ('push','pop'): add(nxt,2)
        else:
            assert op in ONE|TWO|{'lpm','elpm'},(hex(pc),op)
            add(nxt,1 if not avr_cost or op in ONE else 2 if op in TWO else 3)
    return tuple(found[k][0] for k in ORDER), tuple(found[k][1] for k in ORDER)

def static(dump):
    syms={m[2]:int(m[1],16) for m in re.finditer(r'^([0-9a-f]+) <(.*)>:$',dump,re.M)}
    code={int(m[1],16):(len(bytes.fromhex(m[2])),m[3],m[4]) for m in re.finditer(
          r'^ *([0-9a-f]+):\t((?:[0-9a-f]{2} )+) *\t([.a-z][a-z0-9.]*)\b(.*)$',dump,re.M)}
    root=syms['__vector_17']; q=syms['StepExecutor::performQueueMove()']
    s=syms['long StepExecutor::performMove<(unsigned char)1>(PrintLine*)']
    end=min(v for v in syms.values() if v>s)
    prefix=0
    pc=root
    while code[pc][1] in ('push','in','eor'):
        prefix+=2 if code[pc][1]=='push' else 1
        pc+=code[pc][0]
    assert prefix==60
    # PF0 and PF6 are physical X and Y. Probe is the first extrusionOutput
    # read (blocked()) in performMove, E is the pendingSteps_ update only.
    sites={q:'queue',s:'slot'}
    for pc,(w,op,arg) in code.items():
        if not s<=pc<end: continue
        operands=arg.split(';')[0].strip()
        if op=='sbi' and operands in ('0x11, 0','0x11, 6'):
            sites[pc]='X' if operands.endswith('0') else 'Y'
        if op=='sts' and 'StepExecutor::stepErrors' in arg: sites[pc]='error'
        if op=='lds' and 'Printer::extrusionOutput' in arg: sites[pc]='probe'
        if op=='sts' and re.search(r'<Printer::extrusionOutput(?:\+0x1)?>',arg): sites[pc]='E'
    a,pcs=terms(root,code,sites,False)
    b,avr_pcs=terms(root,code,sites,True)
    assert a==(157,195,243,270,309,313,325)
    assert b==(181,229,283,323,376,381,390)
    assert pcs==avr_pcs and 'extrusionOutput+0x10>' in code[int(pcs[2],16)][2]
    # Negative control: bypass the full vector prefix with a synthetic call.
    code[root]=(4,'call',f'; 0x{q:x} <queue>')
    code[root+4]=(2,'reti','')
    shortened,_=terms(root,code,sites,True)
    assert shortened[0]==5 and all(x<y for x,y in zip(shortened,b))
    return a,b,pcs

def crosses(v,k): return v>=3000>v-k

def census(r):
    slots=[v for v in r['newGenerationEnergyBoundaries']['records'] if v['consumedSlots']]
    assert len(slots)==3072 and len({v['consumedGeneration'] for v in slots})==96
    requests=[]
    for a,b in zip(slots,slots[1:]):
        if a['consumedGeneration']!=b['consumedGeneration']: continue
        t=a['timerCommit']; lo,hi=[x for x in t['reads'] if x['address'] in (132,133)][:2]
        assert (lo['address'],hi['address'])==(132,133)
        anchor=lo['value']+256*hi['value']
        assert lo['cycle']-t['compareEpoch']==anchor
        v=t['calls'][0]['returnValue']
        assert v==anchor+b['consumedPeriod'],'arm mismatch'
        requests.append(v)
    assert len(requests)==2976
    return {k:sum(crosses(v,k) for v in requests) for k in (0,51,128,192,256,320,376)}

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    print('Static paths from vector, including 60-cycle prologue, exclusive of endpoint',ORDER)
    for rev,digests in DIGESTS.items():
        for board,h in zip(BOARDS,digests):
            f=(Path('build-'+rev)/board/'disassembly.txt').read_bytes()
            assert sha256(f).hexdigest()==h
            a,b,pcs=static(f.decode())
            print(rev,board,'lower',a,'ATmega2560',b,'PCs',pcs)
    print('Frozen R2 RF2000 G1-96/60, 2976 same-generation returns. Counts crossing 3000, no timing prediction.')
    assert len(sys.argv)==2, 'Supply the frozen RF2000 R2 credit-96 capture'
    raw=Path(sys.argv[1]).read_bytes()
    assert sha256(raw).hexdigest()=='8e10fd3c2703ffca701d682bdeb920adf0851f13ecbd8f57459f5b616ee0db5d'
    r,=json.loads(zlib.decompress(raw))['rows']
    assert [crosses(v,51) for v in (2999,3000,3050,3051)]==[False,True,True,False]
    counts=census(r);print(counts)
    assert counts=={0:0,51:32,128:53,192:74,256:92,320:105,376:115}
    next(v for v in r['newGenerationEnergyBoundaries']['records'] if v['consumedSlots'])['timerCommit']['calls'][0]['returnValue']+=1
    try: census(r)
    except AssertionError as e: assert str(e)=='arm mismatch'
    else: raise AssertionError('mutant accepted')
    print('Synthetic early path detected on eight images, one-cycle false arm rejected')
