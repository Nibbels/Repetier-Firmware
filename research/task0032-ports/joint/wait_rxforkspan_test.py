from unittest import TestCase

from joint import wait_rxforkspan as f


class ForkSpan(TestCase):
    def setUp(self):
        self.obs=dict(before=[26240,59520],notBefore=59691,observed=[25270,51469,59830])
        t=f.edge.FIRST
        self.rows={}
        for i,(x,lead,debt,at) in enumerate(((8093,14,0,25271),(8102,13,65535,58205))):
            self.rows[t+at]=dict(irq=0,xyz=[x-1372,0,251],mask=517,lead=lead,pending=debt,
                                 nextA=None,compa=[[0,0,t+self.obs['observed'][i]]],
                                 last17=[0,0,t+at-2],nextT=t+59830)
        self.windows=[[238,238,5000,18440],[239,239,42000,55440]]
        incoming=[[f.v.C+5000+640*i,i] for i in range(22)]
        rows=[[a,a,a+82] for a,_ in incoming]
        old=[None]*4974
        self.data=dict(received=old+incoming,reads=old+[[a,a+33,b] for a,b in incoming],
                       rows={'25':old+rows})
        self.prices=[(5000,20359,[1000,1200,1400])]

    def test_persistent_debt(self):
        self.assertEqual(f.anchors(self.rows,self.obs),list(self.rows))
        self.rows[max(self.rows)]['pending']=0
        self.assertRaises(ValueError,f.anchors,self.rows,self.obs)

    def test_early_compare(self):
        self.rows[max(self.rows)]['nextT']-=140
        self.assertRaises(ValueError,f.anchors,self.rows,self.obs)

    def test_fifo_continuation(self):
        r=f.replay(self.data,self.windows,self.prices)
        self.assertEqual((r['bytes'],r['remaining'],r['through']),(4928,738,238))
        self.windows[1][2]=20359+640
        self.assertRaises(AssertionError,f.replay,self.data,self.windows,self.prices)

    def test_bad_tail(self):
        self.windows[0][3]-=1
        self.assertRaises(ValueError,f.replay,self.data,self.windows,self.prices)

    def test_bad_payload(self):
        self.data['reads'][-1][-1]^=1
        self.assertRaises(ValueError,f.replay,self.data,self.windows,self.prices)
