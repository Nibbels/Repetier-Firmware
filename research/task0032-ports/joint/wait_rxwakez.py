"""X44 #2995. No Sense increment or Z correction through the X segment N15."""
from itertools import product
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakeup as wake

job,batch = wake.w.job,wake.w.batch
JOIN,FIRST = 0x8d,32


def writers(files):
    """Check all named writes, including the flag constants behind each mask."""
    tag = 'SenseOffsetMinimum.h'
    flags = {s:int(n) for name in ('Motion.h',tag)
             for s,n in re.findall(r'\bFLAG_JOIN_(\w+)\s*=\s*(\d+);',files[name])}
    assert flags==dict(STEP_PROFILE_READY=1,END_FIXED=2,START_FIXED=4,EXTRUDING=8,
                       RETRACTING=16,FIRST_LAYER=FIRST,GRID=64,HOST=128)
    pattern = r'\bjoinFlags\s*(?:[&|^+\-]?=(?!=))[^;]+;'
    rows = {name:ops for name,src in files.items() if (ops:=re.findall(pattern,src))}
    assert rows=={
        'Motion.cpp':['joinFlags = 0;', 'joinFlags |= FLAG_JOIN_HOST;', 'joinFlags = 0;',
                      'joinFlags = 0;', 'joinFlags = FLAG_JOIN_STEP_PROFILE_READY | FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;'],
        'Motion.h':['joinFlags &= ~FLAG_JOIN_STEP_PROFILE_READY;', 'joinFlags |= FLAG_JOIN_STEP_PROFILE_READY;',
                    'joinFlags = (newState ? joinFlags | FLAG_JOIN_START_FIXED : joinFlags & ~FLAG_JOIN_START_FIXED);',
                    'joinFlags |= FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;',
                    'joinFlags = (newState ? joinFlags | FLAG_JOIN_END_FIXED : joinFlags & ~FLAG_JOIN_END_FIXED);'],
        'MotionPlanner.cpp':['joinFlags &= ~(FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING);',
                             'joinFlags |= signbit(eSteps) ? FLAG_JOIN_RETRACTING : FLAG_JOIN_EXTRUDING;'],
        'MoveQueue.cpp':['joinFlags |= FLAG_JOIN_GRID;'],
        tag:['joinFlags&=~FLAG_JOIN_FIRST_LAYER;','joinFlags|=FLAG_JOIN_FIRST_LAYER;']}
    assert {k:v.count('senseOffsetMinimum.publish(') for k,v in files.items()
            if 'senseOffsetMinimum.publish(' in v}=={'Motion.cpp':1}
    order = job.mesh.ordered
    order(files,'Motion.cpp','queue.count() >= MoveQueue::capacity','uint8_t slot = queue.writeIndex();',
          'PrintLine* p = &queue.slot(slot);','Printer::senseOffsetMinimum.publish(*p,',
          'if (warmup) PrintLine::publishWarmup();','MotionPlanner::updateLookahead(queue);',
          '&& !queue.publish(true)')
    order(files,tag,'static bool candidate(','(move->joinFlags&FLAG_JOIN_FIRST_LAYER)',
          'bool publish(','move.joinFlags|=FLAG_JOIN_FIRST_LAYER;', 'bool continuesAtMinimum(',
          '&&candidate(move)', 'bool eligible(', '&&continuesAtMinimum(')
    order(files,'PressureFeatures.cpp','bool senseContextLocked(', '&& StepExecutor::queuedMotionMoving()',
          '&& Printer::senseOffsetMinimum.activeAtMinimum(', 'bool FirstModelLayer::activeAtMinimum(',
          'return requireExecuted ? eligible(move,z,true,true) : continuesAtMinimum(move,z);',
          'const bool eligible = ready && senseContextLocked();',
          'bool ready = before.eligible &&','if (!ready || !senseContextLocked()',
          '&& senseContextLocked(true, before.positiveSteps);','if (valid) {','offset.applySenseIncrement(')


def geometry(join,delta):
    if type(join) is not int or join!=JOIN or join&FIRST or delta!=[1402,0,0,4]:
        raise ValueError('Expected the published N15 descriptor')
    xs = job.moves()[:2]
    assert xs==(1432,30) and xs[0]-xs[1]==delta[0] and job.Z==256
    profile = job.profile()
    for x in ((1431,1432),(30,1432)):
        assert job.local.targets(profile,x,(0,0),(256,256),live=(0,0))==(0,0)
    values = list(job.heights(profile,xs))
    assert len(values)==1403 and set(values)=={0}
    return len(values)


def controls(img):
    """Grant every other gate, even a matching active minimum and a real X step."""
    cpu = batch.Piece(img)
    slot = wake.SLOT
    for addr,val,size in ((batch.FRONT,slot,2),(0x78b,1,1),(0x78c,1,2),(0x428,256,4),
                          (0x462,256,4),(0x430,0,1),(slot,0,4),(slot+3,0x9e,1),
                          (slot+4,1402,4),(slot+60,1401,4),(slot+64,0,1)):
        cpu.put(addr,val,size)
    rejected = accepted = 0
    for join,(require,executed) in product(range(256),((0,0),(1,0),(1,1))):
        cpu.put(slot,join)
        cpu.r[24],cpu.r[22] = require,executed
        cpu.pushreturn(0x91ce)
        cpu.part(0x2064a,0x91ce)
        assert {0x206b2,0x1ee30,0x20a42,0x20a44}<=set(cpu.steps)
        assert (0x20a46 in cpu.steps)==(not join&FIRST)
        assert cpu.r[24]==bool(join&FIRST)
        if cpu.r[24]:
            accepted += 1
        else:
            rejected += 1
    assert rejected==accepted==384
    return rejected,accepted


def run(archive,sources,raw):
    if not __debug__:
        raise ValueError('Enable assertions')
    row = wake.run(archive,sources,raw)
    assert row['slot']==20 and row['cut']==77695 and row['direction']==158
    files = job.sense.sources(sources)
    writers(files)
    for name,old,new in (('MoveQueue.cpp','joinFlags |= FLAG_JOIN_GRID;','joinFlags |= FLAG_JOIN_FIRST_LAYER;'),
                         ('SenseOffsetMinimum.h','FLAG_JOIN_FIRST_LAYER = 32;','FLAG_JOIN_FIRST_LAYER = 16;')):
        assert files[name].count(old)==1
        try:
            writers(files|{name:files[name].replace(old,new)})
        except AssertionError:
            continue
        raise AssertionError('Changed join writer accepted')
    job.sense.writes(files)
    job.sense.anchors(files)
    job.gate.anchors(files)
    job.anchors(files)
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    negative,positive = controls(img)
    return dict(build=2995,cut=row['cut'],join=JOIN,positions=geometry(JOIN,row['delta']),
                rejected=negative,control=positive,conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    archive,sources,report = (Path(s).resolve() for s in sys.argv[1:])
    print('WAIT_RXWAKEZ',json.dumps(run(archive,sources,report.read_bytes()),sort_keys=True))
