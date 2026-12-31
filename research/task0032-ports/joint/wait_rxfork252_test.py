from unittest import TestCase

from joint import wait_rxfork252 as wait


class Warmup(TestCase):
    def test_from_first_cut_and_from_each_continuation(self):
        for head,count,t,top,rest in ((237,5,31305423,34462,0),
                                     (238,5,31338192,32768,67232),
                                     (238,6,31370961,32768,34463),
                                     (239,6,31438193,32768,67232),
                                     (239,7,31470962,32768,34463),
                                     (239,8,31505425,34462,0),
                                     (240,8,31570963,32768,34463),
                                     (240,9,31605426,34462,0)):
            self.assertEqual(wait.earliest(head,count,t,top,rest)-wait.prior.END,6171)

    def test_no_credit_for_unpublished_lines(self):
        for i in range(237,241):
            self.assertRaises(ValueError,wait.earliest,i,240-i,1,34462,0)
            self.assertEqual(wait.earliest(i,241-i,1,34462,0),1+(240-i)*100001)

    def test_wrong_counter_or_half_wait(self):
        for top,rest in ((32768,0),(34462,34463),(32768,67231),(34463,0)):
            self.assertRaises(ValueError,wait.earliest,237,5,1,top,rest)
        for head,count in ((236,5),(241,5),(238,41)):
            self.assertRaises(ValueError,wait.earliest,head,count,1,34462,0)
        self.assertRaises(ValueError,wait.run,None,None)
