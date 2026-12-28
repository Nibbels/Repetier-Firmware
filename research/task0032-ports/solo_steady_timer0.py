"""Linked conditional Timer0 floor for 10190 X slots on RF2000-X44.

Supply the checker checkout, #2995 ZIP or a supported local build, and
optionally its independently recorded wet.json. No Timer1 acceptance override.
"""
from bisect import bisect_left,bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile
import networkx as nx
from edge_floor import clocks,distances

BOARD='RF2000-X44'
N=10190
TARGET=N*1072
# ELF .text, normalized listing, reviewed Timer1 mask and A response
PINS={
    '2995':('a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a',
            'd175cd2be4d14b8853822f1f3a341b790753414395d04a70e8aa6d009ec368ca',1378,3963),
    'level':('4ecb1ebd5471742248e3801da0ddaedbed9936d1eca8571878a1eec84fccf3df',
             '186f6b64e916f2a8cbd82ee63b133f33483a493709053d21b8e7967be797ab1f',1411,3963),
    'directcheck':('8b54191d380287ac057da79fb10170c3ca0d1372b8862d8701bb9bfdf8ccd883',
                   '555b70d9b741c7dabea8008fb9a1ee6b13a12b015e0f49b6b0487ab6a85a31be',1397,3937),
    'levelreuse':('634767b11fa9b1abc983cd31bc6402c03a61ef700c6d49d220de764d6650cd8e',
                  '4f6de2dbed584a6638e0e82d40b3743a9fbec4f259ee6d6fe4123e566ddb6f8c',1412,3967),
    'levelinline':('395d7d6c2335b1f9e53ca85034c56dcb400c045ee83d32147344d2b1d41147c8',
                   '7291f0764bce19f3ea50ab71d860f9f418c4c2ce54ec48c2d2ade1d78b16e071',1397,3937),
}


TRACES={
    'levelreuse':'c6a3c88328955741f0afa60906fec28507a5cbb89f1f333d566c33aece0cf5cb',
    '2995':'1f4444f41828cddbf0c1b59d5fd3e0e9fb08e1d6283e1f770cf89f7d6497de0d',
    'level':'dc546c0fcb9f2375632ea50c572b0ed09de2120755d8380f9d29fcf4ff8e8042',
    'directcheck':'ae2940ebd6f8e816f007fd61ea1814ecb2ca51b30ce020be9b1788eb071720ba',
    'levelinline':'5f3ceac98e61547bf99f8ca19a4de65263dc1b2030b26f062d3802c41bd26f95',
}


class Image:
    def __init__(self,path):
        self.path=path
        self.z=ZipFile(path) if path.is_file() else None
        elf=self.read(BOARD+'/build/Repetier.ino.elf')
        assert int.from_bytes(elf[56:60],'little')==148
        self.code=elf[148:148+int.from_bytes(elf[68:72],'little')]
        dis=self.read(BOARD+'/disassembly.txt')
        pin=sha256(self.code).hexdigest(),sha256(dis.split(b'\n',2)[2]).hexdigest()
        self.name,=[k for k,v in PINS.items() if pin==v[:2]]
        for symbol,size,digest in [
                ('__vector_21',0x232,'f61cba31b21200a2c89d485f9dc28de0e44db68b541d616f406b6dfc5388e864'),
                ('__vector_23',0x6e,'6f7007d67a253f299597a3b20b1a2bd514b8d9e3372208c7f21be7dcc9eaa5da'),
                ('ExtrusionOutput::startTimer(int,',0xcc,'c7f7ecfdc3d8adf9d051c2972db8de1d43cb0d48e378ebc9f1c505e87e9493c5')]:
            lines=self.read(BOARD+'/symbols.txt').decode().splitlines()
            start,=[int(s.split()[0],16) for s in lines if (' T '+symbol) in s]
            assert sha256(self.code[start:start+size]).hexdigest()==digest
        if self.z:
            assert self.name=='2995' and sha256(path.read_bytes()).hexdigest()=='c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61'

    def read(self,s):
        return self.z.read(s) if self.z else (self.path/s).read_bytes()

    def source(self,name,start,end,pin):
        s=self.read(BOARD+'/build/sketch/'+name).decode()
        i=s.index(start)
        assert sha256(s[i:s.index(end,i) if end else None].encode()).hexdigest()==pin


def op(ins,pc):
    return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()


