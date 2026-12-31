from unittest import TestCase

from joint import wait_rxforklevel as f


class ForkLevel(TestCase):
    def setUp(self):
        self.row=dict(xyz=[5420,0,248],nextT=23148778,at=23146907,nextA=None,pending=0,mask=517)
        self.paths=dict(round=dict(anchor=[572,626]),join=dict(anchor=[572,622]))
        self.shape=dict(first=6793,stop=6798,through=23162996,nextT=23148778,
                        steps=[dict(x=k,period=2632,kinds=[f.move.name(k,0)]) for k in range(6793,6798)],
                        base=[],positive=[],joins=[6797],reverse=None)

    def test_includes_join(self):
        self.assertEqual(f.intervals(self.row,self.shape,self.paths),([],23164778,[],[]))
        self.shape['steps'].pop()
        self.assertRaises(ValueError,f.intervals,self.row,self.shape,self.paths)

    def test_coverage_tie(self):
        self.shape['through']=23164778
        self.assertRaises(ValueError,f.intervals,self.row,self.shape,self.paths)

    def test_no_other_arm(self):
        self.paths['join']['arm']=[10,20]
        self.assertRaises(ValueError,f.intervals,self.row,self.shape,self.paths)

    def test_broken_phase(self):
        self.row['nextT']+=1
        self.assertRaises(ValueError,f.intervals,self.row,self.shape,self.paths)
        self.row['nextT']-=1
        self.row['mask']=519
        self.assertRaises(ValueError,f.intervals,self.row,self.shape,self.paths)

    def test_positive_order(self):
        row=dict(self.row,xyz=[6361,0,250],at=26345994,nextT=26347053)
        kinds=lambda x:sorted({f.move.name(x,d) for d in (0,2)})
        steps=[dict(x=k,period=2632,kinds=kinds(k)) for k in range(7734,7761)]
        group={name:dict(anchor=[572,626]) for step in steps for name in step['kinds']}
        for n in ('keepOld','keepNew'):
            group[n].update(anchor=[684,746],read=[527,581],arm=[535,589])
        shape=dict(first=7734,stop=7761,through=26433396,nextT=row['nextT'],
                   steps=steps,base=[7742,7749,7757],positive=[7742,7749,7757],
                   joins=[7741],reverse=None)
        r=f.intervals(row,shape,group)
        self.assertEqual(r[:2],([[7742,26373180],[7749,26395692],[7757,26421404]],26433789))
        self.assertEqual(r[3],['keepNew','keepOld','round'])
        shape['joins'].append(7750)
        self.assertRaises(ValueError,f.intervals,row,shape,group)

    def test_no_wire_restart(self):
        self.assertRaises(ValueError,f.calculate,{},self.row,[],[238,243,23147637,23161077])
