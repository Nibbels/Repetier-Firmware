"""X44. Apply the occupied-slot receive bound to the 256 V2 reference moves."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_pair as pair, wait_job as job
from joint import zqueue_entry as entry, zqueue_rx as rx

BOARD = pair.base.image.BOARD
SITE = entry.CLI,pair.g.CLI
OPEN = (169,171,173,175,178,180,182)
JOB = '8b8ff4f3c9b783cdfc239978a9d1f068be3f9797dbe4f392ae869164826e332c'
PIN = {
    'timer1_exclusion':'d6cd9f4257bbe8b70e9a74eb76cf8d92278fb2c472e0a52b42c28b22c0dda292',
    'avr_constant':'f62563528d0f320eb9148850551315219a27b4dabc66c68e532361f0f66f7b19',
    'system_register_sites':'a3c7a7696f2ca962a366f0849fa96efbf4b48f193bd21486aa1002e316ec502e',
    'pwm_event_cost':'f5a6e5e51744ba65cca7f7e2b6a6a9c9dea60696409881022751cd03c6966302',
    'pwm_sample_state':pair.base.FILES['tools/task0034/pwm_sample_state.py'],
}


def band(low,high,down,up):
    """Cover every integer pair in the band, allowing stalls or one step."""
    if not all(type(v) is int for v in (low,high,down,up)) or not (
            -8<=low<=high<=384 and 0<=min(down,up)<=max(down,up)<=job.sense.WAIT):
        raise ValueError('Outside the reference target or residual bounds')
    routes = dict.fromkeys(entry.ROUTES,0)
    for target in range(low,high+1):
        for applied in range(max(low,target-up),min(high,target+down)+1):
            delta = target-applied
            step = (delta>0)-(delta<0)
            assert -down<=delta-step<=up and low<=applied+step<=high
            route = entry.route(target,applied,True,job.sense.WAIT)
            assert route in routes and not job.sense.delays(target,applied,True,False)
            routes[route] += 1
    return dict(values=(low,high),pending=(-down,up),pairs=sum(routes.values()),routes=routes)


def layer(root):
    data = job.check(root)
    assert sha256((json.dumps(data,sort_keys=True)+'\n').encode()).hexdigest()==JOB
    assert data['conditional'] and not data['runHistory'] and not data['releaseProof']
    xs,p = job.moves(),job.profile()
    assert len(xs)==257 and (p.reference,p.manual)==(0,0)
    # The geometry is nonpositive, and the M400 endpoint already has
    # height zero. No earlier/later pair can fall more than 'fall'.
    assert next(job.heights(p,xs[:1]))==0 and data['edges']==9174
    path = data['throughN270']
    assert path['fall']==path['movableDown']==8 and path['settledUp']==38
    offsets = tuple(job.mesh.offset(i) for i in range(301))
    assert offsets==tuple(sorted(offsets)) and offsets[0]==0
    low = -path['fall']
    gate = band(low,offsets[-1],path['movableDown'],path['settledUp'])
    # An alternative proof requiring no estimate of the offset jump.
    # Initial target and applied correction must be inside the same band.
    cap = max(i for i,v in enumerate(offsets) if v-low<=job.sense.WAIT)
    assert cap==244 and offsets[245]-low==322
    assert entry.route(offsets[245],low,True,job.sense.WAIT) is None
    def free(limit):
        width = offsets[limit]-low
        return band(low,offsets[limit],width,width)
    stock,boundary = free(180),free(cap)
    assert [r['pairs'] for r in (gate,stock,boundary)]==[17694,57121,103041]
    assert all(all(r['routes'].values()) for r in (gate,stock,boundary))
    return dict(moves=len(xs)-1,first=15,last=14+len(xs)-1,path=data,
                gated300=gate,stock180=stock,independent244=boundary)


def vectors(root,archive):
    path = root/'tools/task0033/isr-candidates.py'
    pair.base.verify(path,rx.s.pwmprice.timer.CANDIDATES)
    paths = runpy.run_path(str(path))['path_set']
    dump = archive.read(BOARD+'/disassembly.txt').decode()
    o,r,t = (paths(dump,v) for v in (23,25,26))
    assert sorted(x['cycles'] for x in o)==[80,85]
    assert sorted(x['cycles'] for x in r)==[66,66,79,82]
    assert all(x['read_complete']==[33] for x in r)
    assert sorted(x['cycles'] for x in t)==[61,74,78,84]
    assert all(x['write_complete']==([] if x['cycles']==61 else [42]) for x in t)


def graph(root,archive,img,reference):
    tool = root/'tools/task0034'
    pair.base.verify(tool/'irq-mask-cfg.py',pair.base.FILES['tools/task0034/irq-mask-cfg.py'])
    for name,pin in PIN.items():
        pair.base.verify(tool/(name+'.py'),pin)
    irq = runpy.run_path(str(tool/'irq-mask-cfg.py'))
    blocked = irq['admission_blocked_states']
    code = pair.Instructions(img,reference)
    states,opening = {},[]
    assert SITE==(0xec26,0xe438)
    assert code[0xe436][:3]==(2,'in',('r10','0x3f'))
    assert code[SITE[1]][:3]==(2,'cli',())
    heater, = (name for name in img.symbols if 'HAL::setHeaterDuty(' in name)
    assert img.symbols[heater]==pair.g.BEGIN<SITE[1]<pair.g.BEGIN+img.sizes[heater]

    def observe(g,ins):
        start = next(iter(g))
        v = irq['VECTORS'][len(states)]
        assert start[0]==img.symbols['__vector_'+str(v)]
        assert ins[4*v][1]=='jmp' and irq['target'](ins[4*v][2])==start[0]
        pcs = {u[0] for u in g}
        for pc in pcs|{4*v}:
            assert code[pc][:2]==ins[pc][:2]
        states[v] = len(g),len(pcs)
        if v==17:
            opening.append(entry.linked(g,start,ins,irq|{'admission_blocked_states':blocked})[SITE[0]])
        return blocked(g,ins)

    # Preserve the inventory and the self-exclusion check. No constant
    # filtering of the B graph. B prices are separate timing premises.
    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=observe):
        report = irq['inventory'](archive,BOARD)
    assert tuple(states)==irq['VECTORS'] and states[17]==(38254,7516)
    assert report[17]['selfMask'] and all(not r['interruptOpenSites'] for v,r in report.items() if v!=17)
    assert opening==[OPEN] and {0xec26,0xe438,0x31412,0x31420,0x31456,0x3145a}<=code.used
    assert len(code.used)==8679
    for name,pin in PIN.items():
        pair.base.verify(Path(sys.modules[name].__file__),pin)
    return dict(vectors=states,openings=opening[0]),sorted(code.used)


def linked(root,original,index,path):
    ref = pair.base.cold_boot.linked.Image(original,BOARD)
    img = pair.read(path,index,ref)
    before = sys.path[:]
    try:
        sys.path.insert(0,str(root/'tools/task0034'))
        with ZipFile(path) as archive,redirect_stdout(sys.stderr):
            vectors(root,archive)
            return graph(root,archive,img,ref)
    finally:
        sys.path[:] = before


def prices(times):
    if tuple(times)!=OPEN:
        raise ValueError('Different Timer1 opportunities at 0xec26')
    rows = {str(tx):rx.envelope(times,tx) for tx in (74,84)}
    assert rx.COMMON.bit_count()==10196 and rx.FULL.bit_count()==16384
    for key,r in rows.items():
        extra = 84-int(key)
        assert r['firstReturn']==568-extra<640
        assert r['quietRead']==1212-extra<1280 and r['thirdReturn']==1580-extra<1920
        assert r['warmCovered']==14440+4*extra and r['allWithAFrom']==1093-extra
    return dict(common=rx.COMMON.bit_count(),phases=rx.FULL.bit_count(),tx=rows)


def check(root,*paths,jobs=4):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Active assertions and one to four workers required')
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    pair.bind(paths)
    profile = layer(root)
    args = [(root,paths[0],i,p) for i,p in enumerate(paths)]
    if jobs==1:
        rows = [linked(*a) for a in args]
    else:
        with ProcessPoolExecutor(jobs) as pool:
            futures = [pool.submit(linked,*a) for a in args]
            rows = [f.result() for f in futures]
    pair.bind(paths)
    assert len(rows)==len(pair.ORDER) and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    return dict(builds=list(pair.ORDER),pair=list(map(hex,SITE)),reference=profile,linked=first,
                distinctAddresses=len(pcs),prices=prices(first['openings']),conditional=True,
                occupied=True,firstGapOnly=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
