"""X44 #2995, F5880 controls. Run after solo_e_density.py. CHECKOUT CI2995_ZIP."""
from fractions import Fraction
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import solo_booking_scope as scope
import solo_e_density as density
import solo_group_long as long_job
import solo_pacing as pacing

book, reserve = density.book, density.reserve


def inputs():
    rows = {name:lines for name,lines,_ in reserve.profiles()}
    def packet(p,i):
        a,b,j,g,x,e,feed = struct.unpack('<HHHHfff',p[:-2])
        assert (a,b,j,g,feed) == (0x11cd,0,15+i,1,5880)
        return x,e
    stream = reserve.blocks.serial.stream
    yield 'short',9.4,[packet(p,i) for i,p in enumerate(stream.packets()[:256])],rows['short']
    mixed = reserve.blocks.geometry()[0]
    yield 'mixed',10,[(x,e) for x,_,e in mixed],rows['mixed']
    x,e = packet(long_job.packets('wet')[0],0)
    yield 'long',9.4,[(x,e)],[(12191,896,96)]


def probe(root,jobs):
    source = root/'Repetier'
    planner = (source/'MotionPlanner.cpp').read_text()
    start = planner.index('static float paceShortMove(')
    stop = planner.index('\n}',start)+2
    executor = (source/'StepExecutor.cpp').read_text()
    for part in ('queuedOnRamp=false;', 'queuedCadenceScale=UINT16_MAX;',
                 'maximum<=31250 && entry<=maximum && acceleration',
                 'queuedCadencePeriod=scale ? uint16_t(uint32_t(maximum)*1024UL/scale):maximum;',
                 'end=clock.ticks-(move.lookahead.accelerationPrim<<1);',
                 'if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)',
                 'end=next<targetEnergy ? next : targetEnergy;',
                 'const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(',
                 'end==targetEnergy?targetRate:', 'stepClocks[FOR_QUEUE].ticks=uint32_t(entry)*entry;'):
        assert part in executor,part
    commands = (source/'Commands.cpp').read_text()
    assert 'RMath::clamp(percent, 25, 500)' in commands
    assert 'RMath::clamp(percent, 33, 300)' in commands
    assert 'Printer::setFlowMultiplier(admitted / 100.0f)' in commands
    assert 'Printer::flowMultiplier() * Printer::digitCompensation.extrusionFactor()' in (source/'Motion.cpp').read_text()
    defines = [line for name in ('RFx000Defaults.h','Configuration.h')
               for line in (source/name).read_text().splitlines()
               if line.startswith(('#define MOVE_CACHE_LOW ','#define LOW_TICKS_PER_MOVE ',
                                   '#define RF_MICRO_STEPS_XY ','#define XYAXIS_STEPS_PER_MM ',
                                   '#define EXTRUDE_MAXLENGTH '))]
    assert len(defines) == 5
    code = '\n'.join(['#include <stdint.h>',*defines,planner[start:stop],
                      Path(__file__).with_suffix('.inc').read_text()])
    data = ''.join(f'{len(rows)} {start}\n'+''.join(f'{x} {e}\n' for x,e in rows)
                   for _,start,rows,_ in jobs)
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp/'avr').mkdir()
        (tmp/'avr/pgmspace.h').write_text('#define PROGMEM\n#define pgm_read_word(p) (*(p))\n')
        (tmp/'inputs.cpp').write_text(code)
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-ffp-contract=off',
                        '-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
                        '-I',str(source),'-I',str(tmp),'inputs.cpp','-o','inputs'],cwd=tmp,check=True)
        return iter(subprocess.check_output([tmp/'inputs'],text=True,input=data).splitlines())


def evaluate(name,base,records,B,F,gap):
    table = {}
    for m in range(33,301):
        rows = [tuple(map(int,next(records).split())) for _ in base]
        assert [r[0] for r in rows] == [n for n,_,_ in base]
        if m == 100:
            assert [(n,e,g) for n,_,e,g,_,_ in rows] == base,(name,rows[:1],base[:1])
        table[m] = rows
    speed = {s:int(next(records)) for s in range(25,501)}
    assert max(speed.values()) <= 31250 and max(v for s,v in speed.items() if s<=100) <= 14939
    ceilings = []
    for limit in (None,25,50,100):
        v = 65535 if limit is None else max(t for s,t in speed.items() if s<=limit)
        period = (16000000+v-1)//v
        T = period+gap-book.GAP
        if limit:
            assert v == {25:3733,50:7469,100:14939}[limit]
        for ratio in (book.AUTO,book.UNIT):
            factor = 1+Fraction(ratio,book.UNIT)
            # Ignore all cross-line edge time in the anchored case.
            def budget(r):
                n,b = r[:2]
                if limit is None:
                    return Fraction(density.H*n,b)-(density.H-density.LAST)
                return Fraction((n-1)*T,b)
            def passed(m):
                return all(budget(r)>factor*B for r in table[m])
            ok = [m for m in table if passed(m)]
            ceilings.append(max(ok,default=0))
            if not ok:
                print("E_NO_ROW",name,limit,ratio)
                continue
            assert ok == list(range(33,max(ok)+1))
            for m in sorted({max(ok)}|({100} if 100 in ok else set())):
                low = min(map(budget,table[m]))
                gain = max(r[4] for r in table[m])
                L = v*gain//65536
                jitter = 2*density.H if limit is None else 3*T
                U = int(2+factor*(1+Fraction(F+jitter,low)))
                print('E_INPUT',name,limit,ratio,m,'v',v,'edge',T if limit else 0,
                      'Tmin',int(low),'gain',gain,'L',L,'U',U,'P',L+U)
            if max(ok)<300:
                cut = max(ok)+1
                first = next(r for r in table[cut] if budget(r)<=factor*B)
                actual = next((r for r in table[cut] if r[2] and
                               budget((r[0],r[2]))<=factor*B),None)
                print('E_OUTSIDE',name,limit,ratio,cut,first,actual)
    assert ceilings == {'short':[114,57,300,285,285,142,171,85],
                        'mixed':[114,0,300,228,228,114,114,0],
                        'long':[197,104,300,300,300,269,300,160]}[name]
    print('E_CEILINGS',name,ceilings)


def run(root,archive):
    sys.path[:0] = [str(root/x) for x in ('research/task0044-lookahead','tools/task0032','tools/task0034')]
    pacing.verify(root,archive)
    with ZipFile(archive) as z:
        assert hashlib.sha256(z.read(book.BOARD+'/build/Repetier.ino.elf')).hexdigest() == book.ELF
        _,timing = book.timing(z)
        gap = scope.cadence(z,scope.graph(z,root/'tools/task0034'))
    jobs = list(inputs())
    records = probe(root,jobs)
    for name,_,_,base in jobs:
        evaluate(name,base,records,timing['block'],timing['first'],gap)
    assert next(records,None) is None


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
