"""Small checks for the three forbidden entries. No artifacts required."""
import unittest

import solo_auto_uart_pause as pause


class Publication(unittest.TestCase):
    def test_orders(self):
        # Distinguish pending, active and each foreground opening.
        active = tuple(range(100,107))
        pending = tuple(range(200,207))
        for before in range(3):
            start = list(pause.BEFORE[(pause.PAUSE,pause.PAUSE-2,pause.THERMAL)[before]])
            row = tuple(start+list(range(50,57-before)))
            for returns in ({}, {4:742,5:744}):
                if before==2 and returns:
                    continue
                args = row,active,returns,pending,13
                full = set(pause.chain.walks(*args))
                after = set(pause.published(*args,before=before))
                def first_entry(seq):
                    return next((i for i,x in enumerate(seq) if x>=100),7)
                omitted = {s for s in full if before<=first_entry(s)<before+3}
                self.assertEqual(full-omitted,after)
                self.assertEqual(set(map(first_entry,omitted)),set(range(before,before+3)))
                self.assertIn(row,after)

    def test_early_return(self):
        # The second opportunity before CLI can admit an active Timer1.
        # Its return after four selections would require a longer walk.
        seq = (2,3,100,101,102,103,104)
        with self.assertRaises(AssertionError):
            list(pause.published(seq,seq,{4:742},seq,13,before=2))

    def test_unchanged_late_costs(self):
        # Keeping an upper time at the seventh slot is essential. Distinct
        # prefixes can reach the same final time by different paths.
        row = (1,3,6,8,10,11,537)
        pending = tuple(range(204,211))
        profiles = list(pause.published(row,pending,{},pending,13,before=2))
        self.assertIn((1,3,6,8,10,11,741),profiles)
        self.assertIn((1,207,208,209,210,211,212),profiles)
        self.assertIn((205,206,207,208,209,210,211),profiles)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enabled assertions required')
    unittest.main()
