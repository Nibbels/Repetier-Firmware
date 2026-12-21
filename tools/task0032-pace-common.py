"""Compare a common window speed with two low-depth interpolation orders.

Use BASE ROOT POLICY [GROUP] as in task0032-second-exit. BASE provides
the 4e487094 fixture and ROOT the eaace79a planner. Omit GROUP for rise.
Additional groups are feeds, edges and phases. Mixed uses the original
limits. Use geometric or harmonic to taper the 30% duration correction at
depth 9 into the 10..13 range for short ordinary host XY moves without Z
on the reordered planner. Other policies are reference, reordered, mean
and damped. The single policy tries an acceleration-dependent lower bound
at one slot on the reordered planner. The mean and damped experiments use the original rounding, changing only active short XY
refill at depths 2..9. The reordered overlay must reproduce the exact
59885aba planner. Host replays only. No timing or release qualification.
"""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent


def experiment(text, policy):
    assert sha256(text.encode()).hexdigest()=='a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024'
    if policy=='reference':
        return text
    if policy=='reordered':
        start = text.index('    // This admission policy')
        end = text.index('    return ticks;',start)
        text = text[:start]+'''    // Interpolate from the time threshold. For depths 2..9 the signed
    // weight is in [0,1), so binary32 rounding preserves feed order.
    // The historical startup weights at depths 0 and 1 remain negative.
    if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE)
        ticks = LOW_TICKS_PER_MOVE - ((LOW_TICKS_PER_MOVE - ticks) * (queuedEntries - 2)) / (queuedEntries + 1);
'''+text[end:]
        assert sha256(text.encode()).hexdigest()=='f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'
        return text

    if policy in ('geometric','harmonic'):
        text=experiment(text,'reordered')
        pace='paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
        prepare='bool MotionPlanner::prepareMove('
        assert text.count(pace)==text.count(prepare)==1
        divisor='float(1u<<(q-9))' if policy=='geometric' else '(q-8)'
        code="""static float taper(float t, uint8_t q) {
    if (t>=LOW_TICKS_PER_MOVE) return t;
    if (q<10) return paceShortMove(t,q);
    if (q>=14) return t;
    const float d = (LOW_TICKS_PER_MOVE-t)*0.3f;
    return t+d/"""+divisor+""";
}
"""
        select='(ordinaryHost && !move.isZMove() && move.primaryAxis<=Y_AXIS && ShortRun::accepts(primarySteps))'
        call=select+' ? taper(float(F_CPU) * lookahead.distance / feedrate,queuedEntries) : '
        return text.replace(prepare,code+prepare).replace(pace,call+pace)
    if policy=='single':
        # Keep the reordered interpolation elsewhere. For one command
        # ahead, start at 3T/2. Allow half of the travel time at the
        # reference speed a*3T. T=1/64 s, a is primary steps/s².
        text=experiment(text,'reordered')
        prepare='bool MotionPlanner::prepareMove('
        pace='paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
        assert text.count(prepare)==text.count(pace)==1
        text=text.replace(prepare,'''static float singlePace(float ticks, uint32_t n, uint32_t accel) {
    if (!accel) return paceShortMove(ticks,1);
    const float u=float(n)*4096.0f/accel;
    const float floor=LOW_TICKS_PER_MOVE*RMath::max(1.0f,1.5f-u/6.0f);
    return RMath::max(ticks,floor);
}

'''+prepare)
        return text.replace(pace,'''(ordinaryHost && queuedEntries==1 && move.primaryAxis<=Y_AXIS &&
             !move.isZMove() && ShortRun::accepts(primarySteps)) ?
            singlePace(float(F_CPU)*lookahead.distance/feedrate,primarySteps,
                Printer::accelerationSteps(requestedESteps && *requestedESteps>0)[move.primaryAxis]) :
            '''+pace)

    target = {
        'mean':'float(LOW_TICKS_PER_MOVE) * n / length',
        'damped':'float(LOW_TICKS_PER_MOVE) * (n+RMath::min(n,length)) / (2 * RMath::min(n,length))',
    }[policy]
    update='        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);'
    prepare='bool MotionPlanner::prepareMove('
    pace='paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
    for old,new in (
        ('    uint8_t axis, count;', '    uint8_t axis, count, length;'),
        (update,update+'''
        supply.length=uint8_t((steps+intervals/2)/intervals);'''),
        (prepare,'''static float commonPace(float ticks, uint8_t q, uint16_t n, uint16_t length) {
    const float T='''+target+''';
    return ticks>=T ? ticks : ticks+(T-ticks)*3/(q+1);
}

'''+prepare),
        (pace,'''(refill && queuedEntries>=2 && queuedEntries<MOVE_CACHE_LOW) ?
            commonPace(float(F_CPU)*lookahead.distance/feedrate,queuedEntries,primarySteps,supply.length) :
            '''+pace),
    ):
        assert text.count(old)==1
        text=text.replace(old,new)
    return text


def edges(root,policy,phases):
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        (tmp/'Repetier').mkdir()
        for src in (root/'Repetier').iterdir():
            dst=tmp/'Repetier'/src.name
            if src.name=='MotionPlanner.cpp':
                dst.write_text(experiment(src.read_text(),policy))
            else:
                dst.symlink_to(src)
        runpy.run_path(str(TOOLS/'task0032-pace-edges.py'))['replay'](tmp,root,phases)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    sys.dont_write_bytecode=True
    base,root=map(lambda p: Path(p).resolve(),sys.argv[1:3])
    policy=sys.argv[3]
    if sys.argv[4:]==['feeds']:
        runpy.run_path(str(TOOLS/'task0032-pace-feed.py'))['main'](base,root,policy,experiment)
    elif sys.argv[4:] in (['edges'],['phases']):
        edges(root,policy,sys.argv[4]=='phases')
    else:
        runpy.run_path(str(TOOLS/'task0032-second-exit.py'))['compare'](base,root,policy,experiment)