def xgate(g,root,ins,gate,blocked):
    # Three admission boundaries after SEI and its mandatory first NOP.
    pc=int(gate['gateEntry'],16)
    assert sorted(u[0]-pc for u in g if pc<=u[0]<=pc+8 and u not in blocked)==[4,6,8]
    x={u for u in g if op(ins,u[0])==('sbi','0x11, 0')}
    pcs={u[0] for u in x}
    assert len(pcs)==2 and pcs=={p for p in ins if op(ins,p)==('sbi','0x11, 0')}
    without=g.subgraph(u for u in g if u[0]!=pc)
    assert not x.intersection(nx.descendants(without,root))
    # No path starting after one STEP can reach either STEP again.
    seen={v for u in x for v in g[u]}
    todo=list(seen)
    while todo:
        for v in g[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    assert seen.isdisjoint(x)
    return sorted(pcs)


def masks(ins):
    # In the operating interval only arm (captured mask OR 2) and stops
    # (mask AND 253) may write TIMSK0. Setup and terminal reset excluded.
    writers=sorted(p for p in ins if op(ins,p)[0]=='sts' and op(ins,p)[1].startswith('0x006e,'))
    assert len(writers)==9
    for p in writers[:4]+[writers[6]]:
        reg=op(ins,p)[1].split(', ')[1]
        if reg=='r19':
            assert op(ins,p-2)==('ori','r19, 0x02')
        else:
            assert op(ins,p-2)==('andi',reg+', 0xfd')
            assert op(ins,p-6)==('lds',reg+', 0x006e')
    assert op(ins,writers[7]-2)==('ori','r24, 0x04')
    assert op(ins,writers[7]-6)==('lds','r24, 0x006e')
    assert [op(ins,p)[1] for p in [writers[4],writers[5],writers[8]]]==['0x006e, r1','0x006e, r24','0x006e, r1']
    clears=sorted(p for p in ins if op(ins,p)[0]=='out' and op(ins,p)[1].startswith('0x15,'))
    assert len(clears)==5 and all(op(ins,p-2)==('ldi','r24, 0x02') for p in clears[:3])
    assert clears[3]==writers[4]+16 and clears[4]==writers[7]-8
    assert not any((op(ins,p)[0]=='sts' and op(ins,p)[1].startswith('0x0035,')) or
                   (op(ins,p)[0] in ('sbi','cbi') and op(ins,p)[1].startswith('0x15,')) for p in ins)


def compa(g,root,ins):
    # Resolve each actual data branch for the aligned, unblocked case.
    off=root[0]-0xd8cc
    move={0xda22:0xda26,0xda2c:0xda30,0xda34:0xda38,0xda3c:0xda40,0xda6c:0xda86,0xda92:0xda9c}
    assert op(ins,off+0xda44)==('sbi','0x02, 4')
    assert op(ins,off+0xda4a)==('ldi','r18, 0x08')
    assert op(ins,off+0xda4c)==('dec','r18') and ins[off+0xda4e][1]=='brne'
    assert op(ins,off+0xdaf8)==('sts','0x006e, r24')
    for change,expected in [(move,231),({0xda22:0xda24},145)]:
        force={0xd8fc:0xd918,0xd92c:0xd930,0xd934:0xd938,0xd93c:0xd940,
               0xd946:0xd948,0xd95e:0xd960,**change}
        elapsed=8
        u=root
        pcs=Counter()
        while g.out_degree(u):
            pc=u[0]-off
            pcs[pc]+=1
            if pc==0xda4e:
                target=0xda4c if pcs[pc]<8 else 0xda50
            else:
                target=force.get(pc)
            v,=[v for v in g[u] if target is None or v[0]==target+off]
            elapsed+=clocks(ins,u[0],v[0])
            u=v
        assert ins[u[0]][1]=='reti' and elapsed+5==expected
        assert set(force)<=pcs.keys()
        if change==move:
            assert pcs[0xda44]==pcs[0xd996]==1 and pcs[0xda4c]==8
        else:
            assert pcs[0xdaf8]==1 and pcs[0xda44]==pcs[0xd996]==0


def pwm(g,root,ins):
    off=root[0]-0xde92
    # Bits: key, sample, full batch, heater, compensation, scan tick,
    # 196th tick, 391st tick. The two last sites are mutually exclusive.
    sites=[p+off for p in (0xe14a,0xe022,0xe042,0xdf26,0xdefc,0xe2ea,0xe000,0xe2da)]
    assert [ins[p][1] for p in sites]==['in','lds','lds','lds','lds','sts','ldi','sts']
    assert [op(ins,p+off) for p in (0xe016,0xe022,0xe036,0xe03c,0xe13e)]==[
        ('lds','r24, 0x007a'),('lds','r14, 0x0078'),('lds','r24, 0x04cd'),
        ('cpi','r24, 0x20'),('sts','0x007a, r24')]
    # Minimize full return paths. Separate event combinations at joins.
    visits={root:{0:8}}
    ends={}
    for u in nx.topological_sort(g):
        prices=visits.pop(u)
        bit=(1<<sites.index(u[0])) if u[0] in sites else 0
        if not g.out_degree(u):
            assert ins[u[0]][1]=='reti'
            for i,t in prices.items():
                ends[i]=min(t+5,ends.get(i,10**9))
        for v in g[u]:
            merged=visits.setdefault(v,{})
            price=clocks(ins,u[0],v[0])
            for i,t in prices.items():
                assert not bit&i
                m=i|bit
                if t+price<merged.get(m,10**9):
                    merged[m]=t+price
    assert len(ends)==144
    for m,t in ends.items():
        assert t==235+sum(c for i,c in enumerate((69,29,170,28,29,6,-3,10)) if m&(1<<i))
    prefix=distances(g,ins,[root],{})
    poll=min(t+8 for u,t in prefix.items() if u[0]==off+0xe016)
    tails=distances(g,ins,[x for x in g if x[0]==off+0xe13e],{})
    # The restart itself is a two-cycle store. Only count work after it.
    tail=min(t+5-2 for u,t in tails.items() if ins[u[0]][1]=='reti')
    scan=distances(g,ins,[x for x in g if x[0]==off+0xe13e],{off+0xe146:off+0xe14a})
    withkey=min(t+5-2 for u,t in scan.items() if ins[u[0]][1]=='reti')
    assert (poll,tail,withkey)==(153,72,141)
    assert 4096+poll+tail-14*128-2*1072==385
    assert 4032+1567+14*128<8192
    return poll,tail


def overflow(g,root,ins):
    # Branch on the fractional accumulator, plus three modulo 125.
    p=root[0]+0x30
    assert [op(ins,k) for k in (p-6,p-4,p-2)]==[('ldi','r18, 0x03'),('add','r18, r19'),('cpi','r18, 0x7d')]
    assert ins[p][1]=='brcc'
    for dest,n in [(p+2,80),(p+50,85)]:
        costs=distances(g,ins,[root],{p:dest})
        assert [t+13 for u,t in costs.items() if ins[u[0]][1]=='reti']==[n]


def linked(checker,z):
    src=checker/'tools/task0034'
    sys.path[:0]=[str(src),str(checker/'tools/task0032')]
    import advance_service as service
    assert sha256((src/'irq-mask-cfg.py').read_bytes()).hexdigest()=='dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56'
    assert sha256(Path(service.__file__).read_bytes()).hexdigest()=='d4abc50f7bc01019a879058ab3dd2d260e0a3faa27882d62f567ded1a2e0de0f'
    irq=runpy.run_path(str(src/'irq-mask-cfg.py'))
    z.source('HAL.cpp','inline __attribute__((always_inline)) void serviceTemperatureAdc()',
             'volatile bool watchdogActive','882277d34aa25a93bdf780f72d433c36af5e68c2224a99fc2164496236c44049')
    z.source('HAL.cpp','// Compute the full-width bookkeeping before sampling',
             '\n#if !defined X19_PIN','8b2d3a0b816c699d513383b3ea63d9f046c8a18247dedf0211cc798a613ef773')
    z.source('AvrClock.cpp','ISR(TIMER0_OVF_vect)','unsigned long millis()',
             '0f211f91c2a6cfc13d223053d4fdae2aa72f44bd3ebba2952979d9493eeeb0a5')
    z.source('ExtrusionOutput.h','class ExtrusionOutput {',None,
             '6246a9d39659837e75294a9bbdc05e3d2ee592137d6f6e45297821003ed0b66e' if z.name=='2995' else
             '882a1609b86f4d42efac4598d9ecba8cf590c230b722d6860a226237da55ee2d')
    assert irq['VECTORS']==(17,21,22,23,25,26,32)
    assert '#define ANALOG_PRESCALER _BV(ADPS0) | _BV(ADPS1) | _BV(ADPS2)' in z.read(BOARD+'/build/sketch/HAL.h').decode()
    gate={}
    result={}
    def observe(g,ins):
        root,=(x for x in g if not g.in_degree(x))
        v,=(v for v in irq['VECTORS'] if irq['target'](ins[v*4][2])==root[0])
        assert ins[v*4][1]=='jmp'
        blocked=irq['admission_blocked_states'](g,ins)
        if v==17:
            masks(ins)
            # Original gate checks call admission_blocked_states again.
            with patch.dict(irq['inventory'].__globals__,admission_blocked_states=irq['admission_blocked_states']):
                gate.update(irq['pending_advance_gate'](z,BOARD+'/',g,root,ins))
            result['xSites']=xgate(g,root,ins,gate,blocked)
        elif v==21:
            compa(g,root,ins)
        elif v==22:
            result['adc']=pwm(g,root,ins)
        elif v==23:
            overflow(g,root,ins)
        return blocked
    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=observe):
        report=irq['inventory'](z,BOARD,constant_pwm=True)
    assert [report[v]['states'] for v in (21,22,23)]==[224,17013,45]
    assert [report[v]['ownCpuBodyCycles']+10 for v in (21,22,23)]==[262,1567,87]
    assert not any(report[v]['interruptOpenSites'] for v in report if v!=17)
    assert report[17]['selfMask']['statePairs']>=report[17]['states']
    report[17]['pendingAdvanceGate']=gate
    paths,_=service.linked_compare_paths(z.read(BOARD+'/disassembly.txt').decode())
    assert max(r['readThroughClearUpperCycles'] for r in paths)==47
    kept,=[p['retainedTarget'] for p in paths if 'retainedTarget' in p]
    assert kept['oldDistanceTicks']==[0,1] and kept['readThroughEnableUpperCycles']==9
    print(z.name,'linked interrupts',result,flush=True)
    # Independent foreground analysis, pricing EECR on every visit.
    mask=runpy.run_path(str(src/'foreground-irq-masks.py'))
    ctx=runpy.run_path(str(src/'contextual-stack-diagnostic.py'))
    row=mask['inventory'](z,BOARD,ctx['fg'],irq,price_eeprom=True)
    fg={**row,**row['eepromAdmission']}
    assert (fg['maxInFlightInstructionCycles'],fg['extraPerVisit'],fg['continuousForegroundHeaterResponseCycles'])==(6,4,1000)
    admission=service.pending_admission_upper({str(v):r for v,r in report.items()},fg)
    arming=report[17]['acyclicAdmissionMaskedBodyCycles']
    response=admission['pendingToSelectionUpperCycles']
    assert (arming,response)==PINS[z.name][2:]
    first=arming+3*64+response+262+9
    both=first+38*64+response+262+9
    assert both<12*1072 and first<6*1072
    result.update(mask=arming,pending=response,first=first,both=both)
    return result


