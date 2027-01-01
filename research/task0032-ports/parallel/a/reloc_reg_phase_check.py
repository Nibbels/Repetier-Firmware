"""Audit all 640 R0..R0+639 sender starts and compare both X44 builds.
Arguments: objdump, old A/N, final A/N, phase A/N directories,
C's original A directory, C's pair audit. Use --prefix for diagnostics
only while running (explicit subset of paired completed cases).
"""
from bisect import bisect_right
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from parallel.c import current_capture as cap,current_check as cc
import reloc_reg_head as head
import reloc_reg_stream as stream
import reloc_reg_queue as reg
from joint import solo_host_frames as frames

R0=head.R0
FIRST_B=10329600
FIRST_O=52672
PERIOD=640
C_PIN='8e8ead9400fe263090315830328635e57677c46e4f02e2e0513d6ae7af714dbf'


def rx_frame():
    width,packets=frames.make('buffer')
    assert width==5 and len(packets[43])==7
    payload=b''.join(packets[43:48])
    assert len(payload)==83
    return payload


def state(s,event,pc):
    assert (s['event'],s['pc'])==(event,pc)
    assert s['irq']==[] and s['ctrl']==0x98
    assert not any(s[k] for k in ('tx','lines','loss'))
    assert s['timsk0']==5 and s['motion']==2
    assert s['xyz'][:2]==[5054,194] and 666<=s['xyz'][2]<715
    assert bytes.fromhex(s['e'])[:4]==bytes(4) and s['net']==159
    assert s['n']==57 and s['udrEnd']<R0
    assert s['adc']==1026


def verify(d,phase,anchor,payload):
    s=R0+phase
    assert d['start']==s and d['releaseProof'] is False
    a=d['anchor'];end=d['stop'];t=end['t']
    assert a==anchor and len(d['heaters'])==2
    state(a,'regulator',reg.R)
    state(end,'watchdog',reg.WATCH)
    for h in d['heaters']:
        state(h,'heater',0x2bcb0)
    assert R0<d['heaters'][0]['t']<d['heaters'][1]['t']<t<R0+120000
    for z,b in zip([a,*d['heaters']], [*d['heaters'],end]):
        assert z['xyz'][2]<=b['xyz'][2]
    wire=[[s+PERIOD*i,v] for i,v in enumerate(payload,1)]
    count=bisect_right([v[0] for v in wire],t)
    assert count<len(wire) and count==len(d['received'])
    assert d['received']==wire[:count] and d['next']==wire[count]
    reads=d['reads'];pending=d['pending']
    assert [[a,c] for a,b,c in reads]+pending==d['received']
    assert end['fifo']==pending and len(pending)<=2
    for r in pending:assert 0<=t-r[0]<1280
    assert end['rx']==bytes(c for a,b,c in reads).hex()
    rows=d['rows']
    assert set(rows)=={'17','21','22','23','25','26'} and not rows['21'] and not rows['26']
    assert rows['17'] and rows['22'] and rows['23']
    for k in ('17','23','25'):
        assert all(len(v)==3 and R0<=v[0]<=v[1]<v[2]<=t for v in rows[k])
        assert all(p[-1]<=q[1] and p[0]<q[0] for p,q in zip(rows[k],rows[k][1:]))
    assert len(rows['25'])==len(reads)
    # A pending tail is not part of a previous completed group.
    if pending and rows['25']:assert rows['25'][-1][-1]<pending[0][0]
    # Model strict age bound and RX masked interval, not merely ring count.
    for (a,b,c),(f,u,v) in zip(reads,rows['25'],strict=True):
        assert a==f and u+33==b and v-u==82 and 0<b-a<1280
    # Compare exact regular B/O flag calendars, including first
    # following targets at the watchdog instruction. The preserved
    # prefix supplies the Timer3 epoch; ADC does not publish here.
    prices=[]
    for k,period,first in (('22',4096,FIRST_B),('23',16384,FIRST_O)):
        due=d['anchor']['b' if k=='22' else 'o']
        actual=rows[k]
        assert [v[0] for v in actual]==list(range(due,due+period*len(actual),period))
        assert (due-first)%period==0
        assert end['b' if k=='22' else 'o']==due+len(actual)*period>t
        for f,u,*mid,v in actual:
            assert R0<=f<=u<v<=t and u+5-f<period
            n=(f-first)//period+1
            if k=='22':
                assert len(mid)==1 and u<mid[0]<v<f+2816
                assert mid[0]-f<4032 and n%32!=0
            else:
                assert not mid
            c=stream.stream.timer_cost(int(k),n,False)
            assert v-u<=c
            prices.append((int(k),n,f,u,v,c))
    # No nested non-Timer1 vectors. Verify all closed rows, including
    # RX, independently of their selection counts.
    busy=sorted((r[1],r[-1]) for k in ('22','23','25') for r in rows[k])
    assert all(v<=s for (_,v),(s,_) in zip(busy,busy[1:]))
    assert rows['17'][0][0]==d['anchor']['timer']
    assert end['timer']>t
    # All actual complete groups including the final one; last
    # horizon may exceed WDR, so no extrapolation there.
    i=0;worst_gap=0;worst_bound=0;pairs=0;bounded=0;cut=0
    while i<len(reads):
        x,u,v=rows['25'][i];j=i+1
        while j<len(reads) and rows['25'][j][0]<=v:
            v=rows['25'][j][-1];j+=1
        assert j-i<=2 and v-x<1280
        pairs+=j-i-1
        worst_gap=max(worst_gap,v-x)
        if x+1280>=t:
            cut+=1;i=j;continue
        hits=[(k,n,f-x,u-x,vv-x,c,vv-u)
              for k,n,f,u,vv,c in prices if x<vv and f<x+1280]
        u=v-x-82*(j-i)-sum(min(e,v-x)-max(s,0) for k,n,f,s,e,c,z in hits if s<v-x)
        assert u>=0 and len({r[0] for r in hits})==len(hits)
        gross,bound,marker=stream.price(u,hits)
        assert v-x<=bound<1280,(phase,x,v-x,bound,hits)
        if marker is not None and len(marker)==4:assert j-i==1 and rows['25'][i][1]-x<=u
        bounded+=1
        worst_bound=max(worst_bound,bound)
        i=j
    assert bounded+cut==len(reads)-pairs
    return (len(reads),len(pending),pairs,max(b-a for a,b,c in reads),worst_gap,
            worst_bound,bounded,cut,d['heaters'][0]['t']-R0,d['heaters'][1]['t']-R0,
            t-R0,max(u+5-f for f,u,v in rows['23']))


