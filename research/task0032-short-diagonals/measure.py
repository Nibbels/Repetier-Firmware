"""One fresh process per replay. Compare complete XY traces, ledger and timing."""
import os
import subprocess
from collections import Counter
from itertools import product
from cases import line, request

OBS='id opened changes first clocks fill error cross peak pending geometry times low high leads zeros sense net remainder'.split()
DIAG='id level interval omitted packed grid pair empty lowRate highRate dips mid plus minus net ticks x1 y1 x8 y8'.split()
ENV={k:v for k,v in os.environ.items() if not k.startswith('RFX_DIAG_')}


def measure(exe, row, mode, marker=1, reverse=False):
    data=request(marker,row,mode)
    env=dict(ENV,RFX_DIAG_REVERSE='1') if reverse else ENV
    proc=subprocess.run([exe,'trace'],input=data,text=True,capture_output=True,timeout=30,env=env)
    if proc.returncode:
        raise RuntimeError((mode, data[:140],proc.stderr))
    obs,diag=proc.stdout.splitlines()
    assert obs.startswith('obs ') and diag.startswith('diag ')
    r=dict(zip(OBS,obs.split()[1:],strict=True))
    d=dict(zip(DIAG,diag.split()[1:],strict=True))
    assert d['net']==r['net'] and int(r['id'])==int(d['id'])==marker
    result={k:(float(v) if k in ('error','cross','remainder') else int(v)) for k,v in (r|d).items()}
    assert result['interval']==result['omitted']==result['empty']==0
    assert result['plus']-result['minus']==result['net']
    assert result['level'] or not (result['minus'] or result['peak'])
    if reverse:
        print('reverse', mode, proc.stderr.strip().replace('\n',' / '))
    return result


def compare(exe,row,modes=range(8),*,reverse=False):
    results={mode:measure(exe,row,mode,reverse=reverse) for mode in modes}
    a=results[0]
    for b in results.values():
        for key in ('net','remainder','clocks','error','cross','geometry','zeros','sense','low','high'):
            assert a[key]==b[key],(key,a,b)
    return results


def spread(r,n):
    x,y=r['x'+str(n)],r['y'+str(n)]
    assert 0<x<=y
    return (y-x)/(x+y)


def show(label, results):
    for mode,r in results.items():
        print(label,mode,*(r[k] for k in ('opened','changes','ticks','peak','plus','minus','mid','net','x1','y1','x8','y8','error','cross')))


def phase(exe,ctrl,base):
    rows=list(ctrl.cases())[:220]
    assert len(rows)==220 and not any(r[5] for r in rows)
    stats=Counter()
    for i,case in enumerate(rows):
        row=(ctrl.line(i,case).split(' ',1)[1].strip(),0)
        results=compare(exe,row)
        if i in (0,4,7):
            show('phase'+str(i),results)
        a=results[0]
        assert [int(x) for x in base[i].split()[1:]]==[i]+[a[k] for k in DIAG[1:]]
        if i==4:
            assert a['ticks']==25643999 and a['minus']==2
            assert results[2]['opened']==10 and results[3]['opened']==77
            assert a['times']==results[2]['times']==results[3]['times']==results[4]['times']
        if i==7:
            assert results[7]['minus']==56 and results[7]['mid']==26
        if spread(results[4],8)>spread(a,8):
            assert results[4]['ticks']<a['ticks']
        for m,b in results.items():
            for field in ('ticks','minus','mid',1,8):
                x,y=(spread(a,field),spread(b,field)) if isinstance(field,int) else (a[field],b[field])
                stats[m,field,(y>x)-(y<x)]+=1
    assert (stats[2,'ticks',-1],stats[2,8,1],stats[2,'mid',1])==(80,80,28)
    assert (stats[4,'ticks',-1],stats[4,8,1],stats[4,'minus',1])==(80,76,10)
    for m in range(8):
        print('phase',m,'time / reverse / middle reverse / spread 1 / 8 (lower equal higher)',
              *('/'.join(str(stats[m,key,j]) for j in (-1,0,1)) for key in ('ticks','minus','mid',1,8)))


def controls(exe,ctrl):
    for sign,level,pressure in product(range(4),(0,20,28,32,40),range(4)):
        rows=compare(exe,line(sign=sign,level=level,pressure=pressure,offset=0 if sign in (1,2) else None))
        if not sign and (not pressure or level==20):
            show('line-L%d-dms%d'%(level,pressure),{k:rows[k] for k in (0,2,4,7)})
        if not pressure:
            assert rows[2]['opened']==499 and rows[4]['opened']==498
        if pressure==2:
            assert rows[0]['low']==rows[0]['high']==20480
            assert rows[0]['times']==rows[2]['times']
        if pressure==3:
            assert rows[0]['low']==0 and rows[0]['high']==2048
        if not pressure and not sign and level==20:
            assert rows[2]['ticks']==13140098 and rows[0]['ticks']==26190664
    for sign,kind,feed in product(range(4),('line','zig','turn','back','arc2','arc5','arc10','arc20','arc50','decimal'),(30,60)):
        rows=compare(exe,line(kind,sign=sign,feed=feed))
        if kind.startswith('arc') or kind=='zig':
            assert rows[2]['opened']==rows[4]['opened']==0 and rows[2]['times']==rows[0]['times']
        if kind=='arc50' and not sign and feed==60:
            assert rows[3]['opened']==22 and rows[6]['opened']==1
        if not sign and feed==60:
            show(kind,{k:rows[k] for k in (0,2,3,4,6)})
    for sign,ext in product(range(4),(True,False)):
        for feed in (0.00855,15,30,31,32,60):
            compare(exe,line(sign=sign,extrude=ext,count=37,feed=feed))
    for n,level in product((95,273,500),(0,20,28,32,40)):
        case=('exact',.05,.001,level,.375,0,0)
        row=(ctrl.line(1,case,n).split(' ',1)[1].strip(),0)
        compare(exe,row)


def prefixes(exe):
    from cases import short
    for level in (20,28):
        first={2:None,4:None}
        for n in range(1,6):
            good=compare(exe,short(n,level),reverse=(n==4 and level==28) or (n==5 and level==20))
            bend=compare(exe,short(n,level,zig=True))
            assert good[0]['geometry']==bend[0]['geometry']
            assert good[0]['times']==bend[0]['times']
            assert good[2]['opened']==n-1 and good[4]['opened']==max(0,n-2)
            assert bend[3]['opened']==n-1 and bend[2]['opened']==bend[4]['opened']==0
            assert bend[2]['times']==bend[4]['times']==bend[0]['times']
            assert good[2]['times']==bend[3]['times']
            if n==1 and level==20:
                assert good[0]['minus']==1 and good[7]['minus']==2
            for m in first:
                if n<4:
                    assert good[m]['times']==good[0]['times']
                if good[m]['minus']>good[0]['minus'] and first[m] is None:
                    first[m]=n
            show('prefix%d-L%d'%(n,level),{m:good[m] for m in (0,2,4,7)})
        assert first[2]==first[4]==(5 if level==20 else 4)
