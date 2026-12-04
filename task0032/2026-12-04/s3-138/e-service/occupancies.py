"""Run alternative queue occupancy on copied AVR call inputs during the real replay."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

GEOMETRY = 'PrintLine::setSegmentGeometry(float const*, bool)'
PREPARE = 'MotionPlanner::prepareCheckedMove(PrintLine&, float const*, float, unsigned char, bool, unsigned int, float const*)'


def install(fg, c, mod, image):
    from planner_foreground import run_call
    addr = image.symbols[PREPARE]
    old = fg.boundary
    results = []
    scratch = 0x1b00
    assert image.addr('__heap_start') <= scratch
    def observe(pc):
        old(pc) # May suspend before this instruction for a pending IRQ.
        if pc != addr:
            return
        slot, distances, demand = c.pair(24), c.pair(22), c.pair(10)
        assert c.r[14] == 1 and c.pair(12) == 0
        supplied_distances = bytes(c.mem[distances:distances+16])
        supplied_demand = bytes(c.mem[demand:demand+4])
        original = c.r[16]
        assert 0 <= original <= 24
        assert scratch+20 < c.sp
        rates=[]; geometry=set(); gains=set()
        for occupancy in range(25):
            sim = mod.CPU(image)
            sim.mem[:] = c.mem
            sim.r[:] = c.r
            sim.mem[scratch:scratch+20] = supplied_distances + supplied_demand
            sim.setpair(24,slot)
            sim.setpair(22,scratch)
            sim.r[20] = int(occupancy>=10)
            run_call(sim,GEOMETRY)
            geometry.add((sim.get(slot+88,4),sim.get(slot+16,4)))
            sim.r[:] = c.r
            sim.setpair(22,scratch)
            sim.setpair(10,scratch+16)
            sim.r[16] = occupancy
            run_call(sim,PREPARE)
            assert sim.r[24] == 1 and not sim.edges and sim.minsp > scratch+20
            rates.append(sim.get(slot+80,2))
            gains.add(sim.get(slot+86,2))
        assert len(geometry) == len(gains) == 1
        n,e = geometry.pop()
        results.append(dict(n=n,e=e,gain=gains.pop(),original=original,rates=rates))
    fg.boundary=observe
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('driver','fixture','archive','slice','private_output'):
        p.add_argument(arg,type=Path)
    p.add_argument('--count',type=int,choices=(32,60),required=True)
    p.add_argument('--only-timer1',action='store_true')
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        for name in ('credit_sender.py','cost_partition.py'):
            shutil.copy(args.driver.with_name(name),tmp/name)
        # Child imports our register/array observer only. Original control flow,
        # IRQ timeline and output keep their clocks.
        shutil.copy(Path(__file__),tmp/'occupancies.py')
        shutil.copy(Path(__file__).with_name('timer1_aliases.py'),tmp/'timer1_aliases.py')
        body=args.driver.read_text()
        hook="    queue_writes=[]"
        out="    out.write_text(json.dumps(result,indent=2)"
        assert body.count(hook)==body.count(out)==1
        capture="    from timer1_aliases import install as inspect_writes\n    emit_timer1=inspect_writes(c,image,clock)\n"
        finish="    emit_timer1(out,image_digest)\n"
        if not args.only_timer1:
            capture+="    from occupancies import install\n    occupancy_samples=install(fg,c,mod,image)\n"
            finish+="    assert len(occupancy_samples)==count\n    out.with_suffix('.occ.json').write_text(json.dumps(occupancy_samples))\n"
        body=body.replace(hook,capture+hook).replace(out,finish+out)
        script=tmp/'replay.py'
        script.write_text(body)
        n=args.count
        first,carry={60:(102255,'.03870713710784912'),32:(30946,'-.22853979468345642')}[n]
        subprocess.run([sys.executable,'-B',str(script),str(args.fixture),str(args.archive),
                        str(args.private_output),'--first',str(first),'--count',str(n),
                        '--carry',carry,'--format','binary-v2','--advance','35','--powered',
                        '--slice',str(args.slice)],check=True)


if __name__=='__main__':
    main()
