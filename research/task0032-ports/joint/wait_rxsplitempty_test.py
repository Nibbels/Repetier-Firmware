from unittest import TestCase

from joint import wait_rxsplitempty as c


class Empty(TestCase):
    def trace(self,n):
        count,step,end,t,b,o,due=c.POINT[n]
        first=c.grid.TIMES[n-91]
        at=first+end+1
        point=dict(packet=n,at=at,count=count,step=step,nextT=first+t,
                   nextB=first+b,nextO=first+o,nextA=first+due if due else None)
        i=68+22*(n-15)+count
        stop=first+count*640+c.v.C
        times=[[stop-640],[stop]]
        rows={'25':[[]]*(i-1)+[[stop-640,stop-633,stop-551],[stop,stop+1,stop+83]]}
        for v,f in ((17,t),(22,b),(23,o),(21,due or 17000)):
            rows[str(v)]=[[at+c.v.C-500,at+c.v.C-1],[first+c.v.C+f,first+c.v.C+f+100]]
        return point,dict(received=[[]]*(i-1)+times,rows=rows,
                          reads=[[]]*(i-1)+[[stop-640,stop-600],[stop,stop+34]])

    def test_fifo(self):
        for n in c.POINT:
            point,data=self.trace(n)
            start,at,end=c.separate(data,point)
            self.assertLess(start,at)
            self.assertLess(at,end)
            for seq in (data['reads'],data['received'],data['rows']['25']):
                old=seq[-2][-1]
                seq[-2][-1]=at+c.v.C
                self.assertRaises(ValueError,c.separate,data,point)
                seq[-2][-1]=old

    def test_next(self):
        for n in c.POINT:
            for v in ('17','21','22','23'):
                point,data=self.trace(n)
                data['rows'][v][-1][0]=point['at']+c.v.C+1
                self.assertRaises(AssertionError,c.separate,data,point)
