from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from joint import wait_latebytes as l


class LateBytes(TestCase):
    def test_pacing_binary32(self):
        f = l.sense.f32
        for q,e in product(range(5),(30,31)):
            row = l.paced(q,e)
            for raw in (0,1,123.5,32000,249999.98,250000,250001,16000000*e):
                ticks = f(raw)
                if ticks<250000:
                    part = f(f(f(250000-ticks)*(q-2))/(q+1))
                    ticks = f(250000-part)
                interval = int(f(ticks/e))
                self.assertGreaterEqual(ticks,row['ticks'])
                self.assertGreaterEqual(interval,row['interval'])
                self.assertLessEqual(16000000//interval,row['vMax'])
            self.assertGreaterEqual(row['gap'],l.paced(4,e)['gap'])

    def test_corrected_quotient(self):
        # The AVR fast path uses parity and a low-word comparison.
        for d in range(512,65536):
            q = (32000000+d-1)//d
            extra = not q&1 and (q*d)&65535!=32000000&65535
            self.assertEqual((q>>1)-extra,16000000//d)
        for e in (30,31):
            row = l.paced(4,e)
            for denom in range(1,2*row['vMax']+1):
                self.assertGreaterEqual((32000000+denom-1)//denom,row['gap'])
            for scale in range(1024,20481):
                self.assertLessEqual(row['vMax']*1024//scale,row['vMax'])

    def test_old_tail_repeat(self):
        # Include every shrinking queue between sampling q and the
        # producer's repeat commit. A repeat needs an ordinary old tail.
        for q in range(5,40):
            for warm,old_repeat in product(range(5),range(2)):
                queue = [()] * warm+[(30,)]*(q-warm-1)+[(30,)*(old_repeat+1)]
                self.assertEqual(len(queue),q)
                self.assertTrue(queue[-1])
                self.assertGreaterEqual(queue[1:][-1][-1],30)
                for retired in range(q+1):
                    rest = queue[retired:]
                    if len(rest)>=3 and not old_repeat:
                        merged = rest[:-1]+[rest[-1]+(30,)]
                        self.assertEqual(merged[:2],rest[:2])
                        self.assertEqual(merged[-1],(30,30))
                    else:
                        merged = rest+[(30,)]
                    self.assertEqual(sum(map(sum,merged)),sum(map(sum,rest))+30)

    def test_repeat_windows(self):
        # If both moves fit a shared slot, execute the two logical X
        # ledgers in sequence with no separation. Let the last UDR
        # from the first ledger occupy the first window of the second.
        sizes = l.flow.geometry()
        pairs = [i for i in range(17,269) if sizes[i]==sizes[i-1]]
        self.assertEqual(len(pairs),12)
        for i in pairs:
            self.assertEqual(sizes[i],30)
            total = len(l.flow.ACK[i-1])+len(l.flow.ACK[i])+18
            for gap in (666,1570):
                first = [k*gap for k in range(30)]
                second = [first[-1]+k*gap for k in range(30)]
                # The first window of the second half may be lost.
                transfer = (first+second[1:])[total-1]
                end = transfer+22+(3+22)*640
                self.assertGreater(second[-1],end)
                self.assertEqual(l.credit(30,total-30+1,gap,1,22*640)['margin'],
                                 second[-1]-end)

    def test_two_answer_intervals(self):
        for i in range(17,269):
            a,c = map(len,(l.flow.ACK[i-1],l.flow.ACK[i]))
            for charged in range(19):
                for left in range(charged+1):
                    for held in (0,1):
                        before = a+left+c+(charged-left)
                        self.assertLessEqual(max(0,before-30)+held,5)
        self.assertLessEqual(1+63,1402)

    def test_absolute_timeline(self):
        # Unroll the host maximum in absolute clocks. Choose the weaker
        # branch afresh at every line and allow zero handoff time.
        for gap in (666,1570):
            previous_end = (4*22+22)*640
            previous_edge = (1402-1)*666
            self.assertEqual(previous_edge-previous_end,862666)
            for r in l.chain(gap):
                margins = []
                for key in ('low','deep'):
                    branch = r[key]
                    starts = [previous_edge+k*branch['gap'] for k in range(r['edges'])]
                    lf = starts[branch['window']-1]+22+2*640
                    begin = max(lf+640,previous_end)
                    end = begin+len(l.flow.PACKETS[r['packet']])*640
                    self.assertEqual(branch['margin'],starts[-1]-end)
                    self.assertEqual(branch['by'],next(k for k,t in enumerate(starts,1) if t>end))
                    self.assertEqual(r['cleanReads'],len(l.flow.PACKETS[r['packet']])-3)
                    margins.append((starts[-1]-end,starts[-1],end))
                _,previous_edge,previous_end = min(margins)

    def test_split_timer(self):
        for period,anchor in product((4839,5000,66946,32000000),(0,128,60999)):
            goal = period+anchor
            for top in (128,2048,32768,goal-1,goal,goal+1):
                for counter in (0,1,128,512):
                    # An older pending flag restores the entire goal.
                    elapsed = max(0,counter-anchor)
                    self.assertGreaterEqual(elapsed+(goal+1)-1-counter,period)
                    if top<goal:
                        elapsed = max(0,top+1-anchor)+counter
                        self.assertGreaterEqual(elapsed+(goal-top)-1-counter,period)
                    else:
                        self.assertGreaterEqual(top+1-anchor,period)

    def test_strict_windows(self):
        def at(w,gap):
            return l.credit(30,w,gap,1,22*640)['margin']
        self.assertEqual((at(26,5000),at(27,5000)),(3978,-1022))
        self.assertEqual((at(5,666),at(6,666)),(628,-38))
        self.assertEqual((at(28,8011),at(28,8012)),(0,2))
        # A low-fill proof that extends blindly to q=6 would fail.
        self.assertLess(at(26,l.paced(6,30)['gap']),0)
        self.assertLess(at(26,1570),0)

    def test_reports(self):
        result = l.proof()
        for key in ('general','regular'):
            r = result[key]
            self.assertEqual((r['lines'],r['latestX'],r['lowMargin']),(253,30,3978))
            self.assertEqual((r['first']['packet'],r['first']['low']['by']),(21,29))
            self.assertEqual((r['last']['packet'],r['last']['cleanReads']),(273,11))
        self.assertEqual(result['regular']['first']['low']['margin'],13012)
        self.assertEqual(result['regular']['first']['deep']['margin'],31078)

    def test_inputs(self):
        for q,e in ((10,30),(-1,30),(True,30),(0,29),(4,32),(4,31.0)):
            self.assertRaises(ValueError,l.paced,q,e)
        for args in ((30,30,666,1,640),(31,5,665,1,640),(30,26,5000,0,640),
                     (31,5,666,1,634),(31,True,666,1,640)):
            self.assertRaises(ValueError,l.credit,*args)
        with TemporaryDirectory() as root:
            path = Path(root)/'backlog.json'
            path.write_text('{}')
            self.assertRaises(ValueError,l.run,root,path)
