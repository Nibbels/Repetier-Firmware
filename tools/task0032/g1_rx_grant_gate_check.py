#!/usr/bin/env python3
"""Reject mutations of the executable gate and E recheck bound by the collision probe.

Arguments: baseline meter directory, one-slot grant build ZIP, three-slot
grant build ZIP. Each build is also extracted under its stem.
"""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

from g1_rx_grant_collision import BOARD, gate_binding


def reject(img):
    try:
        gate_binding(img)
    except (AssertionError, ValueError, StopIteration):
        return 1
    raise AssertionError('gate mutation accepted')


def check(mod, verify, archive, width):
    img = mod.Image(archive, BOARD)
    with ZipFile(archive) as z:
        manifest = json.loads(z.read('summary.json'))
    assert not manifest['failures']
    verify(archive, BOARD, img, manifest, archive.with_suffix(''))
    start, ops = gate_binding(img)
    assert len(ops) == width + 2
    count = 0
    # Gate including CLI, then all 18 bytes of the exclusive E recheck.
    for offset in range(2 * len(ops) + 18):
        img.flash[start + offset] ^= 1
        count += reject(img)
        img.flash[start + offset] ^= 1
    for i, initial in enumerate(ops):
        pc = start + 2 * i
        img._helperAuthenticatedCode.remove(pc)
        count += reject(img)
        img._helperAuthenticatedCode.add(pc)
        img.code[pc] = (2, 'clr', ('r18',), '')
        count += reject(img)
        img.code[pc] = initial
    assert gate_binding(img) == (start, ops)
    assert count == {1: 30, 3: 38}[width]
    print(width, 'slot(s),', count, 'mutations rejected')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    meter, one, three = map(Path, sys.argv[1:])
    sys.path[:0] = [str(meter / 'tools/task0032'), str(meter / 'research/task0032-step-output')]
    from linked_timer1 import load_interpreter
    from g1_helper_profile import authenticate_image
    interpreter = load_interpreter()
    check(interpreter, authenticate_image, one, 1)
    check(interpreter, authenticate_image, three, 3)
