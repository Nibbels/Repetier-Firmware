"""Read the owner's private Y-shift example. Never send or execute G-code.

This is a nominal XY check, with no axis offsets or compensation. Feed is
the programmed value. There is no physical or timed motion model. Start
from the first XY endpoint, since the incoming travel position is unknown.
"""
from hashlib import sha256
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SAMPLE = 'c01ce83a51090674146ebf474d54bdb9867490f546144a82e45d7a74fdcebeb3'
LAYER = re.compile(r'; layer (\d+), Z = ([0-9.]+)')
HEADERS = {'StepExecutor.h': '9371beb996302375ece1d0eb7057d823d459ebe98e56b5f62c097c36b4830c49',
           'MotionNumericDomain.h': '82be2ff08015bf2df8219538876d348d0d1b5cad8909bd3beebe7a14611e4119'}


def geometry(data):
    out, layers = [], []
    absolute = False
    feature = ''
    blocks = []
    assert ';   useDiaphragm,1\r\n;   diaphragmLayerInterval,20\r\n' in data
    last = None
    feed = g1 = resets = 0
    for line, raw in enumerate(data.splitlines(), 1):
        m = LAYER.fullmatch(raw)
        if raw.startswith('; feature '):
            feature = raw[len('; feature '):]
            if feature == 'solid layer':
                blocks.append([line, line, int(layer)])
        if m:
            feature = ''
            layer, z = m.groups()
            assert int(layer) == len(layers)+1
            layers.append(dict(layer=int(layer), z=z, first=line, xy=0, solid=0,
                               yMin=math.inf, yMax=-math.inf, short=0, fast=0,
                               maxY=0., maxYLine=0))
        cmd = raw.partition(';')[0].split()
        if not cmd:
            continue
        if cmd[0] == 'G90':
            absolute = True
        elif cmd[0] == 'G92':
            assert cmd[1:] in (['E0'], ['E0.0000'])
            resets += 1
        elif cmd[0] == 'G1':
            assert absolute and layers
            g1 += 1
            p = {s[0]: s[1:] for s in cmd[1:]}
            assert len(p) == len(cmd)-1 and set(p) <= set('XYZEF')
            if 'F' in p:
                feed = int(p['F'])
            assert feed > 0
            row = layers[-1]
            if 'Z' in p:
                assert p['Z'] == row['z']
            if 'X' not in p:
                assert 'Y' not in p
                continue
            assert 'Y' in p and 'Z' not in p
            x, y = float(p['X']), float(p['Y'])
            assert all(re.fullmatch(r'\d+\.\d{3}', p[k]) for k in 'XY')
            ux, uy = (int(p[k].replace('.', '')) for k in 'XY')
            row['xy'] += 1
            if feature == 'solid layer':
                row['solid'] += 1
                blocks[-1][1] = line
            row['yMin'] = min(row['yMin'], y)
            row['yMax'] = max(row['yMax'], y)
            if last:
                dx, dy = ux-last[0], uy-last[1]
                row['short'] += dx*dx+dy*dy < 50*50
                row['fast'] += feed == 9000
                if abs(dy) > row['maxY']:
                    row['maxY'], row['maxYLine'] = abs(dy), line
            last = (ux, uy)
            out.append(f"{line} {layer} {p['X']} {p['Y']} {feed} {int(feature == 'solid layer')}\n")
        elif cmd[0].startswith('G'):
            assert cmd[0] == 'G28' and not layers
    assert (line, g1, resets, len(layers), len(out)) == (339150, 320337, 6742, 44, 318806)
    for r in layers:
        r['maxY'] = r['maxY']/1000
        print('LAYER', r, flush=True)
    assert [r['solid'] for r in layers[6:38] if r['solid']] == [1643]
    assert [a for a, b, k in blocks if k == 20] == [151075, 153624, 156258]
    print('SOLID', [v for v in blocks if v[2] == 20], flush=True)
    return ''.join(out)


