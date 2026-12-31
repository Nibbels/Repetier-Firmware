from unittest import TestCase
from unittest.mock import patch

from joint import solo_contour as trial


class Sender(TestCase):
    def cpu(self,name):
        with patch.object(trial.win.watch.solo_route.Route,'__init__',
                          lambda cpu,*args:setattr(cpu,'rows',{})):
            cpu=trial.Run(None,None,None,mode_name=name,ms=0)
        cpu.host=[]
        return cpu

    def test_credit_or_wire_controls_pause(self):
        for name,(x,ms) in trial.MODES.items():
            for delay in (-640,640):
                cpu=self.cpu(name)
                for i in range(len(cpu.packets)):
                    if i>=5:
                        cpu.acked.append((i+10,cpu.ready_next+delay-640))
                    prev=cpu.ready_next
                    cpu.queue(prev+delay)
                    n,begin,end=cpu.sent[-1]
                    gap=ms*16000 if n==15+trial.pause_index(name) else 0
                    self.assertEqual(begin,prev+max(0,delay)+gap)
                    self.assertEqual(end,begin+len(cpu.packets[i])*640)
                    if gap:
                        self.assertEqual(cpu.gap,begin-gap)
                self.assertEqual(cpu.next_disp[-1],len(cpu.packets)+7)
                self.assertEqual(bytes(b for _,b in cpu.host),b''.join(trial.packets(x)))
                self.assertEqual(cpu.gap is None,ms==0)

    def test_wrong_entry(self):
        cpu=self.cpu('steady')
        cpu.idx=2
        cpu.cy=trial.START
        cpu.xyz=[1432,0,257]
        with self.assertRaises(AssertionError):
            cpu.send()

    def test_no_overwrite(self):
        with self.assertRaises(ValueError):
            trial.run('steady',trial.Path(__file__),*range(6))
