"""Last visible RX, X44 #3002/#1438, including early exits. Supply SOURCE and ZIPs."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.d import rx_last as r, b_once, floor15 as f
from parallel.d.floor15 import e,b,w


def spacings(ticks,costs,heavy):
    if not 15<=ticks<=36:
        raise ValueError('unsupported lower bound')
    wait,step,direction=costs['samples']
    flag=(ticks+1)*64+1
    first=wait+flag
    later=min(step+flag,direction+41*64+1,costs['body']+first)
    if flag-b.AFTER<=heavy+2:
        raise ValueError('one-rival gate')
    return first,later


def window(proof,costs,ticks,h,older,heavy,ordinary,*,overflow=1,selected=3834):
    if not 0<h<r.WRAP-64 or older not in (0,1) or overflow not in (0,1):
        raise ValueError('unsupported demand')
    first,later=spacings(ticks,costs,heavy)
    raw,switched,fg,fragment,prefix,suffix=proof
    grid=(h+r.GRID-1)//r.GRID
    v=grid+overflow+older
    if v>=6 or not b.LOWER<=ordinary<=heavy:
        raise ValueError('third passage or invalid price')
    # Count the oldest pending B/overflow flag. If only B is executing,
    # move back to its own flag. A B carry has already paid at least
    # 4032-selected cycles. A concurrent lower service cannot run.
    paid=4032-selected
    if not 0<=paid<=ordinary-b.LOWER:
        raise ValueError('unsupported carry')
    other=6+overflow*r.OVF+older*r.RX+heavy+grid*ordinary-paid
    def returns(n):
        # Even with all rival costs, four contiguous mechanical selections
        # would require at least 6000. Test before the fourth selection.
        if 3*e.EARLY+raw[4+v]+other>=6000:
            raise ValueError('fourth mechanical entry')
        if n<=1 and 2*e.EARLY+raw[3+n]+6+n*heavy<3000:
            return 2
        return 3
    # In a pre-existing hold A is disabled. A completed regular passage
    # consumes three rivals. It can split a sequence of mechanical returns.
    active=[]
    for m in range(1+v//3):
        j=returns(v)*(m+1)
        kf=1+v+1+m+j+1
        kt=1+v
        assert max(kt,kf)<=w.LIMIT
        parts=b.split(suffix,prefix,kt,kt,m)
        end=other+m*b.GATE+parts+raw[kf]+j*e.EARLY+b.FINAL
        active.append(dict(m=m,j=j,kF=kf,kT=kt,end=end))
    cases=[]
    for carry in (0,1):
        limit=min(h,first+11*later-carry*w.A-1)
        a=1+max(0,1+(limit+carry*w.A-first)//later)
        start=other-carry*(ordinary-paid)+a*b.SERVICE
        old=1+a+1+v
        if old+1>w.LIMIT:
            raise ValueError('old fragment')
        staying=start+fragment[old+1]
        rows=[]
        for m in range(1+v//2):
            kt,kf=4+a+m+v,a+6+v-m
            j=returns(v-2*m)
            ks=a+3+v-m+j
            if max(kt,kf,ks)>w.LIMIT:
                raise ValueError('too many open instructions')
            parts=b.split(suffix,prefix,kt,old,m)
            core=start+b.GATE*m+parts
            rows.append(dict(m=m,j=j,kT=kt,kF=kf,kSwitch=ks,parts=parts,
                             regular=core+fg[kf]+b.FINAL,
                             switched=core+switched[ks]+j*e.EARLY))
        cases.append(dict(carry=carry,limit=limit,a=a,common=start,staying=staying,rows=rows,
                          bound=max(staying,*(max(u['regular'],u['switched']) for u in rows))))
    bound=max(*(u['end'] for u in active),*(c['bound'] for c in cases))
    if bound>=h or any(c['bound']>=c['limit'] for c in cases):
        raise ValueError(('selection horizon open',h,bound))
    return dict(ticks=ticks,h=h,overflow=overflow,paid=paid,grid=grid,v=v,older=older,first=first,later=later,
                active=active,cases=cases,selection=bound,reti=bound+r.RX)


def compute(proof,costs,p,o,no_wrap):
    assert sha256(json.dumps(proof).encode()).hexdigest()==e.CURVES
    assert (p,o,no_wrap)==(992,632,863)
    assert (r.OVF,r.RX,b.LOWER,e.EARLY,w.A,b.AFTER)==(87,86,111,306,262,48)
    rows={}
    for name,i,h,older,ovf,peak in (
            ('single15NoTov3',15,14325,0,1,no_wrap),
            ('pair15NoTov3NoOvf',15,14325,1,0,no_wrap),
            ('single16',16,14831,0,1,p),
            ('pair16NoOvf',16,14831,1,0,p),
            ('pair24',24,12288,1,1,p),
            ('single36',36,12288,0,1,p),
            ('pair36',36,12288,1,1,p)):
        rows[name]=window(proof,costs,i,h,older,peak,o,overflow=ovf)
    assert [row['reti'] for row in rows.values()]==[
        14387,14386,14516,14515,12366,11464,11555]
    return rows


def run(source,arduino,native):
    from unittest.mock import patch
    original = w.compose
    def inspect(advance,stats,fg,q,prices,curves):
        assert [q[i]['ownCpuBodyCycles']+w.ENTRY for i in (23,25)]==[r.OVF,r.RX]
        return original(advance,stats,fg,q,prices,curves)
    with patch.object(w,'compose',inspect):
        proof,normal=e.linked(source,arduino,native)
    one=b_once.run(source,arduino,native)
    costs=f.archives(arduino,native)
    prior=f.compute(proof,one,costs)
    assert max(prior['direct'],prior['prior'])-w.wrap.PREFIX==3834
    assert normal['sha']==one['sha']==w.current.CURRENT
    return dict(sha=normal['sha'],conditional=True,releaseProof=False,
                curvesSha256=e.CURVES,limits=compute(proof,costs,*prior['prices'],
                                                   one['bodies'][0]+w.ENTRY))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
