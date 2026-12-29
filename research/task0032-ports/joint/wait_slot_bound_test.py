"""Separate first-flag enumeration and one-tick counterexamples to timing limits."""
from unittest import TestCase

from joint import wait_slot_bound as w


def timeline(site,tx,a,prefix,tail,heater):
    # First byte end at +1. One A occurrence, arbitrarily late or absent.
    t = tx
    if site=='old':
        t += prefix+2
    elif site=='first':
        t += 1
    for _ in range(('last','first','old').index(site)):
        if t>=a:
            t += 232
            a = 1<<30
        else:
            assert t+82<641
            return (t,)
    t += int(site=="last")+tail+heater
    order = []
    for _ in range(4):
        if t>=a:
            a = 1<<30
            t += 231
        else:
            order.append(t)
            assert t+33<641+640*len(order)
            t += 82
            if t<1+640*len(order):
                return tuple(order)
        t += 2
    raise AssertionError('No gap')


class SlotBounds(TestCase):
    def test_all_orders(self):
        for tx in (61,74,78,84):
            for prefix,tail in ((137,474),(140,509)):
                row = w.bounds(tx,prefix,tail,392)
                for site in ('old','first','last'):
                    found = {timeline(site,tx,a,prefix,tail,392) for a in range(1,16385)}
                    self.assertEqual(found,set(row['orders'][site]))
                    self.assertEqual(max(v[0] for v in found)+33,row['first'][site])
                self.assertEqual(row['lastSelection']+1,row['timer'])

    def test_boundary(self):
        row = w.bounds(84,140,509,392)
        self.assertEqual(row['timer'],1388)
        self.assertEqual(row['tcnt1'],1608)
        self.assertEqual(row['agePlusCounter'],4610)
        self.assertEqual(row['lastTimer3Test'],1005)
        self.assertEqual(row['phases'],10772)
        self.assertEqual(w.early.phase_count(1389),10768)
        self.assertIn(1387,timeline('last',84,1,140,509,392))
        self.assertEqual(1252+28,1280)
        self.assertTrue(w.cases('last',84,140,509+28,392))
        self.assertRaises(AssertionError,w.cases,'last',84,140,509+29,392)
        self.assertRaises(AssertionError,timeline,'last',84,1,140,509+29,392)

    def test_other_heater_limits(self):
        for h in (501,516):
            self.assertRaises(AssertionError,w.cases,'first',84,140,509,h)
            self.assertRaises(AssertionError,w.cases,'last',84,140,509,h)
        self.assertRaises(AssertionError,w.cases,'new',84,140,509,392)
        self.assertRaises(AssertionError,w.cases,'old',85,140,509,392)

    def test_old_tx_only(self):
        for conditional,limit,count in ((False,458,14488),(True,468,14448)):
            case = w.nested(84,140,conditional=conditional)
            self.assertEqual(case['lastSelection'],limit)
            self.assertEqual(case['firstGap'],limit+82)
            self.assertEqual(case['phases'],count)
            self.assertEqual(sum(min(o,1+(o+63)%4096)>limit for o in range(1,16385)),count)
            first = case['firstSelection']
            self.assertEqual(first+231+1+(6 if conditional else 0),limit)
            self.assertLess(case['firstGap'],641)
        self.assertRaises(ValueError,w.nested,84,140,conditional=1)
        self.assertRaises(AssertionError,w.nested,84,231,conditional=True)

    def test_rx_priority(self):
        # A TX is already pending. Recheck RXC on both admissions.
        def sequence(a,*,repeat=True,enabled=True):
            pending = True
            time = 84+140
            services = []
            for slot in (1,2):
                if repeat and not pending:
                    break
                time += 6
                if a<=time:
                    services.append(('A',time))
                    a = 1<<30
                    time += 231
                elif pending and enabled:
                    services.append(('R',time))
                    pending = False
                    time += 82
                else:
                    services.append(('T',time))
                    break
                time += 1
            return services
        paths = {tuple(sequence(a)) for a in range(1,16385)}
        self.assertEqual(paths,{(('A',230),('R',468)),(('R',230),)})
        self.assertEqual(sequence(1000,repeat=False)[-1][0],'T')
        self.assertEqual(sequence(1000,enabled=False)[0][0],'T')
