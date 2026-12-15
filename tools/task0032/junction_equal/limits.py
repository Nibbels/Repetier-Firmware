"""Extended numerical campaign for a junction-rates checkout.

Run from the checkout containing the unchanged independent queue fixture
and its targeted projection cases. The fast and reference paths both
consume the same synthetic boundary inputs. This is not linked AVR timing.
"""
from pathlib import Path
from hashlib import sha256
import tempfile,subprocess
src=Path('tests/task0032-queue-junction.py').resolve()
if not __debug__:
    raise RuntimeError('Assertions required')
assert sha256(src.read_bytes()).hexdigest()=='572641ce6a161a9ebe71aceecf0c42dc98dc9ec330764400079f730657432593'
s=src.read_text().split('with tempfile.TemporaryDirectory() as d:')[0]
ctx={'__file__':str(src)}
exec(compile(s,str(src),'exec'),ctx)
extra=r'''
    using namespace MotionNumericDomain;
    unsigned reviewed=0;
    PrintLine a;
    a.stepsRemaining=1;
    for (uint32_t m:{12u,3825u,9142u,31250u}){
        a.stepProfile.vMax=m;
        for (uint32_t r=11;r<m;++r){
            a.lookahead.accelerationPrim=r==11?62u:(r*r+1u)/2u;
            for(float inv:{floatFromBits(0x00800000),floatFromBits(0x00800001),1.f/75.f,1.f/60.f,1.f,floatFromBits(0x76800000),floatFromBits(0x76ffffff)}) {
                a.lookahead.invFullSpeed=inv;
                const float guess=(float(r)+1.f)/(m*inv);
                for(float join:{guess,nextafterf(guess,INFINITY),nextafterf(guess,0.f),1.f/inv}){
                    a.fullSpeed=join;
                    PrintLine p=a,n=a,a2=a;
                    referenceJunction(p,n);
                    const uint16_t out=MotionPlanner::limitJunction(a,a2,1);
                    assert(out==p.stepProfile.vEnd && a2.stepProfile.vStart==n.stepProfile.vStart);
                    ++reviewed;
                }
            }
        }
    }
    std::printf("%u projection boundary cases PASS\n",reviewed);
'''
assert ctx['cpp'].count('    projectionCases();')==1
program=ctx['cpp'].replace('    projectionCases();',extra+'    projectionCases();')
with tempfile.TemporaryDirectory() as d:
    build=Path(d)
    src=build/'test.cpp';exe=build/'test'
    src.write_text(program)
    subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror",
                "-fsanitize=undefined,float-cast-overflow","-fno-sanitize-recover=all",
                "-I","Repetier","-I","tools/task0032",str(src),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True,cwd=build)
