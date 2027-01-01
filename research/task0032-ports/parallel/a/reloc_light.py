"""X44. Conditional COMPB ceilings at service indices divisible by four.
Arguments: source checkout, then the six inputs of reloc_resume.py.
Accepts the pair #3006/#1442 or #3007/#1443. No new firmware execution.
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from struct import unpack_from
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import reloc_resume as rr

BOARD='RF2000-X44'
PUBLISH=(30240,30432,30656,31168,31680,32928,33184,33344,33824)
SIMPLE=(28508,28568,29096)
MARKS={0x2b75c:'F',0x2b774:'W',0x2b79e:'H',0x2b9c2:'K',
       0x2aa72:'A',0x2b6e0:'R',0x2b97a:'P'}
WRAP=65536*256


def image(z):
    elf=z.read(BOARD+'/build/Repetier.ino.elf')
    h=unpack_from('<I',elf,28)[0]
    kind,start,va,pa,count=unpack_from('<IIIII',elf,h)
    assert (kind,va,pa,count)==(1,0,0,247704)
    assert unpack_from('<IIIIII',elf,h+32)==(1,start+count,0x800200,count,688,688)
    assert unpack_from('<IIIIII',elf,h+64)[2:]==(0x8004b0,0x8004b0,0,4914)
    assert elf[start+count+1]==62  # initial compensationCountdown
    return elf[start:start+count]


def graph(tree,arduino,native,observer=None):
    tools=tree.resolve()/'tools/task0034'
    modules=('irq-mask-cfg','pwm_event_cost','pwm_sample_state','avr_constant')
    src=b''.join((tools/(name+'.py')).read_bytes() for name in modules)
    assert sha256(src).hexdigest()=='a13769e65fc3f610139dfe02470070847590ba329908a88a67057adc17e5b720'
    sys.path.insert(0,str(tools))
    irq=runpy.run_path(str(tools/'irq-mask-cfg.py'))
    import pwm_sample_state as pwm
    for name in modules[1:]:
        assert Path(sys.modules[name].__file__).resolve()==tools/(name+'.py')
    event=irq['event_costs']
    paths={}

    def inspect(z,p,g,root,ins,labels,cost,target):
        official=event(z,p,g,root,ins,labels,cost,target)
        assert official['eventSites']==dict(heaterFrame='0x2b7b2',compensation='0x2b792',
                                            adcPublication='0x2b97a',keyScan='0x2b9c2')
        assert root[0]==labels['__vector_22']==0x2b70a
        pcs={u[0] for u in g}
        assert (len(g),len(g.edges),len(pcs))==(17013,18752,809)
        assert code[88:92]==other[88:92]==bytes.fromhex('0d94855b')
        for pc in pcs:
            end=pc+ins[pc][0]
            assert code[pc:end]==other[pc:end] and ins[pc][1] not in ('ijmp','eijmp','icall','eicall')
        def op(t):
            return ins[t][1],pwm.operands(ins[t][2])
        for a,writes in ((0x201,{0x2b76c,0x2b788}),(0x505,{0x2b77c}),
                         (0x503,{0x2b800}),(0x4ff,{0x2b80a})):
            assert {t for t in ins if op(t)[0]=='sts' and op(t)[1][0]==f'0x{a:04x}'}==writes
        assert op(0x2b7fe)==('subi',('r24','0xfe')) and op(0x2b808)==('subi',('r24','0xff'))
        for t,guard in [(0x2b774,0x2b770),(0x2b79e,0x2b79a),(0x2b9c2,0x2b9be),
                        (0x2b75c,0x2b75a),(0x2b6e0,0x2b6de),(0x2aa72,0x2aa70)]:
            assert {v[0] for u in g if u[0]==t for v in g.pred[u]}=={guard}
        assert op(0x2b6de)==('sbic',('0x18','0'))
        assert op(0x2aa70)==('ldi',('r24','0x01'))
        assert {t for t in pcs if op(t)[0]=='out' and op(t)[1][0]=='0x18'}=={0x2aa72}
        # As in D's b_once.costs, keep every event word until RETI.
        # Use the constant-tracked DAG before memory or wrap refinement.
        live={root:{'':8}}
        for u in nx.topological_sort(g):
            head=live.pop(u)
            letter=MARKS.get(u[0],'')
            if not g[u]:
                assert ins[u[0]][1]=='reti'
                for w,t in head.items():
                    paths[w+letter]=max(paths.get(w+letter,0),t+cost('reti'))
            for v in g[u]:
                step=pwm.edge_cycles(ins,cost,target,u,v)
                out=live.setdefault(v,{})
                for w,t in head.items():out[w+letter]=max(out.get(w+letter,0),t+step)
        assert not live and len(paths)==144
        if observer is not None:
            observer(g,root,ins,cost,target,code,other)
        return official

    with ZipFile(arduino) as z, ZipFile(native) as n:
        code,other=image(z),image(n)
        assert z.read(BOARD+'/build/sketch/HAL.cpp').split(b'\n',1)[1]==(tree/'Repetier/HAL.cpp').read_bytes()
        with patch.dict(irq['inventory'].__globals__,event_costs=inspect):
            result=irq['inventory'](z,BOARD,constant_pwm=True)[22]
        ci=json.loads(z.read('task0032/irq-cpu.json'))['boards'][BOARD]['22']
        assert result['ownCpuBodyCycles']==ci['ownCpuBodyCycles']==1557
        assert not result['interruptOpenSites']
        assert json.loads(json.dumps(result['eventCostDiagnostic']))==ci['eventCostDiagnostic']
    # Away from the start of the heater frame, fastAction may
    # still run. Bound both cases for a non-publishing service.
    keys={w:t for w,t in paths.items()
          if not set(w)&set('FHP') and w.count('A')<=1}
    assert max(keys.values())==keys['WK']==604
    assert max(t for w,t in keys.items() if 'W' not in w)==keys['K']==536
    ok={w:t for w,t in paths.items() if not set(w)&set('FHK')}
    prices=tuple(max(t for w,t in ok.items() if ('P' in w)==pub and w.count('A')<=1)
                 for pub in (False,True))
    nowdi=tuple(max(t for w,t in ok.items() if ('P' in w)==pub and
                    w.count('A')<=1 and 'W' not in w) for pub in (False,True))
    assert prices==(390,776) and nowdi==(322,708) and (ok[''],ok['P'])==(322,553)
    assert 48096%4==0 and 48096%125==96  # V1, independent of the V2 calendar
    assert ok['RP']==568 and ok['WP']==621 and ok['ARAP']==848
    return prices,nowdi,ok


def calendar(d,prices,ok):
    rows=d['rows']['22']
    assert d['restarts']==len(rows)+1 and d['polls']==len(rows)*2 and not d['adcLost']
    assert d['wrap']==(d['timer3']//256+65536)*256
    assert d['timer3']<d['w1c']<rows[0][0]<=d['w1c']+16384
    pub={i for i,*_ in d['published']}
    assert pub==set(range(32,len(rows)+1,32))
    for i,t,*_ in d['published']:
        assert rows[i-1][1]<t<rows[i-1][-1]
    peak=[0,0]
    strong=[]
    for i,(f,s,_,r) in enumerate(rows,1):
        assert f==rows[0][0]+4096*(i-1) and 0<=s-f<=3834 and 0<r-s<=1567
        if i%128!=1 and i not in pub:
            assert r-s<=(604 if i%125 in (0,62) else 536)
        if i%4:continue
        assert 2*(i-1)%256 and (i-1)%256 and not (2*i&4)
        k=int(i in pub)
        assert r-s<=prices[k]
        peak[k]=max(peak[k],r-s)
        if i%125 not in (0,62):
            assert r-s<=(322,708)[k]
        if i not in SIMPLE+PUBLISH:continue
        assert (i in PUBLISH)==bool(k) and i%125 not in (0,62)
        if k:
            # Even charging the broad service and full selection delay,
            # no TOV3 can occur from the preceding publication's flag
            # through the end of this snapshot. No measured B price used.
            assert i-32 in pub
            previous=rows[i-33][0]
            assert (previous-d['wrap'])//WRAP==(f+3834+1567-d['wrap'])//WRAP
            assert (previous-d['wrap'])%WRAP>0
        assert r-s<=ok['P' if k else '']
        strong.append(r-s)
    assert len(strong)==len(SIMPLE+PUBLISH)
    return dict(checked=len(rows)//4,peak=peak,ordinary=strong[:3],publish=strong[3:])


def run(tree,a,b,c,d,*z):
    rr.verify_pair(z)
    prices,nowdi,ok=graph(tree,*z)
    report={}
    for ms,pin in rr.PINS.items():
        name=str(ms)+'.json'
        raw=((a if ms<275 else b)/name).read_bytes()
        assert sha256(raw).hexdigest()==pin and raw.count(rr.PILOT.encode())==1
        assert ((c if ms<275 else d)/name).read_bytes()==raw.replace(rr.PILOT.encode(),rr.NATIVE.encode())
        trace=json.loads(raw)
        rr.check(trace)
        report[ms]=calendar(trace,prices,ok)
    print(json.dumps(dict(bounds=prices,noWDI=nowdi,regular=ok,measured=report,conditional=True,releaseProof=False),sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
