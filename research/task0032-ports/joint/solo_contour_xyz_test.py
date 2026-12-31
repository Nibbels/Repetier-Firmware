from unittest import TestCase

from joint import solo_contour_xyz as xyz


def fixture(displace=0):
    """Emit exactly one leg per side. The optional error cancels on the return."""
    t=xyz.START
    p=xyz.ORIGIN.copy()
    rows=[]
    pulses=[]
    def visit(axis,target):
        nonlocal t
        while p[axis]!=target:
            sign=p[axis]<target
            p[axis]+=1 if sign else -1
            t+=2
            pulses.append([t,axis,sign,True,0,0])
        t+=1
        rows.append([t,1,*p,0,0,0,p[2],p[2],0,0,0])
    visit(1,194)
    for i,z in enumerate([256,410,563,717,870,1024,1178,1331,
                          1485,1638,1792,1946,2099,2253,2406,2560]):
        if i:
            visit(2,z)
        visit(0,1670+(displace if i==3 else 0))
        visit(1,381)
        visit(0,1432)
        visit(1,194)
    rows[-1][1]=0
    final=dict(xyz=p,xy=p[:2]*2,z=[2560,2560,0,0,0],lines=0,queued=0)
    return dict(case='steady',pulses=pulses,retired=rows,states=[final],
                checkpoints=[[217,t+10,*p,840,0],[218,t+20,*p,840,0]])


class ContourXYZ(TestCase):
    def test_exact_corners_and_fade(self):
        self.assertEqual(len(xyz.check(fixture())),64)
        mesh=list(xyz.reference(3317))
        self.assertEqual([r[3] for r in mesh],[-7]*4+[-4]*4+[-2]*4+[0]*52)
        self.assertEqual(mesh[-1],(5054,194,2560,0))

    def test_one_side_shifted_back_before_end(self):
        d=fixture(1)
        self.assertEqual(d['states'][-1]['xyz'],[1432,194,2560])
        with self.assertRaisesRegex(ValueError,'Different corner'):
            xyz.check(d)

    def test_wrong_direction_or_missing_turn(self):
        d=fixture()
        d['pulses'][90][2]=False
        with self.assertRaises(ValueError):
            xyz.check(d)
        d=fixture()
        del d['retired'][2]
        with self.assertRaisesRegex(ValueError,'retirement'):
            xyz.check(d)

    def test_correct_physical_height_masks_wrong_layer(self):
        d=fixture()
        d['retired'][6][9:]=[409,0,1,1]
        with self.assertRaisesRegex(ValueError,'Different corner'):
            xyz.check(d)

    def test_late_step_or_queued_motion(self):
        d=fixture()
        d['pulses'][-1][0]=d['checkpoints'][-2][1]+10
        with self.assertRaises(ValueError):
            xyz.check(d)
        d=fixture()
        d['states'][-1]['queued']=1
        with self.assertRaises(ValueError):
            xyz.check(d)
