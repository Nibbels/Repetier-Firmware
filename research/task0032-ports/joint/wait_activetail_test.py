from itertools import product
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256
import json

from joint import wait_activetail as tail


def calendar(cost):
    """Independent sample calendars without A. S at zero, final RJMP costs two."""
    words = set()
    # Optional O and B share one time base. Give RX a separate byte clock.
    for paired,b,r in product((False,True),range(1,270),(None,1,2,20,80,85,110,220,350)):
        if paired and b<=64:
            continue
        events = {'B':b}
        if paired:
            events['O'] = b-64
        if r:
            events['R'] = r
        prices = dict(B=739 if paired else 850,O=87,R=82)
        word = ''
        t = cost+1
        while True:
            # At any slot before the RJMP, a senior service must actually win.
            winner = next((k for k,u in events.items() if u<=t),None)
            if winner is None:
                break
            word += winner
            del events[winner]
            t += prices[winner]+1
        t += 1
        if any(u<=t for u in events.values()) or (r and ('R' in events or r+640>t+84)):
            continue
        words.add(word)
    return words


class ActiveTail(TestCase):
    def test_calendar(self):
        for name,cost in (('free',0),('P',84),('timer3',111)):
            found = {w for s,w,_ in tail.candidates() if s==name and 'A' not in w}
            self.assertEqual(found,calendar(cost))
            self.assertNotIn('BRO',found)
            self.assertNotIn('ORB',found)

    def test_counts_without_ordering(self):
        # Independent absolute bound. Include even an O without B to
        # check the RX exclusion before charging the PWM chronology.
        rows = []
        for a,b,o,r in product(range(2),range(2),range(2),range(4)):
            span = 111+2+a*234+b*(740 if o else 851)+o*88+r*83
            if (not r or 1+r*640<=span+84):
                if not b:
                    self.assertEqual(r,0)
                if o<=b:
                    rows.append((a,b,1+a+b+o+r,681+span))
        for aa,bb,slots,limit in ((1,1,6,2045),(0,1,4,1728),(1,0,2,1028),(0,0,1,794)):
            subset = [(s,t) for a,b,s,t in rows if a<=aa and b<=bb]
            self.assertEqual(max(s for s,t in subset),slots)
            self.assertEqual(max(t for s,t in subset),limit)

    def test_off_by_one(self):
        for k in (1,2,3):
            self.assertEqual(tail.rx_limit(640*k-84),k-1)
            self.assertEqual(tail.rx_limit(640*k-83),k)
        for t in (True,-1,1.5):
            self.assertRaises(ValueError,tail.rx_limit,t)
        self.assertEqual(tail.last_a([('P','A',320)]),2319)
        self.assertEqual(tail.last_a([('timer3','',794)]),1723)
        self.assertEqual(tail.last_a([('timer3','',795)]),1722)

    def test_results(self):
        out = tail.check()
        self.assertFalse(out['checkedInput'])
        self.assertEqual(out['unconditionalPairReduction'],0)
        self.assertEqual(out['profiles']['neither']['byStart'],dict(P=86,free=683,timer3=794))
        self.assertEqual(out['earlierANoLateB']['firstTimer'],
                         dict(broad84=1123,recent84=1102,broad74=1113,recent74=1092))

    def test_binding(self):
        self.assertRaises(ValueError,tail.verify,b'{}')
        for tick in (8,9):
            raw = json.dumps(dict(linked=dict(before=[[2129,7,8]],suffix=[2,3,4,5,6,7,tick]))).encode()
            with patch.object(tail,'PIN',sha256(raw).hexdigest()):
                if tick==8:
                    tail.verify(raw)
                else:
                    self.assertRaises(AssertionError,tail.verify,raw)
