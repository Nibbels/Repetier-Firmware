"""Hold advance through moving slot joins in straight and 45 degree host replays."""
import math
import os

from trace_replay import LEVELS, cases, replay


def paths(level):
    yield next(s for s in cases([]) if s.startswith(f'0 1000 0 {level} '))
    for offset in (0, .001):
        points = []
        for i in range(1, 1001):
            v = 10 + .05*i/math.sqrt(2)
            points.append(f'{v} {v+offset} {i*.002} 3600')
        yield f'45060 1000 0 {level} 10 {10+offset} 0 ' + ' '.join(points) + '\n'


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    env = {k:v for k,v in os.environ.items() if not k.startswith('RFX_DIAG_')}
    env['RFX_DIAG_LEAD'] = '1'
    levels = LEVELS
    lines = replay((), unpaced=[s for level in levels for s in paths(level)], env=env)
    joins = [s for s in lines.splitlines() if s.startswith('joins ')]
    results = [s for s in lines.splitlines() if s.startswith('lt')]
    assert len(joins) == len(results) == 3*len(levels)
    print('L path joins heldPositive changed switches switchChanges mirrored mirrorChanges allChanges E+ E-')
    for i, (row, result) in enumerate(zip(joins, results)):
        level, path = levels[i//3], ('X', 'XY', 'XY+1um')[i%3]
        count, held, changed, switches, switched, mirrored, mirror_changes = map(int, row.split()[1::2])
        parts = result.split()
        assert parts[5] == f'L{level}' and int(parts[19]) == 512
        assert int(parts[25])-int(parts[27]) == 512
        assert held+changed <= count and switched <= min(switches, changed)
        assert mirror_changes <= min(mirrored, switched) and mirrored <= switches
        if level == 0:
            assert held == changed == 0
        elif path == 'X':
            assert held > count*0.95 and count > 900
        elif path == 'XY+1um':
            assert switches > 200 and mirrored > 100 and not mirror_changes
            if level in (20, 24, 32):
                assert switched == 0
        print(level, path, count, held, changed, switches, switched, mirrored, mirror_changes, parts[23], parts[25], parts[27])