def missed(m,b):
    # m misses with predecessors among the first b completed calls.
    # Of b-1 predecessor positions, <= ceil(b/4) non-adjacent ones can
    # be non-key: the non-key positions always occur in adjacent pairs.
    return m*385+max(0,m-(b+3)//4)*69


def budget(t,joint=True):
    assert t>=TARGET
    b,o=t//4096-1,t//16384-1
    keys=2*(b//4)+max(0,b%4-2)
    extras=2*(b//125)+int(b%125>=63)
    # The count m excludes a possible miss at the first included poll.
    excess=t-TARGET
    plain=(b+3)//4
    m=min(excess//385,(excess+69*plain)//454)
    assert missed(m,b)<=excess<missed(m+1,b)
    samples=max(b//2,b-1-m) if joint else b//2
    pwm=235*b+69*keys+29*samples+170*(samples//32)+28*(b//128)+29*extras
    pwm+=6*(b//39)-3*((b+390)//391)+10*(b//391)
    ovf=80*o+5*(3*o//125)
    a=231*749+145*748
    # No assumption of monotonicity across a new possible miss.
    change=min((b+2)*4096,TARGET+missed(m+1,b))
    total=a+pwm+ovf
    return dict(pwm=b,keys=keys,samples=samples,overflow=o,A=a,B=pwm,O=ovf,
                total=total,noADC=total-29*samples-170*(samples//32),change=change)


def earliest(own,joint):
    t=TARGET
    while True:
        row=budget(t,joint)
        required=own+row['total']
        if t>=required:
            assert t==TARGET or t-1<own+budget(t-1,joint)['total']
            return t
        # Both event counts and the miss allowance are constant up to
        # the next break. Do not iterate as if the floor were monotone.
        t=min(required,row['change'])


def controls():
    # A bypass, a repeated STEP and a missing open boundary must each
    # invalidate the X argument, even on a minimal two-site example.
    graph=nx.DiGraph()
    nx.add_path(graph,[(i,) for i in range(0,12,2)])
    graph.add_edge((10,),(12,))
    graph.add_edge((10,),(14,))
    ins={i:(2,'sbi','0x11, 0') if i>=12 else (2,'nop','') for i, in graph}
    def check(g,extra=()):
        return xgate(g,(0,),ins,{'gateEntry':'0x2'},{(0,),(2,),(4,),*extra})
    assert check(graph)==[12,14]
    for edge in [((0,),(14,)),((12,),(12,)),None]:
        altered=graph.copy()
        if edge:
            altered.add_edge(*edge)
        try:
            check(altered,() if edge else ((8,),))
        except AssertionError:
            continue
        raise AssertionError('accepted invalid gate or repeated X')
    assert budget(TARGET)['noADC']==1055162
    assert budget(TARGET)['total']==1146528 and budget(TARGET,False)['total']==1100760
    assert [budget(TARGET+i)['samples'] for i in (0,384,385)]==[2664,2665,2664]
    # Check the counting lemmas by independent phase enumeration.
    for n in range(1,270):
        assert min(sum((k+i)%4>=2 for k in range(n)) for i in range(4))==2*(n//4)+max(0,n%4-2)
        assert min(sum((k+i)%125 in (0,62) for k in range(n)) for i in range(125))==2*(n//125)+int(n%125>=63)
        for i in range(4):
            take=0
            prev=-2
            for k in range(n-1):
                if (k+i)%4<2 and k>prev+1:
                    take+=1
                    prev=k
            assert take<=(n+3)//4
    for extra in (1,384,385,386,1024,4999):
        own=TARGET-budget(TARGET)['total']+extra
        assert earliest(own,True)==next(t for t in range(TARGET,TARGET+10000) if t>=own+budget(t)['total'])


def audit(d,cert):
    from solo_rate_check import long_route
    route=long_route(d)
    assert route['group']==1 and route['minStep']>=1072
    assert route['ledger']==[-2,2,21,896,906]
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert all(p-2 in cert['xSites'] for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r)
    a,b=x[1000],x[-1001]
    core=route['core']
    assert len(x)==12191 and b-a==core['time']
    log=d['eLog']
    state=bytearray.fromhex(log['begin'][1])
    mask=log['begin'][3]
    for t,pc,address,v,i,k in log['writes']:
        if t>=a:
            break
        if 0xa35<=address<0xa46:
            state[address-0xa35]=v
        if address==0x6e:
            mask=v
    assert state.hex()=='0000150046240000000000000001000100' and mask==5
    current=[r for r in log['writes'] if a<r[0]<b]
    assert all(r[3] in (5,7) for r in current if r[2]==0x6e)
    assert not any(r[2] in (0xa37,0xa38,0xa42) or 0xa3a<=r[2]<=0xa3d for r in current)
    bookings=[t for t,pc,address,v,i,k in current if address==0xa35 and k==17]
    expected=[i*12191//896 for i in range(896) if 1000<i*12191//896<=11190]
    assert [bisect_right(x,t) for t in bookings]==expected
    assert len(expected)==749 and expected[-1]==11184
    assert Counter(j-i for i,j in zip(expected,expected[1:]))=={13:294,14:454}
    A=[(s,e) for _,s,e in d['rows']['21'] if a<s<b]
    assert [e-s for s,e in A]==749*[231,145]
    for k,t in enumerate(bookings):
        (u,v),(w,y)=A[2*k:2*k+2]
        assert t<u<v<w<y<(bookings[k+1] if k+1<len(bookings) else b)
        assert v-t<=cert['first'] and y-t<=cert['both']
    B=[(due,s,e) for due,s,store,e in d['rows']['22'] if a<=due and e<=b]
    assert len(B)>=(b-a)//4096-1
    counts=Counter(bisect_left(x,e)-bisect_right(x,due) for due,s,e in B)
    assert set(counts)<={0,1}
    floor=budget(TARGET)['total']
    timer0=sum(core['services'][i] for i in (21,22,23))
    own=core['own']
    assert timer0>=budget(b-a)['total']
    t=earliest(own,True)
    assert TARGET<t<=b-a
    return dict(own=own,deficit=own+floor-TARGET,measuredTimer0=timer0,
                XwithinB=dict(counts),observedMaxB=max(e-due for due,s,e in B),
                fallback=earliest(own,False),earliest=t,speed=round(N*16e6/152.38/t,3))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):
        raise SystemExit(__doc__)
    controls()
    checker,path,*trace=(Path(x).resolve() for x in sys.argv[1:])
    image=Image(path)
    cert=linked(checker,image)
    print(image.name,cert,budget(TARGET),budget(TARGET,False),flush=True)
    if trace:
        data=trace[0].read_bytes()
        assert sha256(data).hexdigest()==TRACES[image.name]
        print('trace',audit(json.loads(data),cert))
    print('releaseProof=False')
