from unittest import TestCase
from joint import wait_rxfork269 as p

FRONT=[368,370,372,374,376,378,380]
PATHS={'owner':dict(minimum=240,anchor=[684],afterAnchor=756,ret=[215,217,218,219,220,221],
                    old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408])}
PATHS['plain']=PATHS['owner']|dict(anchor=[572])


def sample():
    cut=dict(at=29205153,nextT=29208893,nextA=None,firstByte=29208237,through=29223596)
    row=dict(**cut,packet=269,step=8300,queue=[3496,5,27,22],reads=5656,received=5656,
             guards=[30884634,30896666],z=[-4],ticks=257,posts=[34017],pending=0,
             bed=dict(channel=1,target=0,request=0),fifo=0,irq=[],enabled=1,skip=False,sticky=0,
             active0=[],mask=517,flags=2,nextB=29205210,nextO=29213338,last22=[29201114],
             last23=[29196954])
    pulse=dict(x=8301,room=14,read=29209420,next=29211973,kind='pulse',
               inside=[240,242,244,349,406,408])
    motion=dict(**cut,first=8301,stop=8304,excluded=29224413,lag=872,period=[4568]*3,joins=[],
                steps=[dict(x=x,period=4568,kinds=['owner' if x==8301 else 'plain']) for x in range(8301,8304)],
                times={'8301':dict(flag=29208893,low=5248),'8302':dict(flag=29214141,low=5136),
                       '8303':dict(flag=29219277,low=5136)},
                booking=pulse,positive=[8301],reverse=None,level=-4,needsZTiming=False)
    return row,motion


class Fork269(TestCase):
    def test_no_later_observation(self):
        row,motion=sample()
        result=p.check(row,motion,PATHS,FRONT)
        self.assertEqual(result['byRun'],[1201,1683,1767])
        self.assertEqual(result['anchor'],dict(cap=4564,work=4090,margin=474,uart=1826))
        self.assertEqual(result['pairs'],[dict(i=7,second=1424,price=589),dict(i=8,second=784,price=589)])
        # Only the entry tick is needed.
        self.assertEqual(p.check(row|dict(later=None,curve=None),motion,PATHS,FRONT),result)
        for bad in (dict(ticks=0),dict(received=5657),dict(through=29223595),dict(irq=[17]),
                    dict(bed=dict(channel=1,target=0,request=1)),dict(posts=[34017,34213])):
            self.assertRaises(ValueError,p.check,row|bad,motion,PATHS,FRONT)
        for bad in (dict(positive=[8301,8302]),dict(excluded=row['through']),
                    dict(excluded=motion['excluded']+1),
                    dict(period=[4568,4567,4568]),dict(steps=motion['steps'][:2])):
            self.assertRaises(ValueError,p.check,row,motion|bad,PATHS,FRONT)
        motion['times']['8302']['flag']+=1
        self.assertRaises(ValueError,p.check,row,motion,PATHS,FRONT)

    def test_renewal_equality(self):
        b,o=[(1,0,339),(2,4096,339)],[(1,4032,80)]
        service=dict(compb=1410,overflow=1496)
        self.assertEqual(p.separate(4568,1229,374,(b,o),service)['margin'],1)
        self.assertRaises(ValueError,p.separate,4568,1230,374,(b,o),service)
        self.assertRaises(ValueError,p.separate,4568,756,374,(b,o),service|dict(compb=8192-4564))
        self.assertRaises(ValueError,p.separate,4568,756,374,(b+[(3,8191,339)],o),service)

    def test_fresh_selection_ties(self):
        self.assertEqual(p.split(1000,127,872,1453,PATHS,FRONT),589)
        self.assertRaises(ValueError,p.split,1000,128,872,1453,PATHS,FRONT)
        self.assertRaises(ValueError,p.split,1000,127,872,1452,PATHS,FRONT)

    def test_previous_end_is_kept_for_first_rank_only_at_or_after_tie(self):
        flags=([(1,360,270)],[(2,359,80)])
        service=dict(compb=1410,overflow=1496)
        self.assertEqual(p.flat.flags(1000,0,8,flags,service),[(1,270)])
        for k in (1,2):
            self.assertEqual(p.flat.flags(1000,k,8,flags,service),[(1,270),(2,80)])

    def test_neighbours(self):
        row,_=sample()
        before=dict(packet=268,reads=5634,through=row['at']-1)
        after=dict(packet=270,reads=5678,at=row['through']+1,firstByte=row['through']+641)
        p.edges(before,row,after)
        self.assertRaises(ValueError,p.edges,before|dict(through=row['at']),row,after)
        self.assertRaises(ValueError,p.edges,before,row,after|dict(firstByte=row['through']+640))
        self.assertRaises(ValueError,p.edges,before|dict(reads=5633),row,after)
        self.assertRaises(ValueError,p.run,None)
