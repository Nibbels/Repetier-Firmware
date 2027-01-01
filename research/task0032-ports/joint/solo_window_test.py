from unittest import TestCase
from joint import solo_window_check as audit


def schedule(name):
    """Slow, deterministic service with two idle messages before the restart."""
    trial=object.__new__(audit.run.Trial)
    trial.configure_link(name)
    trial.sent,trial.host,trial.acked=[],[],[]
    trial.ready_next=0
    trial.queue(10000)
    for n in range(15,233):
        if n==(48 if name=='gap' else 54):
            first=trial.acked[-1][1]+16000000
            trial.waits=[first,first+16000000]
            at=trial.waits[-1]+640
            if name=='gap':
                trial.emit(b''.join(trial.packets[39:45]),at)
                trial.discarded_window=[at,trial.ready_next]
                ok=at+30000
                trial.emit(bytes(64),ok+272000)
                trial.burst(trial.ready_next,48)
                trial.resync=[ok,ok+272000,trial.ready_next]
            else:
                trial.burst(at,59)
        at=trial.sent[n-15][2]+100000
        trial.acked.append([n,at])
        trial.queue(at+640)
    d=dict(focus=name,packets=list(map(list,trial.sent)),acks=trial.acked,
           rejected=trial.discarded_window,resync=trial.resync,waits=trial.waits)
    return d,list(map(list,trial.host))


class LostWindow(TestCase):
    def test_complete_order(self):
        for name,size in [('ack',3980),('gap',4142)]:
            d,wire=schedule(name)
            self.assertEqual(len(wire),size)
            self.assertEqual(audit.expand(d,0),wire)

    def test_credit_after_wait(self):
        for name in ('ack','gap'):
            for n in (48,49,53,54,59,60):
                with self.subTest(name=name,n=n):
                    d,_=schedule(name)
                    d['packets'][n-15][1]-=640
                    self.assertRaises(AssertionError,audit.expand,d,0)

    def test_broken_sync(self):
        for field,index in [('resync',0),('resync',1),('resync',2),('rejected',1),('waits',1)]:
            d,_=schedule('gap')
            d[field][index]+=640
            self.assertRaises(AssertionError,audit.expand,d,0)
