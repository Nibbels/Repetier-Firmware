from hashlib import sha256
from unittest import TestCase
from joint import wait_rxforkrise as p


class Rise(TestCase):
    def test_paths(self):
        names=[]
        for packet,(slot,ks) in p.SPANS.items():
            for k in ks:
                rec=p.step(slot,k)
                names.append((rec['x'],rec['period'],rec['action']))
        self.assertEqual(names,[(8172,11178,'lead'),(8177,7682,None),(8178,7306,None),
                                (8202,12684,None),(8203,11178,'lead'),(8207,8122,'base'),
                                (8208,7682,None)])
        self.assertEqual(p.step(237,8)['kinds'],['baseOld','baseNew'])
        self.assertEqual(p.step(236,4)['kinds'],['leadOld','leadNew'])
        self.assertEqual(p.step(237,3)['kinds'],['plain'])

    def test_index(self):
        for slot,k in ((236,3),(237,10),(237,3.0),(238,4),(235,9)):
            self.assertRaises(ValueError,p.step,slot,k)
        self.assertRaises(ValueError,p.path,None,235,'plain',None,None,None)

    def test_bad_image(self):
        a=bytes(8736)
        row=dict(memory=sha256(a).hexdigest(),queue=[p.m.slot(237),2,3,1],minimum=1)
        self.assertRaises(ValueError,p.initial,row,a,258,{})
        self.assertRaises(ValueError,p.initial,row,a[:-1],258,{})
        self.assertRaises(ValueError,p.initial,row,bytes(8735)+b'x',258,{})
