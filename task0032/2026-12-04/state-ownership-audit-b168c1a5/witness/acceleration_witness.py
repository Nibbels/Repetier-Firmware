"""Exercise both exact M201/M202 implementations. Supply the two repository roots."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("baseline", type=Path)
parser.add_argument("candidate", type=Path)
args = parser.parse_args()
prelude=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include "MotionNumericDomain.h"
#define PSTR(x) x
enum {X_AXIS,Y_AXIS,Z_AXIS,E_AXIS};
struct GCode {
    int M; uint16_t params;
    float X,Y,Z,E;
    METHODS
};
namespace Com {
  const char* message=nullptr;
  void printErrorFLN(const char* x) { assert(!message);message=x; }
}
struct Printer {
    static float maxAccelerationMMPerSquareSecond_[4], maxTravelAccelerationMMPerSquareSecond_[4], resolution;
    static unsigned refreshes;
    static float stepsPerMm(unsigned axis) {assert(axis==3);return resolution;}
    static void setPrintAcceleration(unsigned a,float v) {maxAccelerationMMPerSquareSecond_[a]=v;}
    static void setTravelAcceleration(unsigned a,float v) {maxTravelAccelerationMMPerSquareSecond_[a]=v;}
    static void setAccelerationFromGCode(GCode*);
    static void updateDerivedParameter(){++refreshes;}
};
float Printer::maxAccelerationMMPerSquareSecond_[4],Printer::maxTravelAccelerationMMPerSquareSecond_[4];
float Printer::resolution;
unsigned Printer::refreshes;
'''
post=r'''
void dispatch(GCode* com){switch(com->M){DISPATCH}}
int main() {
    unsigned good=0,bad=0;
    const auto inf=std::numeric_limits<float>::infinity(),nan=std::numeric_limits<float>::quiet_NaN();
    const float special[]={-inf,nan,inf,-100,0,4,5,50,100,1753,6000,6001,1023999936.f,1024000000.f};
    for(float resolution : {1.f,100.f,1280.f}){
        Printer::resolution=resolution;
        for(int m: {201,202})for(unsigned mask=0;mask<16;++mask)
        for(unsigned axis=0;axis<4;++axis)for(float special_value:special) {
            float v[]={335,1326,85,100};
            v[axis]=special_value;
            GCode cmd{m,static_cast<uint16_t>(mask<<3),v[0],v[1],v[2],v[3]};
            float want[2][4]={{12,16,92,42},{19,86,44,2}};
            memcpy(Printer::maxAccelerationMMPerSquareSecond_,want[0],sizeof(want[0]));
            memcpy(Printer::maxTravelAccelerationMMPerSquareSecond_,want[1],sizeof(want[1]));
            Printer::refreshes=0;Com::message=nullptr;
            bool valid=true;
            for(unsigned a=0;a<4;++a)if(mask&(1<<a)){
                if (a<3)valid&=std::isfinite(v[a]);
                else valid&=std::isnormal(v[a])&&v[a]>0&&v[a]*resolution>=62.0f&&v[a]*resolution<1024000000.0f;
            }
            if(valid) {
                for(unsigned a=0;a<4;++a)if(mask&(1<<a)){
                    const float min=a==2?ACCELERATION_MIN_Z:ACCELERATION_MIN_XY, max=a==2?ACCELERATION_MAX_Z:ACCELERATION_MAX_XY;
                    want[m==202][a]=a==3?v[a]:v[a]<min?min:v[a]>max?max:v[a];
                }
                ++good;
            }else ++bad;
            dispatch(&cmd);
            assert(memcmp(Printer::maxAccelerationMMPerSquareSecond_,want[0],sizeof(want[0]))==0);
            assert(memcmp(Printer::maxTravelAccelerationMMPerSquareSecond_,want[1],sizeof(want[1]))==0);
            assert(Printer::refreshes==unsigned(valid));
            if(valid)assert(!Com::message);
            else {assert(Com::message);assert(!strcmp(Com::message,m==201?"M201: invalid acceleration":"M202: invalid acceleration"));}
        }
    }
    printf("%u accepted, %u rejected, %u total.\n",good,bad,good+bad);
}
'''
def function(src,key):
    start=src.index(key);pos=src.index('{',start);depth=1;end=pos+1
    while depth:
        depth+=(src[end]=='{')-(src[end]=='}');end+=1
    return src[start:end]
for root,candidate in ((args.baseline,False),(args.candidate,True)):
    fw=root.resolve()/"Repetier"
    ui=(fw/"Configuration.h").read_text()
    hal=(fw/"HAL.h").read_text()
    cfg="\n".join(re.search(r"^#define "+n+r"\s+\d+",ui,re.M)[0] for n in ("ACCELERATION_MIN_XY","ACCELERATION_MAX_XY","ACCELERATION_MIN_Z","ACCELERATION_MAX_Z"))
    macros=re.search(r"^#define constrain\(.*$",hal,re.M)[0]
    h=(fw/"GCode.h").read_text()
    methods="\n".join(function(h,f"inline bool has{a}()") for a in "XYZE")
    source=(fw/"GCodeMotion.cpp").read_text()
    handlers=(function(source,"void Printer::setAccelerationFromGCode(") if candidate else
              "\n".join(function(source,name) for name in ("static bool validAccelerationCommand(","void setPrintAcceleration(","void setTravelAcceleration(")))
    dispatch=(fw/"GCodeCommands.cpp").read_text().split("    case 201:",1)[1].split("    case 220:",1)[0]
    with TemporaryDirectory() as tmp:
        cpp=Path(tmp)/"witness.cpp";out=Path(tmp)/"run"
        cpp.write_text("#include <cmath>\n#include <initializer_list>\n"+prelude.replace("METHODS",methods)+cfg+"\n"+macros+"\n"+handlers+"\n"+post.replace("DISPATCH","case 201:"+dispatch))
        subprocess.run(["c++","-std=c++11","-O2","-Wall","-Wextra","-Werror","-I",str(fw),str(cpp),"-o",str(out)],check=True)
        print(root,subprocess.check_output([out],text=True).strip())
