from unittest import TestCase

from joint import wait_rxforkidle as p


class ForkIdle(TestCase):
    def setUp(self):
        self.paths={
            k:dict(full=full,head=head,minimum=slots,guard=guard,afterProbe=after)
            for k,full,head,slots,guard,after in (
                ('resume',580,195,10,128,115),('idle',635,163,10,128,115),
                ('retry',608,163,36,160,106),('retire',759,163,17,128,115))}

    def test_partial_publication(self):
        self.assertEqual(p.shape(0,0),('idle',3000,0))
        for count in range(1,4):
            self.assertEqual(p.shape(count,0),('retry',2000,0))
        for count in range(4,41):
            self.assertEqual(p.shape(count,0),('retire',32768,67232))

    def test_continuations(self):
        for count in range(3,41):
            self.assertEqual(p.shape(count,67232),('resume',32768,34463))
            self.assertEqual(p.shape(count,34463),('resume',34462,0))
        for pair in ((2,67232),(2,34463),(0,67231),(4,1),(41,0),(-1,0),(False,0)):
            self.assertRaises(ValueError,p.shape,*pair)

    def test_compare(self):
        row=p.compare(self.paths,495,249)
        self.assertEqual(row['lag'],750)
        self.assertEqual(row['periods']['retire'],[32768,9924])
        self.assertEqual(row['periods']['retry'],[2000,19178])

    def test_incomplete_or_late(self):
        self.assertRaises(ValueError,p.compare,{},495,249)
        self.paths['idle']['head']=1250
        self.assertRaises(ValueError,p.compare,self.paths,495,249)

    def test_clamp_and_long_delay(self):
        self.paths['resume']['full']+=32768-6280-128
        self.assertRaises(ValueError,p.compare,self.paths,495,249)
        self.paths['resume']['full']-=1
        self.assertEqual(p.compare(self.paths,495,249)['periods']['resume'][1],32639)
        self.paths['retry']['afterProbe']=160
        self.assertRaises(ValueError,p.compare,self.paths,495,249)

    def test_entry_changes(self):
        row=dict(firstByte=p.FIRST,queue=[0,1,1,0],z=[251,256,0,-5,-5],
                 plateau=dict(nominal=[6796,6796],level=-5),pending=0,lead=0,nextA=None,
                 neutral=True,mask=517,flags=2,top=3000,fifo=0)
        raw=bytearray(8736)
        raw[0x672:0x674]=bytes([15,15])
        raw[0x6e]=5
        for change in (dict(lead=1),dict(pending=-1),dict(flags=0),dict(mask=519),
                       dict(nextA=31147000),dict(z=[251,256,0,-4,-5]),dict(fifo=1)):
            self.assertRaises(ValueError,p.state,row|change,raw)
        for a,b in ((0x673,11),(0xa39,1),(0xa35,1),(0x4ff,1)):
            other=raw.copy()
            other[a]=b
            self.assertRaises(ValueError,p.state,row,other)