def controls(d,a,p):
    def cases():
        q=deepcopy(d);q['start']+=1;yield q
        q=deepcopy(d);q['received'].pop(0);yield q
        q=deepcopy(d);q['reads'][0][1]+=1280;yield q
        q=deepcopy(d);q['rows']['25'][0][2]+=1;yield q
        q=deepcopy(d);q['stop']['xyz'][0]+=1;yield q
        q=deepcopy(d);q['heaters'][0]['ctrl']=0xb8;yield q
        q=deepcopy(d);q['rows']['22'][0][0]+=1;yield q
        q=deepcopy(d);q['stop']['rx']='00'+q['stop']['rx'][2:];yield q
    for k,q in enumerate(cases()):
        try:verify(q,d['start']-R0,a,p)
        except AssertionError:pass
        else:raise AssertionError(('accepted mutation',k))


def run(dump,oa,on,fa,fn,pa,pn,cdir,audit,prefix=False):
    assert sha256(Path(cap.__file__).read_bytes()).hexdigest()==C_PIN
    stream.bind_pair((oa,on),(fa,fn))
    assert cc.verify_map(dump,oa,oa,pa)==cc.verify_map(dump,oa,on,pn)
    raw=audit.read_bytes()
    assert sha256(raw).hexdigest()==head.AUDIT
    entry=next(v for v in map(json.loads,raw.splitlines()) if v['start']==R0)
    original=(cdir/str(R0)).read_bytes()
    assert sha256(original).hexdigest()==entry['sha256']
    d=json.loads(original)
    anchor,=[v for v in d['samples'] if v['t']==R0 and v['event']=='regulator']
    payload=rx_frame()
    aa={int(x.name) for x in pa.iterdir() if x.name.isdigit()}
    nn={int(x.name) for x in pn.iterdir() if x.name.isdigit()}
    expected=set(range(R0,R0+640))
    assert aa<=expected and nn<=expected
    if not prefix:assert aa==nn==expected
    starts=sorted(aa&nn)
    assert starts
    result=[];h=sha256()
    for s in starts:
        ar=(pa/str(s)).read_bytes();nr=(pn/str(s)).read_bytes()
        assert ar==nr,s
        row=json.loads(ar);h.update(ar)
        values=verify(row,s-R0,anchor,payload)
        if s==R0:
            end=row['stop']['t']
            assert row['heaters']==[v for v in d['samples'] if R0<v['t']<end and v['event']=='heater']
            assert row['reads']==[v for v in d['reads'] if R0<=v[0] and v[1]<end]
            for k,rs in row['rows'].items():
                assert rs==[v for v in d['rows'][k] if R0-20<=v[1]<end]
            controls(row,anchor,payload)
        result.append((s-R0,*values))
    cols=list(zip(*result))
    print('paired',len(result),'range',cols[0][0],cols[0][-1],'sha256',h.hexdigest(),'prefix',prefix)
    for i,name in enumerate(('read','pending','pairs','UDR-age','gap','bound','bounded','cut','H1','H2','W','O-ack'),1):
        col=cols[i]
        print(name,'min',min(col),'max',max(col),'at max',cols[0][col.index(max(col))],
              'sum',sum(col) if name in ('read','pending','pairs','bounded','cut') else '-')
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (10,11):raise SystemExit(__doc__)
    assert len(sys.argv)==10 or sys.argv[-1]=='--prefix'
    run(*map(Path,sys.argv[1:10]),prefix=len(sys.argv)==11)
