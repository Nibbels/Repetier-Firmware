"""X44. Check a natural Timer0A match on the first masked W1C.

Run from research/task0032-ports with assertions as
python3 -B -m parallel.d.flag_pair SOURCE ZIP3000 ZIP1436 ZIP3002 ZIP1438 [PILOT_ELF]
"""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from parallel.d import current, first_e

PILOT = '9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
SLICE = '0f4c8d36e57b6179f88c37a23b8a5ed55f79564f376f3227f731218deeb29753'
FIRST = 0x2ee10
WAIT = 0xa3e


def witness(absolute=117625600, relative=117589292):
    phase = (absolute-relative) % 64
    ticks, remainder = divmod(relative+phase, 64)
    assert relative > 0 and not remainder
    return phase, (ticks-1) % 256, ticks % 256


def deadlines(wait):
    """From the coincident OUT through OCR, second W1C, TIMSK0 and next A."""
    assert 0 <= wait < 2**32
    ocr = 22 if wait == 0 else 42 if wait <= 254 else 45
    offset = 2 if not wait else min(wait,254)+1
    return ocr, ocr+2, ocr+5, (offset+1)*64


def verify_slice(code, pc):
    """Only allow relocation of the same four-byte SRAM field."""
    block = bytearray(code[pc-2:pc+104])
    address = int.from_bytes(block[16:18],'little')
    assert 0x200 <= address <= 0x21fc
    for start in (16,74):
        for i in range(4):
            j = start+4*i
            assert int.from_bytes(block[j:j+2],'little') == address+i
            block[j:j+2] = (WAIT+i).to_bytes(2,'little')
    assert sha256(block).hexdigest() == SLICE
    return address


def dependencies(root):
    def checked(name, digest):
        path = Path(root)/'tools'/name
        assert sha256(path.read_bytes()).hexdigest() == digest
        return runpy.run_path(str(path))
    linked = checked('avr-motion-diagnostics/linked_motion.py',
                     'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e')
    timer = checked('task0032/avr_peripherals.py',
                    '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')
    return linked['Image'], linked['CPU'], timer['NormalTimer']


def rejection_controls(timer):
    """Keep the original default. Reject a retained, non-natural match too."""
    for mode in ('reject','clear-wins','event-wins'):
        t = timer(8,64,old_equality='retain-old-match')
        if mode != 'reject':
            t.write_ocr(0,2,20)
            # Only a retained match. Distance 1 skips the second W1C.
            assert t.retained_matches == {64:2}
            assert t.ocr[0]-t.counter_at(65) == 1
        try:
            t.clear(2,64,'W1C',masked_start_order=mode)
        except AssertionError:
            assert t.events[2] == [64] and t.flags & 2
        else:
            raise AssertionError(('unexpected admission',mode))


def replay(base, timer, img, old, wait, sticky, order):
    """Execute #3000. Put B on the same edge, and overflow there for old=255."""
    origin = 64 + 16384*sticky
    clock = timer(8,64,counter=old,ocr=(old,old))
    ocr, second, arm, future = deadlines(wait)
    effects = []

    class Local(base):
        def read(self, addr):
            if addr == 0x46:
                assert self.cy == origin+1
                return clock.counter
            if addr == 0x47:
                assert self.cy == origin+2
                return clock.ocr[0]
            assert WAIT <= addr < WAIT+4
            return super().read(addr)

        def write(self, addr, value):
            assert not self.flag(7) and self.mem[0x6e] == 5
            delta = self.cy-origin
            if addr == 0x35:
                assert value == 2
                first = self.pc == FIRST+2
                clock.clear(2,self.cy,'W1C',masked_start_order=order if first else 'reject')
                assert bool(clock.flags & 2) == (first and order == 'event-wins')
                self.next_a = clock.next_flag(2)
            elif addr == 0x47:
                clock.write_ocr(0,value,self.cy)
                self.next_a = clock.due(2)
            elif addr == 0x6e:
                clock.advance(self.cy)
                assert self.next_a == clock.due(2) == origin+future
                assert not clock.flags & 2 and 2 not in clock.pending and value == 7
                super().write(addr,value)
            else:
                assert WAIT <= addr < WAIT+4
                return super().write(addr,value)
            effects.append((self.pc,delta))

    cpu = Local(img)
    cpu.mem[0x6e] = cpu.r[19] = 5
    cpu.put(WAIT,wait,4)
    cpu.cy = origin-2
    cpu.run(FIRST-2,limit=60)
    assert effects == [(FIRST+2,0),(FIRST+92,ocr),(FIRST+96,second),(FIRST+102,arm)]
    assert cpu.get(WAIT,4) == max(0,wait-254) and cpu.cy == origin+arm+5
    assert clock.flags & 4 and (old != 255 or clock.flags & 1)
    assert clock.clears[-1]['cycle'] == origin+(second if order == 'event-wins' else 0)
    assert clock.coalesced[2] == int(sticky and order == 'clear-wins')
    live = {k:v for k,v in vars(clock).items() if k not in ('clears','coalesced')}
    return live, cpu.pc, cpu.cy, cpu.sreg, cpu.sp, cpu.r, cpu.mem, cpu.next_a


def main(root, *paths):
    if not __debug__ or len(paths) not in (4,5):
        raise ValueError(__doc__)
    first_e.bind(paths[:2])
    current.bind(paths[2:4])
    for path,pc in zip(paths[:4],(FIRST,FIRST,0x2edaa,0x2edaa),strict=True):
        with ZipFile(path) as archive:
            code = archive.read(first_e.BOARD+'/build/Repetier.ino.elf')[148:]
            assert verify_slice(code,pc) == WAIT
    if len(paths) == 5:
        elf = Path(paths[4]).read_bytes()
        assert sha256(elf).hexdigest() == PILOT
        print('Pilot SRAM',hex(verify_slice(elf[148:],0x182a6)))
    image,base,timer = dependencies(root)
    rejection_controls(timer)
    img = image(paths[0],first_e.BOARD)
    assert verify_slice(img.flash,FIRST) == WAIT
    phase,old,counter = witness()
    assert (phase,old,counter) == (20,20,21)
    cases = {(x,w) for x in range(256) for w in (0,1,254,255,2**32-1)}
    cases.update((old,w) for w in range(256))
    for value,wait in sorted(cases):
        for sticky in (False,True):
            args = base,timer,img,value,wait,sticky
            assert replay(*args,'clear-wins') == replay(*args,'event-wins')
    print(len(cases)*2,'pairs, four linked slices, pilot checked:',len(paths)==5)


if __name__ == '__main__':
    main(*sys.argv[1:])
