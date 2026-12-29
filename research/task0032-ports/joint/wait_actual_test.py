from copy import deepcopy
from unittest import TestCase

from joint import wait_actual as a


def stream(chunks):
    h = b = t = 0
    events,raw,acks = [],bytearray(),[]
    for n,data in chunks:
        pc = a.BATCH if n is not None else a.SINGLE
        events.append([t,pc,a.HEAD,(h+len(data))%64,h,b,0,0,0])
        h = (h+len(data))%64
        for v in data:
            t += 800
            events.append([t,a.WRITE,a.UDR,v,h,b,0,0,0])
            b = (b+1)%64
            raw.append(v)
        if n is not None:
            acks.append((n,t+640))
        t += 1000
    return dict(tx=raw.decode('latin1'),acknowledgements=acks),events


class Actual(TestCase):
    def test_rollover_and_serial_order(self):
        chunks = []
        for n in range(15,274):
            if n==107:
                chunks.extend((None,bytes([v])) for v in b'busy: processing\r\n')
            chunks.append((n,a.flow.ACK[n]))
        d,obs = stream(chunks)
        pub,depth,extra = a.replies(d,obs)
        self.assertEqual(extra,{107:'busy: processing\r\n'})
        self.assertEqual((len(pub),depth[99],depth[100]),(259,7,8))
        for index,col in ((0,3),(1,3),(2,5),(100,4),(160,0),(300,1)):
            altered = deepcopy(obs)
            altered[index][col] ^= 32 if col!=0 else 0x100000
            with self.assertRaises(AssertionError):
                a.replies(d,altered)
        d['acknowledgements'][0] = (15,d['acknowledgements'][0][1]+1)
        with self.assertRaises(AssertionError):
            a.replies(d,obs)

    def test_shift_overlap(self):
        data = b'abc'
        _,ev = stream([(15,data)])
        ev[1][0],ev[2][0],ev[3][0] = 100,200,740
        made,sent = a.ring(data,ev)
        self.assertEqual(sent,[(100,740),(200,1380),(740,2020)])
        self.assertEqual([x[1] for x in made],[3]*3)
        ev[3][0] -= 1
        with self.assertRaises(AssertionError):
            a.ring(data,ev)

    def test_overfull(self):
        data = b'a'*63
        _,ev = stream([(15,data)])
        self.assertEqual(a.ring(data,ev)[0][-1][1],63)
        ev.insert(1,[1,a.SINGLE,a.HEAD,0,63,0,0,0,0])
        with self.assertRaises(AssertionError):
            a.ring(data,ev)
