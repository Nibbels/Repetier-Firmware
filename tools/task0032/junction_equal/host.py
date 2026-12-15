"""Private host-only comparison. python3 -B host.py path/to/paired
Uses upstream junction fixture, original anchored checked oracle and negative controls.
Compiles temporary native tests only, unrelated to AVR timing.
"""
import os,sys,subprocess,tempfile,hashlib
from pathlib import Path
assert __debug__
root=Path(sys.argv[1]).resolve()
wd=Path(__file__).resolve().parent
os.chdir(wd)
os.environ['TMPDIR']=str(wd)
tempfile.tempdir=str(wd)
sys.dont_write_bytecode=True
fixture=root/'tests/task0032-queue-junction.py'
code=fixture.read_text()
needle='actual=source[source.index("void MotionPlanner::unfittedRampSteps("):]'
assert code.count(needle)==1
splice='''    if (equalRate(join,from.invFullSpeed,to.invFullSpeed,
        previous.stepProfile.vMax,next.stepProfile.vMax,
        from.accelerationPrim,to.accelerationPrim,previousSteps,uint32_t(next.stepsRemaining),entryRate)){
        next.stepProfile.vStart=entryRate;
        return entryRate;
    }
'''
line='    uint16_t exitRate, entryRate;'
assert (root/'Repetier/MotionPlanner.cpp').read_text().count(line)==1
inject='actual='+repr('#include "'+str(wd/'equal.h')+'"\n')+'+actual.replace('+repr(line)+','+repr(line+'\n'+splice)+')'
code=code.replace(needle,needle+'\n'+inject)
# Add an identical-projection campaign, plus a reversed vector to keep the jump guard material.
# Keep the original randomized 20k preparations and all interleavings and mutation controls.
key='    assert(nonzero>500 && changedPrimary>500);'
assert code.count(key)==1
more='''
    for(unsigned i=0;i<20000;++i){
        Geometry a{{int32_t(1+rng()%80),int32_t(rng()%5),0,int32_t(rng()%5)}}, b=a;
        if(i%3==0)b.steps[0]=-a.steps[0];
        if(i%5==0)b.steps[1]=-a.steps[1];
        if(i%7==0)b.steps[2]=a.steps[2]=1;
        const uint16_t maximum=uint16_t(1+rng()%31250);
        const uint32_t acc=62+rng()%500000;
        PrintLine x=make(a,maximum,acc),y=make(b,maximum,acc),xx=x,yy=y;
        referenceJunction(xx,yy);
        const auto out=MotionPlanner::limitJunction(x,y,uint32_t(x.stepsRemaining));
        assert(out==xx.stepProfile.vEnd && y.stepProfile.vStart==yy.stepProfile.vStart);
        assert(!y.stepProfile.vEnd && !x.stepProfile.vEnd);
    }
    std::puts("20000 equal projections including turns, X/Z and E guards PASS");
'''
code=code.replace(key,key+more)
exec(compile(code,str(fixture),'exec'),{'__file__':str(fixture),'__name__':'__main__'})
src=(root/'tools/task0032/motion-domain-replay.cpp').read_text()
a=src.index('    std::mt19937 restRng(')
b=src.index('    // Compare the simplified domain',a)
part=src[a:b]
needle='        assert(bits(cap)==bits(old) && rate==quantizedProfileRate(old,inv,maximum));'
assert part.count(needle)==1
part=part.replace(needle,needle+'''
        uint16_t predicted=0xdead;
        const bool ok=equalRate(requested,inv,inv,maximum,maximum,accel,accel,steps,steps,predicted);
        if(ok) {
            assert(predicted==rate);
            ++fast;
            if(cap!=requested)++clipped;
        }else{assert(predicted==0xdead);++fallback;}
        uint16_t other=0xdead;
        const float second=limitRestProfileSpeed(cap,inv,maximum,accel,steps,other);
        assert(bits(second)==bits(cap) && rate==other);
        const uint64_t limit=2ULL*accel*steps;
        const unsigned int q=quantizedProfileRate(requested,inv,maximum);
        const uint16_t direct=limit>=uint64_t(q)*q ? q : floorEnergyRoot(uint32_t(limit));
        assert(rate==direct);
''')
head='''#include "equal.h"
#include "junction-reference.h"
#include <cassert>
#include <random>
#include <cstdio>
#include <cstdint>
int main(){
    using namespace MotionNumericDomain;
    unsigned fast=0,clipped=0,fallback=0;
'''
tail='''
    std::printf("guarded candidate accepted %u incl %u clipped, original fallback %u\\n", fast,clipped,fallback);
    // Non-domain, signed zero, unordered values, overflow and accidental partial matches.
    unsigned refused=0;
    auto no=[&](float j,float a,float b,uint16_t x,uint16_t y,uint32_t c,uint32_t d,uint32_t n,uint32_t m){
        uint16_t out=0xbeef;
        assert(!equalRate(j,a,b,x,y,c,d,n,m,out)&&out==0xbeef);++refused;
    };
    for(uint32_t word:{0u,0x80000000u,0xff800000u,0x7f800000u,0x7fc00000u,0x7fa00000u,
                       0xffc00001u,0xbf800000u,1u,0x7f7fffffu}){
        float f=floatFromBits(word);
        no(f,1,1,31250,31250,62,62,1,1);
        no(1,f,f,31250,31250,62,62,1,1);
    }
    no(1,1,nextafterf(1,0),100,100,62,62,1,1);
    no(1,1,1,100,101,62,62,1,1);
    no(1,1,1,100,100,62,63,1,1);
    no(1,1,1,100,100,62,62,1,2);
    no(1,1,1,0,0,62,62,1,1);
    no(1,1,1,31251,31251,62,62,1,1);
    no(1,1,1,100,100,61,61,1,1);
    no(1,1,1,100,100,1023999968u,1023999968u,1,1);
    no(1,1,1,100,100,62,62,0,0);
    no(1,1,1,100,100,62,62,0x80000000u,0x80000000u);
    // Finite target projection, but denominator for a possible witness overflows.
    no(0x1p-120f,0x1p120f,0x1p120f,31250,31250,62,62,1,1);
    unsigned edges=0;
    for(uint32_t max:{12u,13u,3824u,3825u,9142u,31250u}){
      for(uint32_t acc:{62u,72u,228570u,1023999967u})for(uint32_t n:{1u,2u,32u,0x7fffffffu}){
        uint64_t e=2ULL*acc*n;
        float rate=e<uint64_t(max)*max?float(floorEnergyRoot(uint32_t(e)))+1.f:float(max);
        for(float inv:{1.f,1.f/60.f,1.f/37.1f,0x1p-120f,0x1p100f}){
            float guess=rate/(max*inv);
            for(float j:{guess,nextafterf(guess,INFINITY),nextafterf(guess,0.0f)}){
                uint16_t out=0;
                bool ok=equalRate(j,inv,inv,max,max,acc,acc,n,n,out);
                auto cap=Task0032Reference::referenceProfileSpeed(0.f,j,inv,max,acc,n);
                assert(ok && out==quantizedProfileRate(cap,inv,max));++edges;
            }
        }
      }
    }
    std::printf("%u guarded rejections and %u crossover cases PASS\\n",refused,edges);
}
'''
with tempfile.TemporaryDirectory() as work:
    src=Path(work)/'rest.cpp';out=Path(work)/'rest'
    src.write_text(head+part+tail)
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O2','-ffp-contract=off',
       '-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all','-I',wd,
       '-I',root/'Repetier','-I',root/'tools/task0032',src,'-o',out],check=True)
    subprocess.run([out],check=True,cwd=work)
