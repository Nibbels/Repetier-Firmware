"""X44, one linked Timer0A pulse leading to each prepared heater-entry E state."""
from pathlib import Path
import json
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_pair as pair, wait_eprice as e

g,E = pair.g,e.E
ADMIT = 65  # First genuine flag at t=64, selection one CPU clock later.
CASES = ((185,225),(201,241))


def verify(old,new,events):
    """Relative times start at vector selection. The grant starts on a /64 edge."""
    assert (old,new) in CASES
    sample = old+(ADMIT+184)//64
    assert sample+36+1==new
    assert events==[(0xda80,184,sample),(0xd996,188,new),(0xd99a,190,2)],events
    grant = (213-old)*64
    return dict(old=old,sample=sample,ocr=new,selection=ADMIT-grant,
                reti=ADMIT+231-grant,nextFlag=(new+1-213)*64)


class Pulse(g.core(g.wait_train.Train)):
    def read(self,a):
        if a==0x46:
            t = ADMIT+self.cy
            self.timer.advance(t)
            assert self.timer.counter==self.timer.counter_at(t-1)==self.timer.counter_at(t+1)
            self.put(a,self.timer.counter)
            self.access.append((self.visited[-1][0],self.cy,self.timer.counter))
        return super().read(a)

    def write(self,a,v):
        assert a not in (0x44,0x45,0x46,0x48,0x6e)
        if a in (0x47,0x35):
            self.access.append((self.visited[-1][0],self.cy,v))
            if a==0x47:
                self.timer.write_ocr(0,v,ADMIT+self.cy)
            else:
                self.timer.clear(v,ADMIT+self.cy,'W1C')
                v = self.timer.flags
        super().write(a,v)

    def replay(self,device,old,new,*,direction=1):
        assert direction in (-1,1)
        port = 0x44 if direction>0 else 4
        # A-only projection. B may need a separate service before the grant.
        timer = self.timer = device(8,64,0,old,(old,))
        self.access = []
        for a,v in ((0x21,0x54),(0x22,port),(0x672,12),(0x673,12),(0x78b,1),
                    (0x47,old),(0x6e,7),(0x71,6),(E+4,70),(E+13,direction),(E+15,1)):
            self.put(a,v)
        self.put(E,2*direction,2)
        self.put(E+5,36,4)
        assert not (self.get(E+9,4) or self.get(E+16) or self.get(0x809) or self.get(0xaa2))
        assert not self.get(0x38)&6
        timer.advance(ADMIT)
        assert timer.flags==2 and timer.due(2)==64
        timer.clear(2,ADMIT,'vector')
        self.setflag(7,True)
        saved = self.context()
        self.setflag(7,False)
        self.pushreturn(g.base.RETURN)
        self.cy,self.pc = 5,e.VECTOR
        path = self.execute(g.base.RETURN)
        assert self.context()==saved and self.cy==231 and path[-2][0]==0xda16
        assert self.edges==[('E0',1,115),('E0',0,146)] and self.get(0x22)==port
        assert self.get(E,2,True)==self.get(E+13,1,True)==direction and self.get(E+15)==1
        assert self.get(E+4)==70 and self.get(E+5,4)==36 and self.get(E+9,4)==0 and self.get(0x6e)==7
        row = verify(old,new,self.access)
        # Only the clock advances in this gap. No foreground history is inferred.
        grant = ADMIT-row['selection']
        assert ADMIT+self.cy<grant
        timer.advance(grant)
        assert timer.counter==213 and not timer.flags and timer.ocr==[self.get(0x47)]==[new]
        assert timer.due(2)-grant==row['nextFlag']
        return path,row


def evaluate(root,inputs):
    if not __debug__:
        raise ValueError('Run with assertions')
    timer = Path(root)/'tools/task0032/avr_peripherals.py'
    g.base.verify(timer,g.wait_window.c.TIMER)
    device = runpy.run_path(str(timer))['NormalTimer']
    _,img,ins,irq,edge = inputs
    assert img.find('__vector_21')==0xd8cc and img.addr('Printer::extrusionOutput')==E
    rows = []
    for args in CASES:
        path,row = Pulse(img).replay(device,*args)
        for (p,t),(q,u) in zip(path,path[1:]):
            assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
        rows.append(row)
    return dict(rows=rows,conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


def check(root,archive,*others,jobs=4):
    if not others:
        return evaluate(root,g.tx.inputs(root,archive))
    rows = pair.collect(root,archive,*others,jobs=jobs,evaluate=evaluate)
    result,pcs = rows[0]
    assert len(rows)==4 and all(row==rows[0] for row in rows)
    assert {e.VECTOR,0xd8cc,0xda44,0xda52,0xda80,0xd996,0xd99a,0xda16}.issubset(pcs)
    return result|dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs))


if __name__=='__main__':
    if len(sys.argv) not in (3,6):
        raise SystemExit('wait_eprev.py SOURCE 2995.zip [1431.zip 3000.zip 1436.zip]')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
