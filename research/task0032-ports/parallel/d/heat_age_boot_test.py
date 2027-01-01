"""Check the first warm conversion and the delayed first heater stamp."""
import unittest
from parallel.d import heat_age_boot as b


class Tests(unittest.TestCase):
    def test_channels(self):
        for every_other,expected in [(False,[32,64,96,128]),(True,[63,127,191,255])]:
            first={}
            pub=[]
            channel=0
            samples=0
            for n in range(1,392):
                if every_other and n%2==0:
                    continue
                samples+=1
                if samples<32:
                    continue
                if pub:
                    first.setdefault(channel,n)
                pub.append(n)
                channel=(channel+1)%3
                samples=0
            self.assertEqual(pub[:4],expected)
            self.assertEqual(first,{1:expected[1],2:expected[2],0:expected[3]})
            self.assertGreater(first[0],64)

    def test_setup(self):
        row=b.bound(19,9,159998,90,1567,3834,1402,4281)
        self.assertEqual(row['first64'],280860)
        self.assertEqual(row['firstRenewBy'],1584067)
        self.assertEqual(row['publishedBy'],[63,127,191,255])
        for delay in range(16385):
            first=row['clear']+delay
            self.assertLessEqual(first,row['first'])
            self.assertEqual((first+390*4096)-(first+254*4096+3834+1402),551820)
        limit=row['tick']+row['firstRenewBy']
        self.assertEqual(max((limit+p)//256 for p in range(256)),12495)
        self.assertEqual(max((limit+1+p)//256 for p in range(256)),12496)

    def test_reject(self):
        with self.assertRaises(ValueError):
            b.bound(19,9,1792,90,1567,3834,1402,4281)
        with self.assertRaises(ValueError):
            b.bound(19,9,159998,90,2368,3834,1402,4281)
        with self.assertRaises(ValueError):
            b.bound(19,9,159998,90,1567,4032,1402,4281)
