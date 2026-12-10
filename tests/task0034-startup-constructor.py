#!/usr/bin/env python3
"""Directed constructor proof controls; no AVR image or generated evidence."""
from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
verify = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            'tools/task0034/startup-stack.py'))['verify_constructor']


def check(rows, targets=None, end=0x240, static_end=0x245, observe_store=None):
    code = {}
    pc = 0x100
    for row in rows:
        code[pc] = row
        pc += row[0]
    return verify('synthetic', code.__getitem__, (targets or {}).__getitem__,
                  0x100, 0x200, end, static_end, 0x21ff, observe_store)


def rejected(action):
    try:
        action()
    except (AssertionError, KeyError):
        return
    raise AssertionError('invalid constructor accepted')


old = [(2,'ldi','r30, 0x00'), (2,'ldi','r31, 0x02'),
       (2,'std','Z+1, r1'), (2,'ret','')]
assert check(old) == (4,3)

new = [(2,'push','r28'), (2,'push','r29'),
       (2,'ldi','r26, 0x00'), (2,'ldi','r27, 0x02'),
       (2,'st','X+, r1'), (2,'adiw','r26, 0x02'),
       (2,'st','-X, r1'), (2,'sbiw','r26, 0x01'),
       (2,'ldi','r24, 0x06'), (2,'movw','r28, r26'),
       (2,'st','Y+, r1'), (2,'dec','r24'), (2,'brne','.-6'),
       (2,'pop','r29'), (2,'pop','r28'), (2,'ret','')]
targets = {0x118:0x114}
assert check(new,targets) == (31,5)

for index, value in ((0,(2,'ldi','r24, 0x00')), (1,(2,'push','r27')),
                     (2,(2,'ldi','r26, 0x3F')), (3,(2,'ldi','r27, 0x00')),
                     (5,(2,'adiw','r26, 0x40')), (8,(2,'ldi','r24, 0x00')),
                     (8,(2,'ldi','r25, 0x06')), (9,(2,'movw','r28, r18')),
                     (11,(2,'dec','r25')), (13,(2,'pop','r28')),
                     (14,(2,'pop','r27')), (15,(2,'reti',''))):
    bad = new[:]
    bad[index] = value
    rejected(lambda:check(bad,targets))
rejected(lambda:check(new,{0x118:0x100}))
rejected(lambda:check(new,targets,static_end=0x21fc))
rejected(lambda:check(old[:2]+[(4,'sts','0x005F, r1'),old[-1]]))
rejected(lambda:check(old[:2]+[(2,'ldi','r17, 0x00'),old[-1]]))
# Verify the store observer receives the actual ordered byte values, not
# just addresses or final memory contents. The counted loop must report
# all iterations, including the first and last byte.
writes = []
assert check(new,targets,observe_store=lambda a,v:writes.append((a,v))) == (31,5)
assert writes == [(0x200,0),(0x202,0)] + [(a,0) for a in range(0x201,0x207)]
def watched(address,value):
    if address == 0x201:
        assert value == 0
assert check(old,observe_store=watched)==(4,3)
# Nonzero followed by zero is still forbidden; both direct and indexed
# writes must be observed.
for dst,op in (('0x0201','sts'),('Z+1','std')):
    bad=old[:2]+[(2,'ldi','r24, 0x01'),(4 if op=='sts' else 2,op,dst+', r24')]+old[2:]
    rejected(lambda:check(bad,observe_store=watched))
print('Startup constructor: legacy and bounded borrowed-Y loop PASS; 16 invalid cases rejected; ordered store observer and 2 nonzero watched-state mutants PASS')
