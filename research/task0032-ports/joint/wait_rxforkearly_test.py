from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkearly as e


class ForkEarly(TestCase):
    wide=[555,557,558,734,791,793]

    def test_no_predecessor(self):
        pair=([(1,-641,498)],[(2,-705,80)])
        self.assertIsNone(e.bound(0,0,pair,self.wide))
        self.assertRaises(ValueError,e.bound,-639,0,pair,self.wide)
        self.assertRaises(ValueError,e.bound,640,0,pair,self.wide)

    def test_previous_selection_strict(self):
        def price(f):
            return e.bound(-640,0,([(9,f,498)],[(10,f-64,80)]),self.wide)
        self.assertEqual(price(-641),['previous',0,0,0,905])
        self.assertEqual(price(-640),['pending',640,1,498,905])
        self.assertEqual(price(-576),['pending',576,2,578,1084])

    def test_pending_boundary(self):
        def price(age):
            return e.bound(-640,0,([(9,-age,498)],[(10,-age-64,80)]),self.wide)
        self.assertEqual(price(381),['pending',381,2,578,1279])
        self.assertEqual(price(380)[-1],1280)
        self.assertIsNone(price(0))
        self.assertIsNone(price(-1))

    def test_future_flag(self):
        def price(f):
            return e.bound(-640,0,([(9,f,498)],[(10,-645,80)]),self.wide)
        self.assertIsNone(price(872))
        self.assertEqual(price(873),['previous',0,0,0,905])

    def test_spacing_equality(self):
        with patch.object(e,'GAP',e.FRAME+e.UNTIL+e.A):
            self.assertRaises(ValueError,e.bound,-640,0,([],[]),self.wide)

    def test_byte_thirteen(self):
        t=27625717
        cal=e.rank.grid.calendar(t-2109,t+1246)
        self.assertEqual(e.rank.budget(t,0,cal,self.wide),(2,575,587))
        self.assertEqual(e.bound(t-122*640,t,cal,self.wide),['previous',0,0,0,905])

    def test_newest_flag(self):
        t=23888756
        cal=e.rank.grid.calendar(t-2109,t+1246)
        self.assertEqual(e.bound(t-11*640,t,cal,self.wide),['pending',154,2,350,1278])

    def test_observations_do_not_filter(self):
        t=27625717
        cal=e.rank.grid.calendar(t-2109,t+1246)
        n,fee,left=e.rank.budget(t,0,cal,self.wide)
        items=[[122,t,n,fee,left-145,left-231]]
        data=dict(groups=[[238,243,[],items]],anyA=1,observedA=[])
        windows=[[238,243,t-122*640,t+9*640]]
        result=e.branch(data,windows,self.wide)
        self.assertEqual(result['peak'],905)
        data['observedA']=[[243,12,t,805,183,575]]
        self.assertEqual(e.branch(data,windows,self.wide),result)
        items[0][1]+=1
        self.assertRaises(AssertionError,e.branch,data,windows,self.wide)
