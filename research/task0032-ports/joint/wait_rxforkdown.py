"""X44 #2995. Slow Timer1 entries before the two stops with a 275 ms pause."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkflat as f, wait_rxforkmodes as modes, wait_rxforkmovetime as tm

m=tm.m
h=m.h
PINS={'FORKFGSPAN':f.PINS['FORKFGSPAN'],'FORKZ':f.PINS['FORKZ'],
      'FORKMODES':'2dfcb2e65dd7f16e2ce16574ee2c98201b8c006732d3a348c95fc8824a8e0d87'}
WINDOWS={244:(8132,8136),245:(8145,8148),246:(8156,8158),247:(8163,8165),
         253:(8185,8187),254:(8193,8194),255:(8197,8198)}


def graph(g,cuts,op,cost,kind):
    if kind not in ('down','minus'):
        raise ValueError('Different advance action')
    gates=m.gates('down')
    gates.update({0xe8f4:0xe8f6,0x2ca5a:0x2ca5c,0xddb8:0xddca})
    if kind=='minus':
        gates.update({0x2ee86:0x2ee88,0x2edec:0x2edee,0x2eea8:0x2eeaa,
                      0x312fe:0x31300,0x3130c:0x3130e})
    # Leave the lower denominator paths open, including the loop at 0x2cb2a.
    dag=h.r.x.unfold(h.x.view(g,gates),cuts)
    pcs={u[0] for u in dag}
    assert nx.is_directed_acyclic_graph(dag) and {0x2cb2a,0x2cb4e,0x2ca5c,0xddca,0xe802}<=pcs
    assert not pcs&{0x2ee72,0x2ee12,0x2d450,0x2d1ac,0x2d5c0,0x2ca5e,0xe8f8,0x2d972,0xe818}
    assert (0x2ee88 in pcs)==(kind=='minus')
    q=h.r.n.measure(dag,op,cost,'plain')
    return dag,q|dict(minFull=m.turn.prior.minimum(dag,op))


def transition(row,line,step,lead):
    x=step['x']
    left=line['last']-x
    energy=line['reserve']+left*m.D
    a,b=isqrt(energy),isqrt(energy-m.D)
    whole,frac=divmod(a*line['gain'],65536)
    target=whole+int(whole<lead and bool(frac))
    delta=target-lead
    if (left<=1 or (left+1)*line['de']%line['dx']<line['de'] or
            not 1024<=a+b<8192 or not 0<energy-m.D<2**24 or energy>line['vmax']**2 or not frac or
            delta!=-int(x==8193) or not m.turn.debt.deferred(row['drive'],delta)):
        raise ValueError('Unhandled interior step or E action')
    period=31999999//(a+b)+1
    assert period>3000 and not step['base'] and not step['join']
    assert step['period']==period and step['lead']==target and step['rate']==a
    assert step['energy']==energy and step['nextEnergy']==energy-m.D
    assert step['action']==('deferred' if delta else 'none')
    return dict(x=x,remaining=left,rate=b,done=a,period=period,energy=energy-m.D,
                lead=target,pending=delta,kinds=['minus' if delta else 'down'])


def shape(n,row,raw,mode,paths):
    first,stop=WINDOWS[n]
    assert len(raw)==8736 and sha256(raw).hexdigest()==row['memory']
    part=m.slot(row['n'])
    assert row['descriptorNow']==raw[part:part+65].hex()
    line=modes.slot(row,275,m.fork.job.moves())
    assert row['reserve']==line['reserve'] and row['remaining']==line['left']
    assert row['entryRate']==line['vmax'] and row['step']==first-1
    assert row['braking']==int(n!=244)
    assert row['horizon']==(0xffffffff if n==244 else (line['vmax']**2-1)//m.D+1)
    assert row['mask']==517+2*int(n==254) and (row['nextA'] is not None)==(n==254)
    assert row['z']==[251,256,0,-5,-5] and row['neutral'] and not row['pending']
    assert set(m.fork.job.heights(m.fork.job.profile(),(first-1373,stop-1373)))=={-5}
    assert row['minimum']>=3 and row['curve']=='narrow' and not row['active0']
    assert mode['kind']=='variable' and mode['chain']==([145] if n==254 else [])
    assert [s['x'] for s in mode['steps']]==list(range(first,stop))
    flag=m.cut.retire(row,raw)
    lag=872
    wall=tm.timer.service.service(max(p['full'] for p in paths.values()),14700,n==254)
    steps=[]
    times={}
    lead=row['lead']
    for src in mode['steps']:
        s=transition(row,line,src,lead)
        assert flag==src['earliest'] and flag<=row['through']
        low,high=tm.timer.interval(paths[s['kinds'][0]],s['period'],lag,wall)
        times[str(s['x'])]=dict(low=low,high=high,flag=flag)
        flag+=low
        lead=s['lead']
        steps.append(s)
    assert flag==mode['excluded']>row['through']
    assert row['energy']==steps[0]['energy']+m.D and row['rate']==steps[0]['done']
    r={k:row[k] for k in ('at','firstByte','through','nextT','nextA')}
    return r|dict(first=first,stop=stop,level=-5,booking=None,reverse=None,positive=[],
                  steps=steps,period=[s['period'] for s in steps],times=times,wall=wall,
                  lag=lag,excluded=flag,margin=flag-r['through'])


def early(off,delay,flag):
    if not 0<delay<=1251 or off+delay+145>=flag:
        raise ValueError('Earlier A may still be active')
    return flag-off-delay-145


def probes(img,raw,row,r,groups,cost):
    direction=1 if row['drive']==m.turn.DRIVE else -1
    de=int.from_bytes(raw[m.slot(row['n'])+16:m.slot(row['n'])+20],'little')
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            offset=1600*(d%2)
            cpu=h.r.n.seed(img,i,d,offset)
            cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
            cpu.put(0x6e,row['mask']&255)
            cpu.put(0x88,row['top'],2)
            if r['nextA']:
                m.charge(cpu,145)
            assert cpu.state()==(0,row['lead'],70,0,direction,0,5)
            for s in r['steps']:
                cpu.put(0x35,2*int(d%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+d)%256)
                cpu.vector(17)
                dag,q=groups[s['kinds'][0]]
                h.p.verify(cpu,dag,q,cost)
                assert cpu.cy>=q['minFull']
                pcs={pc:t for pc,t,_ in cpu.trace}
                assert (0x2cb2a in pcs)==(s['x']==8197)
                assert not cpu.samples and (0x2ee88 in pcs)==bool(s['pending'])
                assert cpu.get(0x88,2)==offset+pcs[0x2d694]+1+s['period'] and not cpu.get(0x4ff,4)
                assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==s['x']-1372
                assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
                assert cpu.mem[0x168b:0x1690]==raw[0x168b:0x1690]
                slot=m.slot(row['n'])
                expected=bytearray(raw[slot:slot+65])
                expected[60:64]=s['remaining'].to_bytes(4,'little')
                assert cpu.mem[slot:slot+65]==expected
                assert cpu.get(0x688,4)==row['primary']//2
                assert cpu.get(0x694,4)==s['remaining']*de%row['primary']
                assert cpu.get(0x792,4)==row['reserve'] and cpu.get(0x6a7,4)==row['horizon']
                assert cpu.get(0x78f)==row['braking'] and cpu.get(0x6a3,4)==s['energy']
                assert cpu.get(0x6ab,2)==s['rate'] and cpu.get(0x78c,2)==s['done']
                assert cpu.get(0x221,4)==s['period']
                assert cpu.state()==(s['pending'],s['lead'],70,0,direction,0,5)
                count+=1
    return count


def run(root,archive,sources,snapshots,traces,*inputs):
    fgs,z,profiles=f.rank.prior.load(PINS,inputs)
    assert len(PINS)==len(inputs) and z['branches']['275']['changes'][0]['packet']==264
    m.fork.anchors(sources)
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    groups={k:graph(g,cuts,op,cost,k) for k in ('down','minus')}
    paths={k:q for k,(_,q) in groups.items()}
    actual=f.v.host.actual
    data=actual.load(traces/'pause-275.json',actual.PINS[275][0])
    records={}
    for n in WINDOWS:
        row=fgs['branches']['275']['cuts'][str(n)]
        raw=(snapshots/f"275-{row['at']}").read_bytes()
        mode=profiles['branches']['275']['packets'][str(n)]
        r=shape(n,row,raw,mode,paths)
        if r['nextA']:
            r['offMargin']=early(r['nextA'],1251,r['nextT'])
        count=probes(img,raw,row,r,groups,cost)
        proof=f.packet(row,r,paths,fgs[row['curve']],22)
        measured=f.tr.review(data,r['firstByte'],22,proof['byRun'],68+22*(n-15))
        records[n]=dict(motion=r,cases=count,rx=proof,measured=measured)
    assert sum(b['cases'] for b in records.values())==180
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,packets=records,paths=paths)


if __name__=='__main__':
    print('WAIT_RXFORKDOWN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
