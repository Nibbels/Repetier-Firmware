"""Cross the first gap in the recorded V1 E/Z overlap and check through N61.

Arguments are as for reloc_refill_check, with the directory from
reloc_burst.py in last position. Requires the source of C's refill.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_burst as burst
import reloc_refill_check as chk


def check(d,ref,placed):
    result=chk.reconcile(d,ref,placed,active=True)
    start=d['start']
    wire=start+640
    early=wire<burst.FIRST
    arm=next(s for s in d['samples'] if s['event']=='arm')
    assert (arm['old'],arm['new'],arm['I'],arm['pc'])==(5,7,0,0x1830c)
    assert (arm['t'],arm['e'],arm['lead'],arm['net'])==(134770381 if early else 134770299,1,2,55)
    assert arm['zstate']==[405,410,0,-4,-5] and arm['xyz'][2]==405
    assert arm['clock']==[70,36,0,1,0,1,0]
    assert (arm['q'],arm['fifo'],arm['tx'],arm['hardware'],arm['ring'])==(26,0,0,int(not early),int(early))
    # Timeline includes the complete first M105 and all following frames
    # already buffered at the point where N61 leaves the command FIFO.
    new=[(t,u) for t,u,_ in d['reads'] if t>start]
    assert len(new)==159 and len(d['packets'])==52
    assert [t for t,u in new[:7]]==[wire+640*i for i in range(7)]
    if not early:
        assert d['extruder'][0]==[134770757,1,True,50]
        assert [u for t,u in new[:2]]==[134770908,134770992]
    busy=new[1][0]<=new[0][1]
    assert busy==(burst.FIRST<=wire<=burst.LAST)
    assert new[2][0]>new[1][1]
    assert result['entry'][0]==59 and result['published'][2]==59
    x=d['samples'][-1]
    assert x['event']=='fifo' and x['n']==61 and x['fifo']==0 and x['ring']==95
    assert x['hardware']==0
    assert d['retired'][-1][11:13]==[-4,-4] and x['xyz'][2]==406
    # Reconstruct the physical byte count independently of the pre-boundary
    # UART snapshot. Exactly four STS callbacks land on these edges.
    edges = [(s['event'],s['pc'],s['t']-end) for s in d['samples']
             for end,read in new if s['t']-2 < end <= s['t'] < read
             and s['event'] in ('arm','off','fifo','motion')]
    # N58 starts well after the 77th regular controller, all 159 bytes
    # and all three planning decisions finish before tick 78.
    b = d['rows']['22']
    assert 77*391 <= len(b) < 78*391
    prior = b[77*391-1][0]
    assert prior == 133643776 and b[-1][0] == prior+4096*(len(b)-77*391)
    assert d['controllers'] == [r for r in ref['controllers'] if r[0] < start]
    assert d['temperatures'] == [r for r in ref['temperatures'] if r[0] < start]
    assert prior < d['controllers'][-1][0] < d['temperatures'][-1][0] < start
    assert start < new[-1][1] <= d['stop'] < prior+391*4096
    tx = next(s for _,s,_ in d['rows']['26'] if s>start)
    e58 = d['packets'][43][-1]
    assert tx > e58 and d['acks'][43][0] == 58
    return edges, dict(toTick=prior+391*4096-d['stop'],txAfter58=tx-e58,busy=busy,first=new[0][1]-wire,second=new[1][1]-new[1][0],
        allRx=result['rxMax'],ring=result['peakRing'],join1=result['checks'][0][0],
        join2=result['checks'][2][0],published=result['published'][0],
        stop=d['stop'],q=x['q'],x=x['xyz'][0],net=x['net'],balance=x['net']+x['e']-x['lead'])


def controls(d,ref,placed):
    arm=next(s for s in d['samples'] if s['event']=='arm')
    packet=next(r for r in d['reads'] if r[0]>=d['start']+2*640)
    guard=next(r for r in d['guards'] if r[1]==59)
    for row,k in ((d['controllers'][-1],0),(d['temperatures'][-1],0),(arm,'e'),(arm,'hardware'),(arm,'lead'),(arm['zstate'],4),
                  (packet,1),(packet,2),(guard,3),(d['retired'][-1],11)):
        row[k]^=1
        try:check(d,ref,placed)
        except (AssertionError,KeyError,ValueError):pass
        else:raise AssertionError(('accepted mutation',k))
        finally:row[k]^=1


def run(app,dump,aligned,out,count):
    img,_,pins,_=chk.pilot.site.load_image(app,dump)
    manifest=json.loads(Path(str(aligned)+'.capture.json').read_bytes())
    assert pins==manifest['image'] and pins['ELF']=='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
    assert sha256(aligned.read_bytes()).hexdigest()==manifest['profiles']['aligned']['aligned']
    assert manifest['profiles']['aligned']['aligned']=='dabff0d53ae325bb89757b5f7936e829ea8ee6ac896eea7248d1e39fa7beef2f'
    ref=json.loads(aligned.read_bytes())
    placed=chk.machine(img)
    total=sha256()
    rows=[]
    edges=[]
    for start in burst.STARTS[:count]:
        data=(out/str(start)).read_bytes()
        total.update(str(start).encode()+b'\0'+sha256(data).digest())
        d=json.loads(data)
        assert d['start']==start
        corners,row=check(d,ref,placed)
        for tag,pc,age in corners:
            edges.append((start,tag,pc,age))
            sample,=[s for s in d['samples'] if s['event']==tag and s['pc']==pc and
                     any(s['t']-t==age for t,_,_ in d['reads'])]
            sample['hardware']^=1
            try: check(d,ref,placed)
            except AssertionError: pass
            else: raise AssertionError('accepted wrong STS occupancy')
            finally: sample['hardware']^=1
        rows.append(row)
        if start==burst.FIRST-640:controls(d,ref,placed)
        if len(rows)%16==0:print('checked',len(rows),flush=True)
    accepted=[r for r in rows if r['busy']]
    assert accepted
    print(len(rows),len(accepted),total.hexdigest())
    print({k:(min(r[k] for r in accepted),max(r[k] for r in accepted)) for k in accepted[0]})
    if count==len(burst.STARTS):
        assert len(rows)==129 and len(accepted)==127
        assert sorted((event,pc,age) for _,event,pc,age in edges) == [
            (event,pc,age) for event,pc in [('fifo',0x2cc5c),('off',0x2b374)] for age in (0,1)]
        print(edges)
        print('PASS 127 starts, adjacent controls and 14 mutations, pilot only')


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    n=len(burst.STARTS) if len(sys.argv)==5 else int(sys.argv[5])
    assert 2<=n<=len(burst.STARTS)
    run(*(Path(x).resolve() for x in sys.argv[1:5]),n)
