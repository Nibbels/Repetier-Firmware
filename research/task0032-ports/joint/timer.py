"""X44 #2995, awake Timer1/Timer0 dispatch after the current TX.

Follow solo_auto_heat and solo_auto_reentry on the checked checkpoint.
Keep the TX origin, RX cost, visibility deadlines and the in-flight
instructions of both the old Timer1 and the foreground intact.
"""
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys

import solo_auto_build as builds
import solo_auto_frontier as frontier
import solo_auto_heat as heat
import solo_irq_preserve as raw
import solo_m400_timing as m
import solo_tx_prices as prices
from joint import timer_wait

ENTRY = 5 + 3
RESERVE = 10 - ENTRY
A, O = 233 - RESERVE, 87 - RESERVE
B = ((739,850,808,808), (584,695,653,653), (656,742,725,725))
CANDIDATES = 'aff69f404d7b69595f0be4bf3b9ed96fa15e1368c013c923cd4b7b399568690f'
BOUND = '3b70c4e31400784e592b0325e79b6b200cb5ffda28d73739fb71e098fc2b200c'
EVENTS = '1c6b28cafe7dfa0eda533e9fae3375481f184e24e49a248a1e4aa7b2c5c28c34'


def vectors(code):
    for v in (17,21,22,23,25,26):
        pc = 4*v
        assert raw.word(code,pc) & 0xfe0e == 0x940c
        assert raw.direct(code,pc) == raw.VECTORS[v]


def check_vectors(code):
    vectors(code)
    changed = bytearray(code)
    for v in (17,21,22,23,25,26):
        for p in (4*v,4*v+2):
            changed[p] ^= 2
            try:
                vectors(changed)
            except AssertionError:
                pass
            else:
                raise AssertionError(hex(p))
            changed[p] ^= 2


def dispatch(times,when):
    # The first charged Timer1 entry is included in every later
    # column, even after an early return. Leave later reserves intact.
    i,base = when
    assert len(times) == 7 and 0 <= i <= 7
    if i == 7:
        assert base == 0
        return times
    assert times[i] >= base + 160
    return times[:i] + tuple(t-RESERVE for t in times[i:])


class Proof:
    def __init__(self,caps):
        self.caps = caps

    def timelines(self,case,key,split):
        """Yield four B prices, seven costs, T1 selection, A slots and A/O prices."""
        assert case[12] == 13
        assert tuple(case[6]) == (172,173,174,239,240,861,862)
        fresh,returns = case[7]
        assert tuple(fresh) == (172,173,174,375,1188,1199,1201)
        assert returns == {4:742,5:744}
        assert tuple(case[13]) == (204,205,206,224,225,226,227)
        for branch,limit in heat.variants(case,key):
            assert tuple(branch[9]) in B
            charge = tuple(t-RESERVE for t in branch[9])
            for times,when,slots in timer_wait.timelines(branch,key,split,limit,self.caps):
                yield charge,dispatch(times,when),when,slots,A,O

    def rectangles(self,case,key,split,*,verify=False):
        result = {}
        for charge,times,when,slots,a,o in self.timelines(case,key,split):
            for region,b in zip(frontier.cost.geometry(),charge,strict=True):
                mask = region & case[3][key]
                if not mask:
                    continue
                args = times,when,b,case[1],case[2],mask,slots,a,o
                data = frontier.failures(*args)
                if verify:
                    brute = frontier.independent(*args)
                    assert frontier.dominates(data,brute) and frontier.dominates(brute,data)
                for corner,bits in data.items():
                    result[corner] = result.get(corner,0) | bits
        return result


def prepare(archive,root,observer=None):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256'] == m.ARCHIVE and build.parts['elf'] == m.ELF
    assert build.info['sha'] == m.COMMIT
    check_vectors(build.flash[:build.text_size])
    root = Path(root).resolve()
    assert sha256((root/'tools/task0033/isr-candidates.py').read_bytes()).hexdigest() == CANDIDATES
    assert sha256((root/'tools/task0034/lease_response_bound.py').read_bytes()).hexdigest() == BOUND
    assert m.solo_pair.EVENTS == EVENTS
    if observer is not None:
        path = Path(observer)/'tools/task0032-wait-events.py'
        assert sha256(path.read_bytes()).hexdigest() == EVENTS
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(hit[1],16):(len(bytes.fromhex(hit[2])),hit[3],hit[4])
           for line in build.listing.decode().splitlines() if (hit:=re.match(pattern,line))}
    assert not any(op=='sleep' for _,op,_ in ins.values())
    assert irq['cost']('reti') == 5 and irq['cost']('jmp') == 3
    assert m.solo_pair.rx_chain.ENTRY == 10 and (A,O)==(231,85)
    prices.linked(archive)
    prices.phase.lease_bound(ins,irq)
    return Proof(timer_wait.check(ins,irq,archive,build))
