"""X44 #2997 and #1433, foreground data LD/ST with indirect addressing.
Run with both original ZIPs, in order. With solo_qual_y.py also run the
complete object checks on the fixed-displacement Y instructions.
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_postdrift as drift
import solo_qual_posttext as text
import solo_qual_postmesh as mesh
import solo_qual_postlog as log
import solo_qual_y as fixed

# In each cell: numbers of ST and LD instruction addresses, respectively.
EXPECTED = {
    'Y': (3464,3843), 'Y+': (1,4), '-Y': (0,0),
    'X': (108,358), 'X+': (200,476), '-X': (12,3),
    'Z': (837,1734), 'Z+': (63,106), '-Z': (0,0)}
MODES = {1:'Z+',2:'-Z',9:'Y+',10:'-Y',12:'X',13:'X+',14:'-X'}


def inventory(code, points):
    # Decode both fixed and updating forms per instruction start, never
    # by scanning all words (including the operands of LDS and STS).
    groups = {name:(set(),set()) for name in EXPECTED}
    for p in points:
        w = fixed.word(code,p)
        if w & 0xd000 == 0x8000:     # displacement including q=0
            name = 'Y' if w & 8 else 'Z'
        elif w & 0xfc00 == 0x9000 and w & 15 in MODES:
            name = MODES[w & 15]
        else:
            continue
        if len(name) == 2:
            pair = {'X':26,'Y':28,'Z':30}[name.strip('+-')]
            assert (w >> 4) & 31 not in (pair,pair+1), 'register overlap'
        groups[name][int(not w & 0x200)].add(p)
    assert {m:tuple(map(len,row)) for m,row in groups.items()} == EXPECTED, 'mode counts'
    return groups


def controls(code, points):
    # Same instruction size, no changes to control flow.
    for p, new, why in ((0x1ba3e,0x921a,'mode counts'), (0x8a36,0x9141,'mode counts'),
                        (0x6dae,0x91c9,'register overlap'), (0x8786,0x9349,'mode counts')):
        assert fixed.word(code,p) != new
        data = bytearray(code)
        data[p:p+2] = new.to_bytes(2,'little')
        try:
            inventory(data,points)
        except AssertionError as error:
            assert error.args == (why,)
        else:
            raise AssertionError(('accepted mutation',hex(p)))


def run(arduino, native, *, include_fixed=False):
    paths = (arduino,native)
    if include_fixed:
        fixed.run(*paths)
    codes = [fixed.irq.image(path,pin) for path,pin in zip(paths,fixed.irq.PINS,strict=True)]
    assert codes[0] != codes[1]
    result = []
    for path, code in zip(paths,codes,strict=True):
        points = fixed.frame.fg.graph(code)[1]
        groups = inventory(code,points)
        controls(code,points)
        result.append(groups)
        print('INDIRECT',path.name,EXPECTED,'controls',4,flush=True)
    assert result[0] == result[1]
    writes, reads = result[0]['Y+']
    for module,w,r in ((drift,1,0),(log,0,2),(mesh,0,1),(text,0,1)):
        sites = fixed.collect(module,'verify',paths,codes)
        writes,reads = fixed.take(writes,reads,sites,w,r)
        print('Y_UPDATE',module.__name__,w,r,'left',len(writes),len(reads),flush=True)
    assert not writes and not reads
    total = tuple(sum(EXPECTED[m][i] for m in ('Y','Y+','-Y')) for i in range(2))
    assert total == (3465,3847)
    print('Y_UPDATE_BOTH',total,'checkedFixedObjects',include_fixed,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]),include_fixed=True)
