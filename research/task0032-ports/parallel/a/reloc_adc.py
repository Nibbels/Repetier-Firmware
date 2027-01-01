"""X44 pilot. Timer3 startup and COMPB publication. See reloc_adc.md.

python3 -B reloc_adc.py CHECKOUT X44_DIR avr-objdump PILOT_CAPTURE_DIR
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx
import pilot_timer as pilot
from reloc_17_profiles import CAPTURE, ELF
import reloc_coreless as core

GRID, PERIOD = 4096, 65536*256


def linked(ins,code):
    # Direct stores only. The object/indirect ownership premises remain.
    sites={0x6e:{0x5a06,0x5ace,0x6162,0x6174,0x77f0,0x18308,0x1d380,0x2b256,0x2b370},
           0x6f:{0x5a18,0x6182,0x619e,0x77ec,0x2be90,0x2bffe},
           0x48:{0x5a12,0x2b764},0x38:{0x5a74,0x6146,0x2aa72,0x2bda4},
           0x7a:{0x5ac4,0x5f4a,0x5f8c,0x2b9b6},
           0x4d5:{0x5ef4,0x2b97a,0x2bbc2},0x4df:{0x5f40,0x2aac4,0x2b93c},
           0x503:{0x2b800},0x201:{0x2b76c,0x2b788},0x505:{0x2b77c},
           0x4fc:{0x2b88a,0x2bb62},0x4fd:{0x2b86c,0x2bb56},0x4fe:{0x2b868,0x2bb52}}
    found={a:set() for a in sites}
    for pc,(_,op,raw) in ins.items():
        if pc>=0x5094 and op in ('out','sbi','cbi','sts'):
            addr=int(raw.split(',')[0],0)+(0 if op=='sts' else 32)
            if addr in sites:
                found[addr].add(pc)
    assert found==sites
    assert code[core.LAYERS.text+1]==62  # initial compensationCountdown at 0x0201
    # Match the exact straight-line blocks and branch targets described in the text.
    for pc,data in {
        0x5a04:'f89410926e0015bc14bc16bc80e488bd37e035bb10926f00',
        0x5ac2:'27e920937a001092c10095bd80936e00',
        0x5eea:'80e480937c001092d4041092d5041092d7041092d604',
        0x5f40:'1092df041092e00487ed80937a0080917a0086fdfccf8091780090917900'
               'e091d404f0e0ea54f24ee49180917b00e3fff0c1886080937b0080917c00807e'
               'e770e82be0937c0080917a00806580937a00',
        0x6110:'8fb7f89410927100109291001092900010929200109295001092940010929d00'
               '10929c0010929b0010929a0010929900109298009fe098bb',
        0x6148:'94e09093910021e0209397088fbf14bc83e085bd80916e008d7f80936e0014bc2fb7f89495bb',
        0x616e:'80916e00846080936e002fbf109280001092820010926f0089e080938100'
               '8ced9fef909389008093880080916f00826080936f00',
        0x1db6:'0d0f0c',0x2b88e:'80917a00807d803909f090c0e0907800f09079008091d604'
                                   '9091d704e80ef91e8091d5048f5f803208f480c1',
        0x2bbba:'f092d704e092d6048093d504f4ce',0x2b8cc:'0f94635b',
        0x2b96e:'81e080831092d7041092d6041092d504123008f017c11f5f1093d404',
        0x2b9b0:'80917a00806580937a00',0x2b6cc:'c0990f94db54',0x2b6de:'c09904c081e0',
        0x2aa70:'81e088bb0895',0x2aac4:'1092df04cfcf',0x2b908:'9091df04992369f0',
        0x2ab0c:'809128019091290120912401309125010597821b930b803d904330f48ab38695817091e08927089580e00895',
        0x2b766:'80910102815080930102811111c08091050591e0892780930505882309f44ac0'
                '8fe38093010281e0809304050f94555b',0x2b81a:'8ee3b5cf',
        0x2b85e:'8091fd049091fe0401969093fe048093fd04843c910509f069c181e08093d904'
                '8091fc048f5f87320cf06cc1',
        0x2bb4a:'873891400cf496ce1092fe041092fd0481e08093d8048cce1092fc0481e08093fb0490ce',
        0x2b796:'8091030581111cc08091de04882331f00f948655811102c00f94e359',
        0x2b7fa:'809103058e5f80930305',
    }.items():
        assert code[pc:pc+len(data)//2].hex()==data,hex(pc)
    path=[pc for pc in sorted(ins) if 0x6148<=pc<=0x616c]
    own=sum(1+int(ins[p][1] in ('lds','sts')) for p in path)
    slots=sum(0x6154<p<=0x616a for p in path)
    assert (own,slots)==(19,9)
    return own,slots


def observe(g,root,ins,cost,target):
    # In the unrestricted vector classify every path. Do not assign
    # refined prices here. Even infeasible repeated clears are retained.
    from pwm_sample_state import edge_cycles
    marks={0x2b764:'B',0x2b800:'F',0x2b88e:'C',0x2b89a:'L',0x2b89e:'H',
           0x2b8ae:'N',0x2bbc2:'I',0x2b6cc:'T',0x2a9b6:'S',0x2aa72:'W',
           0x2b972:'Y',0x2b97a:'P',0x2b9b6:'R'}
    words={root:{''}}
    complete=set()
    order=list(nx.topological_sort(g))
    for u in order:
        labels={s+marks.get(u[0],'') for s in words.pop(u)}
        if not g[u]:
            assert ins[u[0]][1]=='reti'
            complete.update(labels)
        for v in g[u]:
            words.setdefault(v,set()).update(labels)
    assert complete=={'BFC','BFCLHNIR'}|{'BFCLHNT'+'SW'*k+'YPR' for k in range(4)}
    # The two observed wraps precede B. Counter phase excludes compensation,
    # frame and periodic branches. Bound OCR0B through ADC publication
    # if this B did NOT acknowledge TOV3. Charge even OUT OCR0B itself.
    def no_ack(cold):
        excluded={0x2b792,0x2b7b2,0x2bb52,0x2bb62,0x2b878,0x2aa72,0x2b6ea}
        if cold:
            excluded.add(0x2b910)  # prior clear without a lease invalidates the batch
        best={u:0 for u in g if u[0]==0x2b764}
        ends=[]
        for u in order:
            if u not in best or u[0] in excluded:
                continue
            if u[0]==0x2b972:
                ends.append(best[u])
                continue
            for v in g[u]:
                best[v]=max(best.get(v,0),best[u]+edge_cycles(ins,cost,target,u,v))
        return max(ends)
    limits=no_ack(True),no_ack(False)
    assert len(g)==17013 and limits==(292,339)
    return limits


def timing(own,slots,carry,body,conversion=14*128):
    waits=sorted(((64-count)%256+1)*64-phase for count in range(256) for phase in range(64))
    assert waits==list(range(1,16385))
    first=own+slots*carry+waits[-1]
    latest=4032+10+body
    history=64*GRID+latest
    earliest=3+65535*256+1  # origin is OUT TIFR3, start is three clocks later
    if latest+conversion>=2*GRID or history>=PERIOD or first+history>=earliest:
        raise ValueError('startup or history not established')
    count=1+(earliest-1-first-latest)//GRID
    return dict(firstFlag=first,firstWindow=first+history,history=history,
                conversionReady=latest+conversion,firstWrapFloor=earliest,beforeWrap=count)


def steady(ocr,ack,full,low):
    # Reuse A's additive 112 in each upper bound, not an observed OCR delay.
    assert 112<=ocr<4032 and ack<16384
    select=ocr-112
    reti=select+full
    age=4*64*GRID+reti
    assert reti+14*128<2*GRID and age<6250*256
    return dict(selection=select,reti=reti,sameChannel=3*64*GRID+reti,
                stampAge=age,margin=6250*256-age,timer3Low=256+GRID+select+low,
                timer5Low=256+128*GRID+reti)


def profile(d,limits):
    rows=d['rows']['22']
    epoch=d['timer3']
    phase=epoch+PERIOD-d['wrap']
    assert 0<=phase<256 and epoch+16==d['w1c']<rows[0][0]<=d['w1c']+16384
    assert d['adcLost']==0 and d['restarts']==len(rows)+1 and d['polls']==2*len(rows)
    assert d['published'][0][:3]==[32,10456925,0]
    assert rows[31][1]<10456925<rows[31][-1]
    assert d['wrap']<d['grants'][0][0]<d['bedGrants'][0][0]<d['x4'][0][0]<d['x10'][0][0]
    assert d['wrap']+5*PERIOD<d['grants'][0][0] and d['x10'][0][0]<d['wrap']+6*PERIOD
    for i,k in enumerate((1,7)):
        wrap=d['wrap']+(k-1)*PERIOD
        n=4096*k
        due,start,out,end=rows[n-1]
        assert rows[n-2][-1]<wrap and wrap+1280==due<=start<out<end<wrap+PERIOD
        assert n%125 not in (0,62) and (2*(n-1))%256==254
        assert n%39 and n%391 not in (0,196)
        m,published,index,_=d['published'][n//32-1]
        assert (m,index)==(n,1) and published<end
        assert limits[i]<published-out==(302,401)[i]
        assert max(x for x in d['leaseMask'] if x[0]<wrap)[1]==6*i
        assert not any(wrap<=t<=end for t,_ in d['leaseMask'])
        if not i:
            assert all(not mask for t,mask in d['leaseMask'] if t<=end)
        else:
            assert d['x4'][0][1] and d['x10'][0][1]
            for ch,key in enumerate(('grants','bedGrants')):
                t,top=max(x for x in d[key] if x[0]<wrap)
                j=d[key].index([t,top])
                cli=d['temperatures'][2*j+ch][0]
                sample=wrap-(12500-top)*256
                assert cli<=t and sample<=t and cli<sample+256
                assert 0<top<12500 and wrap-12500*256<t<wrap<end<wrap+(top-4)*256
                assert not any(wrap<=t<=end for t,_ in d[key])
    return epoch,d['wrap'],rows[0][0]


def run(root,folder,objdump,captures):
    raw=(captures/'capture.json').read_bytes()
    assert sha256(raw).hexdigest()==CAPTURE
    meta=json.loads(raw)
    assert meta['kind']=='pilot' and meta['image']['ELF']==ELF and meta['releaseProof'] is False
    assert meta['map']['startup']['0x28bfc']=='0x2b972'
    pilot.verify(objdump,'13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2')
    pilot.verify(folder/'build/Repetier.ino.elf',ELF)
    pilot.verify(folder/'symbols.txt',meta['image']['PINS']['symbols.txt'])
    _,_,decode=core.source(root,core.LAYERS)
    sys.path.insert(0,str(root/'tools/task0034'))
    from lease_gpio_latency import gpio_latency
    z=pilot.Pilot(root,folder,objdump)
    irq=pilot.pilot_graph(root)
    ins,labels,ranges,_=decode(core.BOARD,z.read(pilot.P+'disassembly.txt').decode())
    assert tuple(ranges)==core.LAYERS.tables
    code=z.read(pilot.P+'build/Repetier.ino.elf')[148:148+core.LAYERS.size]
    assert sha256(code.ljust(1<<18,bytes(1))).hexdigest()==meta['image']['FLASH']
    own,slots=linked(ins,code)
    cut=gpio_latency(core.BOARD,ins,labels,irq['target'],True)['priorityFallback']['22']
    assert cut['flagReadSite']=='0x2b750' and cut['cyclesFromFirstHandlerInstruction']=={'PB4':83,'PE2':85}
    lows=10+max(cut['cyclesFromFirstHandlerInstruction'].values())
    bounds=[]
    def events(z,p,g,root,ins,labels,cost,target):
        bounds.append(observe(g,root,ins,cost,target))
        return irq['event_costs'](z,p,g,root,ins,labels,cost,target)
    with patch.dict(irq['inventory'].__globals__,event_costs=events):
        q=irq['inventory'](z,core.BOARD,constant_pwm=True)
    limits,=bounds
    assert set(q)=={17,21,22,23,25,26,32}
    assert all(not r['interruptOpenSites'] and not r['unresolvedOwnCpuCycles'] for v,r in q.items() if v!=17)
    carry=10+max(q[v]['ownCpuBodyCycles'] for v in (21,23,25,26,32))
    body=q[22]['ownCpuBodyCycles']
    phase=q[22]['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert phase['bodyThroughOcr0bWriteUpperCycles']+10==112 and phase['compareSpacingCycles']==GRID
    assert (carry,body)==(262,1557)
    profiles={}
    for name,pins in meta['profiles'].items():
        raw=(captures/name).read_bytes()
        assert sha256(raw).hexdigest()==pins[name]
        profiles[name]=profile(json.loads(raw),limits)
    assert len(profiles)==6 and set(profiles.values())=={(10324339,27101440,10329600)}
    # Fail on a misassigned bit in each phase and at the conversion boundary.
    for pc in (0x5f8c,0x6146,0x616c,0x2b88e,0x2aa72):
        bad=bytearray(code)
        bad[pc]^=1
        try:
            linked(ins,bad)
        except AssertionError:
            continue
        raise AssertionError(hex(pc))
    try:
        timing(own,slots,carry,body,2*GRID-4032-10-body)
    except ValueError:
        pass
    else:
        raise AssertionError('conversion equality accepted')
    return dict(pilot=ELF,releaseProof=False,profiles=len(profiles),noAck=limits,
                startup=timing(own,slots,carry,body),
                E17=steady(3967,15851,992,lows),E18=steady(3955,15991,1132,lows))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
