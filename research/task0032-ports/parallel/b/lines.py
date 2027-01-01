"""Variable-flow envelope for three X44 profile families, with continuing fractional carry."""
from itertools import product
from math import floor
import sys
from . import planned as plan
from .v1_flow import factors
from .deposition import load
from .density import UNIT,AUTO,ceil,Booking,bounds
from .planned import f


def geometry(name):
    x,e,d=(10. if name=='mixed' else 9.4),0.,0
    for i in range(1 if name=='long' else 256):
        if name=='long':
            y,t=89.4,3.2
        elif name=='mixed':
            d+=200 if not i else 1 if (i-1)//32%2 else 4
            y,t=(200+d)/20,d/320
        else:
            assert name=='short'
            y,t=(i+1)/5,(i+1)/80
        y,t=f(y),f(t)
        pos=lambda x:floor(f(f(x)*f(152.38))+.5)
        n=abs(pos(y)-pos(x))
        step=f(t-e)
        w=f(f(step*3)*280)
        raw=f(f(abs(y-f(x)))*f(152.38))
        scale=f(f(65.536)*20)
        gain=max(int(f(f(w/n)*scale)),int(f(f(1/raw)*scale)))
        assert 1<raw and n>ceil(int(w*UNIT)+R,UNIT)
        yield n,w,gain,f(x),e,y,t
        x,e=y,t


NAMES=('long','short','mixed')
SIZES=((12191,289),(9174,458),(6392,491))
F=8940
R=4                # 2^-21 steps per line for updating the residual


def lower(row):
    x,t=row[-2:]
    e=row[4]
    return floor(f(f(f(t-e)*f(f(.33)*f(.30-2**-24)))*280)*UNIT)-R


def waiting(rows):
    # From a booked slot to the next booked slot or the end. Include the
    # suffix of the first line and full intervening lines without bookings.
    delays=[]
    for i,row in enumerate(rows):
        n=row[0]
        possible=max(1,lower(row)//UNIT)
        slots=ceil(n,possible)
        wanted=0
        for line in rows[i+1:]:
            wanted+=lower(line)
            if wanted>=UNIT:
                break
            slots+=line[0]
        delays.append(slots)
    return max(delays)


def planner(seed,name,rows):
    probes=set([0,len(rows)-1])
    for n in {row[0] for row in rows}:
        probes.add(max((j for j,row in enumerate(rows) if row[0]==n),key=lambda j:rows[j][1]))
    probes.add(max(range(len(rows)),key=lambda i:rows[i][2]))
    for j in sorted(probes):
        n,w,g,x,e,y,t=rows[j]
        for m,gain,carry,speed in [(.33,.30,-.5,1470),(3.,1.,.5-2**-25,29400),(1.,1.,0.,5880)]:
            c=plan.start(seed,(x,10.,.2),e,carry,0)
            factors(c,m,gain)
            a=plan.command(c,15+j,'X',y,t,speed)
            assert c.get(a+4,4)==c.get(a+60,4)==n
            assert c.get(a+58,2)<=g
            actual=c.get(a+16,4)
            assert max(0,lower(rows[j])//UNIT)<=actual<=ceil(round(w*UNIT),UNIT)
            if m==3.:
                assert c.get(a+58,2)==g
            if name=='long':
                assert c.get(a+52,2)=={1470:3733,5880:14939,29400:22857}[speed]
    return len(probes)*3


def check(img,source):
    seed=plan.seed(img,source)
    return [planner(seed,name,list(geometry(name))) for name in NAMES]


def credit(rows,I):
    # Sum in units of CPU clocks * UNIT^2.
    H,H0,c,L=1048,920,55,54
    B=(I+2)*64+220
    A=(B-c)*UNIT+B*AUTO
    run=peak=0
    values=[]
    for n,w,*_ in rows:
        assert int(w*UNIT)==w*UNIT
        word=int(w*UNIT)+R
        active=A*word-(n*H-L)*UNIT**2
        zero=(A-(n*H0-L)*UNIT)*UNIT
        x=max(active,zero)
        run=max(0,run+x)
        peak=max(peak,run)
        values.append(x)
    assert sum(values)<=0
    assert values[0] < -719*UNIT**2 and run<=719*UNIT**2
    # Compare every window of full lines, also across repetition.
    cross=0
    for i in range(len(values)):
        total=0
        for x in values[i:]+values[:i]:
            total+=x
            cross=max(total,cross)
    assert peak==cross
    # Include the partial-line geometric edge losses, the fractional carry
    # for the chosen full lines, and the one cut slot.
    # A partial suffix can still contain the last slot of the line.
    U=1+ceil(peak+2*A*UNIT+(2*H+2*c+L+F)*UNIT**2,B*UNIT**2)
    assert peak<=719*UNIT**2
    return U,ceil(peak,UNIT**2),ceil(run,UNIT**2),ceil(sum(values),UNIT**2)


def expanded(rows,factor,mode=0):
    # Independent check on realized lines. Zero E lines may also contribute
    # to clipped work. Do not start a fictitious E transaction on them.
    carry=-.5 if mode else 0
    items=[]
    for j,(n,w,g,x,e,y,t) in enumerate(rows):
        mult=factor if not mode or j%3!=1 else f(f(.33)*f(.30))
        request=f(f(f(t-e)*mult)*280)
        k=floor(request+.5)
        r=f(f(request-k)+carry)
        adjust=int(r>=.5)-int(r<-.5)
        k+=adjust
        r=f(r-adjust)
        assert -.5<=r<.5 and 0<=k<n
        assert lower((n,w,g,x,e,y,t))<=(k+r-carry)*UNIT<=int(w*UNIT)+R
        carry=r
        if not k:
            if items:
                old=items.pop()
                items.append(old._replace(gap=old.gap+920*n-54))
            continue
        indices=[i*n//k for i in range(k)]
        for a,b in zip(indices,indices[1:]+[n],strict=True):
            items.append(Booking(1,(b-a)*1048+55-54*(b==n),0,235))
    ceiling = max(t[1] for t in bounds(items,F+1103,2908))
    return len(items),ceiling


def proof():
    crossings=[waiting(list(geometry(a))+list(geometry(b))) for a,b in product(NAMES,repeat=2)]
    assert crossings==[139,1572,151,1463,1464,1463,151,1463,151]
    for name,(count,gain),gap,upper,peak in zip(
            NAMES,SIZES,(139,1463,151),(7,7,8),(0,195,719),strict=True):
        rows=list(geometry(name))
        assert sum(r[0] for r in rows)==count and max(r[2] for r in rows)==gain
        assert waiting(rows)==gap and sum(lower(row) for row in rows)>72*UNIT
        # Always use the price for I=40 even when the real I is smaller.
        result=credit(rows,40)
        assert result[:2]==(upper,peak)
        tests=[expanded(rows,factor,mode) for mode,factor in product(
            (0,1),(3.,1.,f(f(.33)*f(.30))))]
        assert all(q<=upper for _,q in tests)
        lead=ceil(gain*31250,65536)
        print(name,result,tests,'h',lead,'drain',18530+(lead-1)*6922,flush=True)


if __name__=='__main__':
    source,a,b=sys.argv[1:]
    proof()
    for path,number in [(a,3002),(b,1438)]:
        assert check(load(path,number),source)==[3,15,21]
        print(number,'39 planner calls',flush=True)