HARNESS = r"""
#include "MotionNumericDomain.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
@ERRORS@
int main(int argc, char **argv) {
    const int fault=argc>1 ? atoi(argv[1]) : 0;
    int line, layer, feed, solid, n=0, tiny=0, lastDir=0, reversals=0, pulses=0;
    int turns[45]={}, fast[45]={}, yCount[45]={}, solidTurns[45]={}, solidPulses[45]={};
    float x,y;
    int32_t px=0,py=0;
    bool injected=false;
    while(scanf("%d%d%f%f%d%d",&line,&layer,&x,&y,&feed,&solid)==6){
        int32_t tx,ty;
        assert(MotionNumericDomain::roundStep(x*152.38f,tx));
        assert(MotionNumericDomain::roundStep(y*152.38f,ty));
        if(!n++){ px=tx; py=ty; continue; }
        const int dx=abs(tx-px), dy=abs(ty-py), slots=std::max(dx,dy);
        const int sx=(tx>px)?1:-1, sy=(ty>py)?1:-1;
        if(!slots) ++tiny;
        StepErrors state;
        state.start(slots);
        for(int i=1;i<=slots;++i){
            if(state.advanceQueued(0,dx,slots)) px+=sx;
            if(state.advanceQueued(1,dy,slots)){
                if(line>=fault && fault && !injected){
                    injected=true;
                    continue;
                }
                py+=sy;
                ++pulses;
                ++yCount[layer];
                solidPulses[layer]+=solid;
                if(lastDir && sy!=lastDir){
                    ++reversals;
                    ++turns[layer];
                    solidTurns[layer]+=solid;
                    fast[layer]+=feed==9000;
                }
                lastDir=sy;
            }
        }
        if(px!=tx || py!=ty){
            printf("MISMATCH layer=%d line=%d dx=%d dy=%d\n",layer,line,px-tx,py-ty);
            return 3;
        }
    }
    assert(n==318806 && !fault);
    assert(pulses==18432927 && reversals==21360 && tiny==54);
    assert(yCount[20]==654497 && turns[20]==740 && solidTurns[20]==432);
    for(int k=1;k<=44;++k)
        printf("Y %d pulses=%d reversals=%d intoF9000=%d solidTurns=%d solidPulses=%d\n",
               k,yCount[k],turns[k],fast[k],solidTurns[k],solidPulses[k]);
    printf("XY checked=%d zeroXY=%d Ypulses=%d reversals=%d\n",n-1,tiny,pulses,reversals);
}
"""


def run(sample, source):
    data = sample.read_bytes()
    assert len(data) == 9619795 and sha256(data).hexdigest() == SAMPLE
    points = geometry(data.decode('ascii'))
    with tempfile.TemporaryDirectory() as work:
        for name, digest in HEADERS.items():
            body = (source/name).read_bytes()
            assert sha256(body).hexdigest() == digest
            (Path(work)/name).write_bytes(body)
        src = (source/'StepExecutor.h').read_text()
        errors = src[src.index('struct StepErrors {'):src.index('enum class DirectionOwner')]
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-Werror',
                        '-x','c++','-','-o','xy'], input=HARNESS.replace('@ERRORS@', errors),
                       cwd=work, text=True, check=True)
        subprocess.run(['./xy'], cwd=work, input=points, text=True, check=True)
        for layer, first in ((20, 151075), (20, 153624), (20, 156258),
                             (22, 163997), (23, 171007)):
            p = subprocess.run(['./xy', str(first)], cwd=work, input=points,
                               stdout=subprocess.PIPE, text=True)
            hit = re.fullmatch(rf'MISMATCH layer={layer} line=(\d+) dx=0 dy=-?1\n', p.stdout)
            assert p.returncode == 3 and hit and first <= int(hit[1]) < first+10
            print('Dropped pulse control', p.stdout.strip())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Expected original private file and Repetier source directory')
    run(Path(sys.argv[1]), Path(sys.argv[2]))
