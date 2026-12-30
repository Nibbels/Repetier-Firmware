from unittest import TestCase

import networkx as nx

from joint import wait_rxnextx as x


def records():
    rows=[]
    for at in x.cut.PRIMARY[:4]:
        packet,k,first,t,*_=x.cut.CLOCKS[at]
        rows.append(dict(packet=packet,n=x.cut.TIMES[at],step=k,nextT=t,firstByte=first,
                         lead=20,pending=0,mask=517,delay=1878,energy=8522**2,reserve=8522**2,
                         completed=8522,rate=8522,horizon=159,
                         phase={77:0,78:20,79:11,80:18}[packet]))
    return rows


class NextX(TestCase):
    def test_rounding(self):
        plan=x.trajectory(records())
        self.assertEqual(plan['base'],[2089,2135,2172,2216])
        self.assertEqual(plan['joins'],[2134])
        self.assertEqual(x.segment(2133),39)
        self.assertEqual(x.segment(2134),40)
        for gain in (147,152):
            quotient,remainder=divmod(x.RATE*gain,65536)
            self.assertEqual(quotient,19)
            self.assertTrue(remainder)

    def test_initial(self):
        rows=records()
        rows[0]['lead']=19
        self.assertRaises(AssertionError,x.trajectory,rows)
        rows=records()
        rows[2]['phase']=10
        self.assertRaises(AssertionError,x.trajectory,rows)

    def test_paths(self):
        self.assertEqual(x.name(2134,0),'join')
        self.assertEqual(x.name(2135,1),'keepOld')
        self.assertEqual(x.name(2089,2),'keepNew')
        self.assertEqual(x.name(2171,255),'plain')
        self.assertRaises(ValueError,x.name,2217,0)
        self.assertRaises(ValueError,x.name,2135,256)
        self.assertRaises(ValueError,x.restrict,nx.DiGraph(),'dropOld',{})

    def test_flag_limit(self):
        paths={k:dict(anchor=[684 if k.startswith('keep') else 572]) for k in x.NAMES}
        row=records()[-1]
        lower=x.following(paths,row)['earliest']
        self.assertEqual(lower,7221557)
        row['nextT']-=lower-row['firstByte']-21*640-1919
        self.assertRaises(ValueError,x.following,paths,row)
