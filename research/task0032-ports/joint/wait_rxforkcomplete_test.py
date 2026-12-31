from unittest import TestCase
from joint import wait_rxforkcomplete as c


def sample(burst):
    t=2560
    windows=[]
    rows={}
    for n in [238,*range(burst+1,274)]:
        last=burst if n==238 else n
        count=sum(c.flat.size(k) for k in range(n,last+1))
        stop=t+640*(count-1)
        windows.append([n,last,t,stop])
        c.insert(rows,n,dict(first=t,through=stop+1919,byRun=[1279,1919,1919]))
        t=stop+2560
    return windows,rows


class Complete(TestCase):
    def test_partition(self):
        for burst,nwin in ((238,36),(243,31),(244,30)):
            windows,rows=sample(burst)
            result=list(c.inventory(windows,rows,1919))
            self.assertEqual(len(result),nwin)
            self.assertEqual(sum(r[2] for r in result),760)
            self.assertEqual(result[0][2],22*(burst-237))
            self.assertEqual([r[1] for r in result[-3:]],[5700,5710,5720])

    def test_one_tick_and_bad_rank(self):
        for prices in ([1280,1919,1919],[1279,1920,1919],[1279,1919,1920],
                       [1279,1919],[True,10,20],[1,0,1]):
            self.assertRaises(ValueError,c.insert,{},238,dict(byRun=prices))

    def test_no_reset_between_packets(self):
        windows,rows=sample(243)
        self.assertRaises(ValueError,list,c.inventory(windows,rows,1920))
        self.assertRaises(ValueError,c.insert,rows,238,rows[238])
        c.insert(rows,239,rows[238])
        self.assertRaises(ValueError,list,c.inventory(windows,rows,1919))

    def test_missing_short_command(self):
        windows,rows=sample(244)
        self.assertRaises(ValueError,list,c.inventory(windows[:-1],{n:r for n,r in rows.items() if n<273},1919))
        for n in (245,271,272):
            subset=[w for w in windows if w[0]!=n]
            self.assertRaises(ValueError,list,c.inventory(subset,{k:r for k,r in rows.items() if k!=n},1919))

    def test_wrong_cut(self):
        windows,rows=sample(238)
        for override in (dict(through=0),dict(first=0),dict(count=22),dict(offset=5721)):
            self.assertRaises(ValueError,list,c.inventory(windows,rows|{273:rows[273]|override},1919))

    def test_short_clearance(self):
        r=dict(first=1000,last=14440,byRun=[646,730,814],latestSelection=15040,
               nextT=15123,returnMargin=1)
        self.assertEqual(c.before_timer(r)['through'],16359)
        for override in (dict(first=999),dict(nextT=15122,returnMargin=0),
                         dict(latestSelection=14439),dict(returnMargin=2)):
            self.assertRaises(ValueError,c.before_timer,r|override)

    def test_shared_run_across_boundary(self):
        # The last read of N238 falls after the first arrival of N239.
        trace=dict(received=[],reads=[],rows={'25':[]})
        for i in range(44):
            end=c.v.C+640*(1+i)
            start=end+{21:650,22:95}.get(i,0)
            trace['received'].append([end,i])
            trace['reads'].append([end,start+33,i])
            trace['rows']['25'].append([end,start,start+82])
        review=c.flat.tr.review
        self.assertEqual(review(trace,640,44,[683,768,1919],0)['cross'],1)
        self.assertRaises(ValueError,review,trace,640,44,[683,767,1919],0)
        trace['reads'][22][2]=23
        self.assertRaises(ValueError,review,trace,640,44,c.flat.LIMITS,0)
        del trace['reads'][22]
        self.assertRaises(ValueError,review,trace,640,44,c.flat.LIMITS,0)
