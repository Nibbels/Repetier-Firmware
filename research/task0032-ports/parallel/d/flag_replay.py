"""One unshifted periodic_crossing input. No firmware or model changes.

Run from research/task0032-ports with parallel/a at bdf566d7.
  ... -m parallel.d.flag_replay FW2992 ZIP2992 NATIVE1436 OBJDUMP ZIP3000 PILOT NEW_JSON
  ... -m parallel.d.flag_replay --check JSON
"""
from contextlib import contextmanager
from copy import deepcopy
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from parallel.d import flag_pair as pair

AT, ZERO, FIRST, PACKET = 117625600, 36308, 0x182a6, 114637764
LINE = (b'M104 S210\nG1 Z0.25 F300\nG1 X1 E0.125 F1200\nG1 Z1.75 F300\n'
        b'G1 X2 E0.25 F1200\nM400\n')
A = Path(__file__).resolve().parents[1]/'a'


def guard(cpu):
    clock = cpu.t0
    assert (cpu.cy,cpu.zero,cpu.phase) == (AT,ZERO,0)
    assert (clock.initial,clock.phase,clock.prescale,clock.modulus) == (0,20,64,256)
    assert clock.old_equality == 'reject' and not clock.retained_matches
    assert cpu.mem[0x47] == clock.ocr[0] == 20
    assert cpu.r[1] == 0 and cpu.r[19] == cpu.mem[0x6e] == 5 and not cpu.flag(7)
    assert cpu.idx == 2 and tuple(cpu.xyz) == (17,0,320)
    assert cpu.sender[1] == (PACKET,LINE.decode())
    assert [(t,b) for t,_,b in cpu.reads[-len(LINE):]] == [
        (PACKET+640*i,b) for i,b in enumerate(LINE)]
    clock.advance(AT-ZERO)
    assert clock.events[2][-1] == AT-ZERO and clock.counter == 21


def live(clock):
    return {k:v for k,v in vars(clock).items() if k not in ('clears','coalesced')}


