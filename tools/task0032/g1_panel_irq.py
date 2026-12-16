#!/usr/bin/env python3
"""Run the linked PWM vector against panel contacts, including a direct stop.

Usage: python3 -B tools/task0032/g1_panel_irq.py firmware-evidence.zip
Run in the diagnostic tree with its pinned linked_motion.py interpreter.
Counts include 5 entry clocks plus the vector JMP through RETI. Frozen I/O,
heaters off, no timer wraps or concurrent IRQ. This is a path witness only.
"""
import json
import sys
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

ENGINE = Path(__file__).resolve().parents[1] / 'avr-motion-diagnostics'
assert sha256((ENGINE / 'linked_motion.py').read_bytes()).hexdigest() == 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e'
sys.path.insert(0, str(ENGINE))
from linked_motion import CPU, Image


class Trace(CPU):
    def write(self, a, v):
        if a == self.task or a == 0x48:
            assert a not in self.events
            self.events[a] = self.cy
        super().write(a, v)


def check(img, publish, state, old, contact, elapsed, task, brake=False):
    c = Trace(img)
    c.events = {}
    c.cy = 5
    c.task = img.addr('PrintLine::direct') + 64
    assert img.sizes['PrintLine::direct'] == 65
    jog = img.addr('uid') + (0x3e if img.board == 'RF1000' else 0x42)
    action = jog + 23
    assert img.sizes['uid'] == (141 if img.board == 'RF1000' else 149)
    def adc(part):
        name, = [k for k in img.symbols if 'temperatureAdc' + part + 'E.' in k]
        return img.addr(name)

    for pin in (0x23,0x2c,0x32,0x100,0x103,0x109):
        c.put(pin, 255)
    # Active-low X12.1 and X12.2, PJ2 and PJ4. Both pressed are neutral.
    c.put(0x103, 255 ^ contact)
    c.put(c.task, task)
    c.put(jog, state)
    c.put(jog+1, brake)
    c.put(action, old, 2)
    now = 5
    c.put(action+2, now-elapsed, 4)
    c.symput('(anonymous namespace)::elapsedMs', now, 4)
    c.symput('__vector_22::pwm_count_heater', 10 if publish else 204)
    c.symput('__vector_22::pwm_count_cooler', 12)
    c.put(0x48, 64)
    c.put(0x7a, 0x97)
    c.put(0x78, 512, 2)
    count, total = adc('Count'), adc('Sum')
    c.put(count, 31 if publish else 0)
    c.put(total, 31*512 if publish else 0, 2)
    c.run(22*4)
    assert c.hit['reti'] == 1 and c.flag(7) and c.get(0x48) == 128
    assert c.get(count) == (0 if publish else 1)
    assert c.get(total,2) == (0 if publish else 512)
    next_key = {0:0,4:514,16:515,20:10000}[contact]
    changed = old != next_key
    expected_stamp = now if changed else (now-elapsed) & 0xffffffff
    assert c.get(action,2) == next_key and c.get(action+2,4) == expected_stamp
    braking = brake or (changed and state == 5)
    assert c.get(jog+1) == braking
    if changed:
        state = 3 if not next_key else 4 if not old and state == 3 else 2
    assert c.get(jog) == state
    tap = old if changed and not next_key and not braking and 10 < elapsed < 250 else 0
    assert c.get(jog+2,2) == tap
    stop = {2:3,5:10,7:9}.get(task,task) if braking else task
    assert c.get(c.task) == stop and (c.task in c.events) == (stop != task)
    return dict(cycles=c.cy,stack=0x21ff-c.minsp,rearm=c.events[0x48],
                stop=c.events.get(c.task),action=next_key,state=state,task=stop,tap=tap)


def cases():
    yield 'idle', (3,0,0,251,0)
    yield 'down', (3,0,4,251,0)
    yield 'held', (5,514,4,251,7)
    for delay in (10,11,249,250,65537):
        yield 'release-'+str(delay), (4,514,0,delay,0)
    for task in range(11):
        for name, contact in [('up',0),('switch',16),('chord',20)]:
            yield f'{name}-{task}', (5,514,contact,300,task)
        yield f'brake-{task}', (3,0,0,40,task,True)


def main(path):
    with ZipFile(path) as z:
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and len(meta['targets']) == 4
        boards = {}
        for board,t in meta['targets'].items():
            for member in ('Repetier.ino.elf','Repetier.ino.hex'):
                h = t['elf_sha256'] if member.endswith('elf') else t['image_sha256'][member]
                assert sha256(z.read(board+'/build/'+member)).hexdigest() == h
            img = Image(path,board)
            boards[board] = {profile:{key:check(img,publish,*args) for key,args in cases()}
                             for profile,publish in [('accumulate',False),('publish',True)]}
    print(json.dumps(dict(tested=meta['sha'],archive=sha256(path.read_bytes()).hexdigest(),
                          boards=boards,releaseProof=False)))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main(Path(sys.argv[1]))
