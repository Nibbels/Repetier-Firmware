"""Compare G0/G1 feedrate admission before and after the periodic wait.

Pass the reference then candidate Printer.cpp. Both use the same production
MotionNumericDomain.h. All non-feedrate gates and publication are stubs.
"""
from pathlib import Path
import subprocess
import sys
import tempfile


def admission(path, name):
    text = path.read_text()
    start = text.index("bool Printer::queueGCodeCoordinates(")
    end = text.index("} // queueGCodeCoordinates", start)
    body = text[start:end+1].replace("Printer::queueGCodeCoordinates", name)
    return body.replace("MotionNumericDomain::scaleFeedrate(", "countedScale(")


STUB = r"""
#include "MotionNumericDomain.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
#define PSTR(x) x
enum {X_AXIS,Y_AXIS,Z_AXIS,E_AXIS};
struct GCode {
    bool xyz, e, f;
    float F, X=1, Y=0, Z=0, E=1;
    bool hasNoXYZ() const { return !xyz; }
    bool hasX() const { return xyz; }
    bool hasY() const { return false; }
    bool hasZ() const { return false; }
    bool hasE() const { return e; }
    bool hasF() const { return f; }
};
struct MoveTarget {} moveTarget;
struct {bool relativeE(){return false;} bool relativeXYZ(){return false;}} gcodeModes;
enum class QueueMoveResult {Published, Rejected};
namespace Printer {float feedrate; int feedrateMultiply;}
using namespace Printer;
int nextM, calls, waits, errors;
float nextFeed, queued;
bool countedScale(float v,int m,float current,float& result){
    ++calls;
    return MotionNumericDomain::scaleFeedrate(v,m,current,result);
}
namespace PrintLine {
    bool waitForFreeLine(){
        ++waits; feedrateMultiply=nextM; feedrate=nextFeed;
        return true;
    }
}
namespace Com {void printErrorFLN(const char*){++errors;}}
bool isAnyScanRunning(){return false;}
bool bedCalibrationReady(){return true;}
bool areAxisHomed(){return true;}
bool isExtrusionAllowed(float){return true;}
bool gcodeExtrusionCalibrated(){return true;}
bool stageModalCoordinate(MoveTarget&,int,float,bool){return true;}
QueueMoveResult publishGCodeMove(MoveTarget&,bool,bool,float value){
    queued=value;
    return QueueMoveResult::Published;
}
"""

TEST = r"""
struct Outcome {bool ok; uint32_t modal, published; int attempted, rejected, scales;};
Outcome run(bool (*fn)(GCode*),GCode cmd,float current,int multiplier){
    feedrate=current; feedrateMultiply=multiplier;
    calls=waits=errors=0; queued=-1;
    bool ok=fn(&cmd);
    return {ok,MotionNumericDomain::bits(feedrate),MotionNumericDomain::bits(queued),
            waits,errors,calls};
}
int main(){
    unsigned n=0,saved=0;
    for(bool xyz:{false,true}) for(bool e:{false,true}) for(bool f:{false,true})
    for(float value:{-INFINITY,-1.f,-0.f,0.f,1.e-42f,0.25f,4500.f,FLT_MAX,INFINITY,NAN})
    for(int m:{0,25,100,500}) for(int next:{-1,0,25,100,500})
    for(float current:{0.f,10.f,NAN}) for(float updated:{-1.f,0.f,3.f,10.f,NAN}){
        nextM=next; nextFeed=updated;
        GCode cmd{xyz,e,f,value};
        const auto a=run(reference,cmd,current,m), b=run(candidate,cmd,current,m);
        assert(a.ok==b.ok && a.modal==b.modal && a.published==b.published);
        assert(a.attempted==b.attempted && a.rejected==b.rejected);
        const bool reuse=a.attempted && f && value>0 && next==m;
        assert(b.scales==a.scales-int(reuse));
        ++n; saved+=reuse;
    }
    assert(saved);
    printf("%u feedrate cases, %u avoided repeat calculations\n",n,saved);
}
"""

if __name__ == '__main__':
    old, new = map(Path, sys.argv[1:])
    code = STUB + admission(old, 'reference') + '\n' + admission(new, 'candidate') + TEST
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp)/'feed'
        subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-I', str(old.parent),
                        '-x', 'c++', '-', '-o', str(binary)], input=code, text=True, check=True)
        subprocess.run([binary], check=True)
