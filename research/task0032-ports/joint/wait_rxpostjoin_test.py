from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxpostjoin as j


class PostJoin(TestCase):
    paths={'riseOld':dict(minAfterRead=1905),'riseNew':dict(minAfterRead=1923)}

    def test_coverage(self):
        seen={q for k in range(1555,1677) for q in j.kinds(k)}
        self.assertEqual(seen,set(j.x.RISE+j.x.LOW+j.x.NEW))
        self.assertEqual(j.kinds(1556),['baseNew','baseOld','held'])
        self.assertEqual(j.kinds(1654),['fastBaseNew','fastBaseOld','fastHeld'])

    def test_gaps(self):
        row=j.separation(self.paths,1275)
        self.assertEqual(row['nearest']-row['off']-j.span.rx.GAP,202)
        self.assertEqual((row['pairedGap'],row['pairedOff']),(26178,11818))
        self.assertEqual(j.separation(self.paths,1053)['off'],5038)
        self.assertEqual(j.separation(self.paths,1251)['pulse'],1674)

    def test_strict_limits(self):
        self.assertRaises(ValueError,j.separation,self.paths|{'riseOld':dict(minAfterRead=1698)},1275)
        period=j.x.period
        with patch.object(j.x,'period',lambda k:period(k)-(202 if k==1591 else 0)):
            self.assertRaises(ValueError,j.separation,self.paths,1275)
