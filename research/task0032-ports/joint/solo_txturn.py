"""X44 #2995. Sufficient motion depth at the last TX head store of the V1 contour."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_host_frames as frames, wait_occupancy as queue

MAX_TAIL = 4


def needed(tail=MAX_TAIL,warmups=None):
    """Depth guaranteeing a whole X slot, counting the active slot and any warmups."""
    if type(tail) is not int or not 0<=tail<=MAX_TAIL:
        raise ValueError('Expected trailing non-X moves of the V1 contour')
    if warmups is None:
        warmups = queue.WARM
    if type(warmups) is not int or not 0<=warmups<=queue.WARM:
        raise ValueError('Expected remaining warmup slots')
    # Either the front may be partly spent or warmups still precede all moves.
    return tail+max(1,warmups)+1


def geometry(moves):
    """Count Y and Z conservatively. Only a complete X move earns TX service."""
    tails = [0]
    x = int(queue.job.scaled(9.4)+0.5)
    steps = []
    for axis,value,_ in moves:
        if axis=='X':
            target = int(queue.job.scaled(value/100)+0.5)
            steps.append(abs(target-x))
            x = target
            tails.append(0)
        elif axis in ('Y','Z'):
            tails.append(tails[-1]+1)
        else:
            raise ValueError('Unknown contour axis')
    return steps,tails


def check(root):
    from joint import wait_xdrain as drain
    if not __debug__:
        raise ValueError('Use active assertions')
    files = queue.sense.sources(Path(root).resolve())
    queue.anchors(files)
    order = queue.job.mesh.ordered
    order(files,'StepExecutor.cpp','StepExecutor::finishQueuedSegment(',
          'move.flags |= FLAG_REPEAT_DONE;', 'move.stepsRemaining=move.delta[move.primaryAxis];',
          'initializeQueuedPath(move);','finishMove(move,true);')
    order(files,'GCodeCommands.cpp','case 105: return reportTemperature(com);')
    order(files,'GCodeThermal.cpp','void reportTemperature(GCode* com)',
          'Commands::printTemperatures(com->hasX());')
    moves = frames.host.MOVES
    steps,tails = geometry(moves)
    assert len(moves)==209 and len(steps)==97 and steps[0]==3622 and set(steps[1:])=={79,80}
    assert max(tails)==MAX_TAIL and tails.count(MAX_TAIL)==15
    byte,ack,block = drain.bound(63,1,13),drain.bound(63,11,7),drain.bound(63,63,7)
    assert byte==ack==65 and block==72 and min(steps)>=block
    polls = {}
    for mode in frames.MODES:
        _,packets = frames.make(mode)
        # Count only dispatched G1 before each M105, never received or acknowledged bytes.
        k = 0
        polls[mode] = []
        for n,frame in enumerate(packets[1:-3],16):
            if frame[:2]==b'\x83\x00' and frame[4]==105:
                polls[mode].append(tails[k])
            else:
                assert frames.host.verify_move(frame,n,k)==1
                k += 1
        assert k==len(moves) and len(polls[mode])==4
    return dict(source=queue.sense.DIGEST,minX=min(steps),byteOrAckThrough11=byte,anySpan=block,
                maxTail=max(tails),m105Tails=polls,noWarmup=needed(warmups=0),unknown=needed(),
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('solo_txturn.py SOURCE')
    print(json.dumps(check(sys.argv[1]),sort_keys=True))
