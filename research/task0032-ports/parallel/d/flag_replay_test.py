"""Local #3000 instructions, synthetic timer and RX prefix. No boot claim.

python3 -B -m parallel.d.flag_replay_test SOURCE ZIP3000
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

from parallel.d import flag_replay as probe
from parallel.d.flag_replay import AT, ZERO, PACKET, LINE, pair


class Scope(unittest.TestCase):
    def test_requires_collision(self):
        module = SimpleNamespace(Print=object)
        with self.assertRaisesRegex(AssertionError,'missing collision'):
            with probe.paired(module,probe.FIRST,pair.WAIT):
                pass
        self.assertIs(module.Print,object)

    def test_wrong_profile(self):
        module = SimpleNamespace(Print=object)
        with self.assertRaises(AssertionError):
            with probe.paired(module,probe.FIRST,pair.WAIT):
                class Other(module.Print):
                    mode_name = 'delayed'
                    delayed = True
                Other()
        self.assertIs(module.Print,object)


def linked(root,archive):
    assert __debug__ and sha256(archive.read_bytes()).hexdigest() == pair.first_e.PINS[0]
    pair.dependencies(root)
    sys.path[:0] = [str(root/'tools'/d) for d in ('avr-motion-diagnostics','task0032')]
    import solo_endpoint_print as endpoint
    from avr_peripherals import NormalTimer
    from linked_motion import CPU, Image
    image = Image(archive,pair.first_e.BOARD)
    assert pair.verify_slice(image.flash,pair.FIRST) == pair.WAIT
    original = endpoint.Print
    clock = NormalTimer(8,64,20,ocr=(20,64))
    clock.advance(AT-ZERO-1)

    def sample(sticky,wait):
        # Exercise real Print.read/write with only the local machine state.
        c = endpoint.Print.__new__(endpoint.Print)
        CPU.__init__(c,image)
        c.t0 = deepcopy(clock)
        if not sticky:
            c.t0.clear(2,AT-ZERO-1,'W1C')
        c.zero,c.phase,c.cy = ZERO,0,AT-2
        c.ready,c.mode,c.xyz,c.idx = True,'mesh',[17,0,320],2
        c.sender = [(0,'G28\n'),(PACKET,LINE.decode())]
        c.reads = [(PACKET+i*640,PACKET+i*640+100,b) for i,b in enumerate(LINE)]
        c.mem[0x47] = 20
        c.mem[0x6e] = c.r[19] = 5
        c.put(pair.WAIT,wait,4)
        return c

    def execute(cpu):
        CPU.run(cpu,pair.FIRST-2,limit=60)

    def strict(cpu):
        try:
            execute(cpu)
        except AssertionError as error:
            assert 'coincident same-bit event/clear' in str(error)
        else:
            raise AssertionError('missing strict rejection')

    strict(sample(False,0))
    for w in (0,1,254,255,2**32-1):
        for sticky in (False,True):
            with probe.paired(endpoint,pair.FIRST,pair.WAIT) as result:
                c = sample(sticky,w)
                execute(c)
                assert c.shadow is None and not c.t0.flags & 2 and 'clear' not in vars(c.t0)
                assert result['nextAt']-AT == pair.deadlines(w)[-1]
                late,early = result['clearFirst'],result['eventFirst']
                assert len(late['clears']) == 1+sticky and len(early['clears']) == 1
                assert early['coalescedA']-late['coalescedA'] == int(sticky)
                # Same instruction and value but a later tie must still abort.
                c.cy,c.pc = c.next_a,pair.FIRST+2
                c.mem[0x6e] = 5
                try:
                    c.write(0x35,2)
                except AssertionError as error:
                    assert 'coincident same-bit event/clear' in str(error)
                else:
                    raise AssertionError('accepted second collision')
            assert endpoint.Print is original

    def reject(edit):
        try:
            with probe.paired(endpoint,pair.FIRST,pair.WAIT):
                c = sample(False,0)
                edit(c)
                execute(c)
        except AssertionError as error:
            assert 'missing collision' not in str(error)
        else:
            raise AssertionError('accepted wrong prefix')
        assert endpoint.Print is original and 'clear' not in vars(c.t0)

    reject(lambda c:c.xyz.__setitem__(0,18))
    reject(lambda c:c.reads.pop())
    reject(lambda c:c.mem.__setitem__(0x6e,7))
    reject(lambda c:c.setflag(7,True))
    reject(lambda c:c.t0.ocr.__setitem__(0,21))
    reject(lambda c:c.sender.__setitem__(1,(PACKET+640,LINE.decode())))
    reject(lambda c:setattr(c,'zero',ZERO+1))
    strict(sample(True,1))
    print('10 convergences, 10 later strict ties, 7 rejected prefixes, strict before/after')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    linked(*map(Path,sys.argv[1:]))