def audit(r,first):
    assert (r['at'],r['pc']) == (AT,first)
    span = pair.deadlines(r['wait'])
    assert tuple(r[k]-AT for k in ('ocrAt','secondAt','enableAt','nextAt')) == span
    assert r['newOcr'] == (20+span[-1]//64)%256
    clear,event = r['clearFirst'],r['eventFirst']
    stamp = AT-ZERO
    previous = r['previous']
    assert 0 < previous <= stamp
    def row(t,start):
        return dict(bit=2,firstPending=start,cycle=t,reason='W1C')
    first_row = [row(stamp,previous)]
    assert event['clears'] == first_row
    assert clear['clears'] == (first_row if previous < stamp else []) + [
        row(r['secondAt']-ZERO,stamp)]
    assert event['coalescedA']-clear['coalescedA'] == int(previous < stamp)


@contextmanager
def paired(module, first, field):
    """Scope the additional branch to the one Print class used by A.run."""
    if not __debug__:
        raise ValueError('Assertions required')
    assert first in (FIRST,pair.FIRST)
    result = {}

    class Print(module.Print):
        shadow = None

        def __init__(self,*args):
            super().__init__(*args)
            # Keep A's successful-cut checks. Use its unshifted sender.
            assert self.mode_name == 'early' and not self.delayed
            self.mode_name = 'rejected'

        def boundary(self,pc):
            action = super().boundary(pc)
            if self.shadow is not None:
                assert not action and not self.flag(7) and self.mem[0x6e] == 5
            return action

        def read(self,a):
            if self.shadow is not None:
                assert a in (0x46,0x47) or field <= a < field+4
                if a < 0x200:
                    assert self.cy-AT == a-0x45
            return super().read(a)

        def write(self,a,v):
            if self.cy == AT and self.pc == first+2 and (a,v) == (0x35,2):
                assert not result and self.shadow is None
                guard(self)
                assert self.img.addr('Printer::extrusionOutput')+9 == field
                t = self.t0
                self.shadow = deepcopy(t)
                self.history = len(t.clears)
                self.wait = self.get(field,4)
                result.update(at=AT,pc=first,previous=t.pending[2],wait=self.wait)
                # Scope the one alternative to this exact Print.write call.
                with patch.object(t,'clear',partial(t.clear,masked_start_order='clear-wins')):
                    super().write(a,v)
                self.shadow.clear(2,AT-ZERO,'W1C',masked_start_order='event-wins')
                assert not t.flags & 2 and self.shadow.pending[2] == AT-ZERO
                return
            s = self.shadow
            if s is None:
                return super().write(a,v)
            assert not self.flag(7) and self.mem[0x6e] == 5
            if field <= a < field+4:
                return super().write(a,v)
            t = self.t0
            ocr,second,enable,due = pair.deadlines(self.wait)
            super().write(a,v)
            if a == 0x47:
                assert (self.pc,self.cy) == (first+92,AT+ocr) and 'ocrAt' not in result
                assert v == (21+due//64-1)%256
                s.write_ocr(0,v,self.cy-ZERO)
                result.update(ocrAt=self.cy,newOcr=v)
            elif a == 0x35:
                assert (self.pc,self.cy,v) == (first+96,AT+second,2) and 'ocrAt' in result
                s.clear(2,self.cy-ZERO,'W1C')
                assert live(t) == live(s) and not t.flags & 2 and 2 not in t.pending
                assert self.next_a == ZERO+s.due(2) == AT+due
                for name,timer in (('clearFirst',s),('eventFirst',t)):
                    result[name] = dict(clears=timer.clears[self.history:],
                                        coalescedA=timer.coalesced[2])
                result.update(secondAt=self.cy,nextAt=self.next_a)
            else:
                assert a == 0x6e and 'secondAt' in result
                assert (self.pc,self.cy,v) == (first+102,AT+enable,7)
                assert self.get(field,4) == max(0,self.wait-254)
                assert self.next_a == AT+due and self.mem[a] == 7
                self.shadow = None
                result.update(enableAt=self.cy)
                print('FLAG_PAIR',result,flush=True)

    with patch.object(module,'Print',Print):
        yield result
    assert 'enableAt' in result, 'missing collision or release'
    audit(result,first)


def replay(source,previous,native,objdump,control,app,out):
    assert not out.exists()
    elf = (app/'build/Repetier.ino.elf').read_bytes()
    assert sha256(elf).hexdigest() == pair.PILOT
    field = pair.verify_slice(elf[148:],FIRST)
    assert sha256((A/'periodic_crossing.py').read_bytes()).hexdigest() == (
        '3639c8d3a5a0aa4f6e8ad5da68a16221b5495f158f149bfbd3ba989f1a3884e1')
    sys.path.insert(0,str(A))
    import periodic_crossing as run
    assert Path(run.__file__).resolve() == A/'periodic_crossing.py'
    assert run.PILOT == pair.PILOT and run.PREP[1] == LINE
    for module,pin in (
        ('solo_endpoint_print','a254adb81ca77ddea3e66f7ab972d679f3eec781f6dbbc036842b84c25b05c12'),
        ('avr_peripherals','1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')):
        assert sha256(Path(sys.modules[module].__file__).read_bytes()).hexdigest() == pin
    with TemporaryDirectory() as work:
        path = Path(work)/'raw.json'
        with paired(run,FIRST,field) as proof:
            run.run('early',source,previous,native,objdump,control,app,path)
        trace = json.loads(path.read_bytes())
        assert trace['host'][1] == [PACKET,LINE.decode()]
        trace['paired'] = proof
        with out.open('x') as stream:
            json.dump(trace,stream)


def check(path):
    sys.path.insert(0,str(A))
    assert sha256((A/'refresh_check.py').read_bytes()).hexdigest() == (
        '1faf5fc437d86fed21648cff74b1d79f3ac001afdfed9cd696e5c8511dc1cd43')
    import refresh_check as checks
    assert Path(checks.__file__).resolve() == A/'refresh_check.py'
    trace = json.loads(path.read_bytes())
    assert trace['host'][1] == [PACKET,LINE.decode()] and 'x10' not in trace
    audit(trace['paired'],FIRST)
    code = checks.review.__code__
    assert code.co_consts.count(10640) == 1
    constants = tuple(10000 if x == 10640 else x for x in code.co_consts)
    with patch.object(checks.review,'__code__',code.replace(co_consts=constants)):
        result = checks.review(trace)
        result['case'] = 'unshifted'
        result['rejectedMutations'] = checks.controls(trace,result)
        print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit(__doc__)
    if len(sys.argv)==3 and sys.argv[1]=='--check':
        check(Path(sys.argv[2]))
    elif len(sys.argv)==8:
        replay(*(Path(x).resolve() for x in sys.argv[1:]))
    else:
        raise SystemExit(__doc__)
