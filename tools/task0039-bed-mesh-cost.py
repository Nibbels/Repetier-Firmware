#!/usr/bin/env python3
"""Compare exact current and preceding C10 mesh weighting on isolated AVR.

No printer peripherals or physical scan. Extract the actual candidate
function, reconstruct ONLY the previous clamp expression at a guarded anchor.
"""
import argparse
import json
from pathlib import Path
import re
import runpy
import tempfile

ROOT=Path(__file__).resolve().parents[1]
M=runpy.run_path(str(ROOT/"tools/task0039-math-candidates.py"))
A=runpy.run_path(str(ROOT/"tools/task0039-ascii-candidates.py"))
run=M["run"]

def fixture():
    source=(ROOT/"Repetier/BedMesh.cpp").read_text()
    first = source.index("BedMesh::ZOffsetResult WorkingBedMesh::applyZOffset(")
    last = source.index("void WorkingBedMesh::finishZOffset()", first)
    s = source[first:last].replace("WorkingBedMesh::", "").replace("BedMesh::", "")
    s = s.replace("lastIndex_", "g_uZMeshMax").replace("cells_", "g_ZCompensationMesh")
    anchor="const float xy_weight = squared >= 1.0f ? 0.0f : 1.0f - sqrtf(squared);"
    assert s.count(anchor)==1
    old=s.replace(anchor,"""float xy_weight = 1.0f - sqrtf(squared);
                if (xy_weight < 0.0f) xy_weight = 0.0f;
                if (xy_weight > 1.0f) xy_weight = 1.0f;""")
    def fn(text,name):
        return text.replace("ZOffsetResult applyZOffset(","__attribute__((noinline,noclone)) ZOffsetResult "+name+"(")
    return M["PREFIX"]+r"""
enum {X_AXIS,Y_AXIS};
struct ZOffsetScanPoint {uint8_t x,y;};
struct ZOffsetResult {bool overflow,tooHigh,aboveZero;};
namespace RMath {inline int max(int a,int b){return a>b?a:b;}}
uint8_t g_uZMeshMax[2];
int16_t g_ZCompensationMesh[32][32],reference[32][32];
"""+fn(old,"before")+fn(s,"after")+r"""
static void reset() {
    for(uint8_t x=1;x<=g_uZMeshMax[0];++x)
        for(uint8_t y=1;y<=g_uZMeshMax[1];++y)
            g_ZCompensationMesh[x][y]=int16_t(-30000+long(x)*313+long(y)*127);
}
int main() {
    cli();fixture_id=7;uint8_t c=0;
    const uint8_t dims[][2]={{3,3},{7,6},{13,14},{26,29},{31,31}};
    const float gradients[]={0.0f,0.5f,1.0f};
    const long offsets[]={-65535L,65535L};
    for(uint8_t d=0;d<5;++d)for(uint8_t center=0;center<2;++center)
        for(uint8_t g=0;g<3;++g)for(uint8_t sign=0;sign<2;++sign) {
            g_uZMeshMax[0]=dims[d][0];g_uZMeshMax[1]=dims[d][1];
            ZOffsetScanPoint point{uint8_t(center?(dims[d][0]+1)/2:1),uint8_t(center?(dims[d][1]+1)/2:1)};
            queue_depth=c++;
            reset();mark(1);const auto a=before(offsets[sign],point,gradients[g],-100);mark(129);
            memcpy(reference,g_ZCompensationMesh,sizeof(reference));
            reset();mark(2);const auto b=after(offsets[sign],point,gradients[g],-100);mark(130);
            require(a.overflow==b.overflow && a.tooHigh==b.tooHigh && a.aboveZero==b.aboveZero);
            require(memcmp(reference,g_ZCompensationMesh,sizeof(reference))==0);
        }
    mark(255);while(true){}
}
"""

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--compiler",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);cc=a.compiler.resolve()
    assert "7.3.0" in run([cc,"--version"]).splitlines()[0]
    elf,nm,resources=A["compile_"](cc,out,"mesh",fixture())
    syms={m[2]:int(m[1],16)-0x800000 for m in re.finditer(r"^([0-9a-f]+)\s+[0-9a-f]+\s+\w\s+(phase|fixture_id|queue_depth)$",nm,re.M)}
    assert len(syms)==3
    with tempfile.TemporaryDirectory() as d:
        runner=Path(d)/"simavr"
        run(["cc","-O2",M["RUNNER"],"-lsimavr","-lelf","-o",runner])
        trace=run([runner,elf,*[hex(syms[k]) for k in ("phase","fixture_id","queue_depth")]])
    (out/"markers.csv").write_text(trace)
    events=[list(map(int,l.split(",")[1:])) for l in trace.splitlines() if l.startswith("E,")]
    assert len(events)==60*4+1 and events[-1][-1]==255
    rows=[]
    for i in range(60):
        a,b,c,d=events[4*i:4*i+4]
        assert [x[-1] for x in (a,b,c,d)]==[1,129,2,130]
        assert all(x[1:3]==[7,i] for x in (a,b,c,d))
        rows.append(dict(dimensions=[(3,3),(7,6),(13,14),(26,29),(31,31)][i//12],
            anchor="center" if i%12>=6 else "corner",gradient=[0,0.5,1][(i%6)//2],
            offset=[-65535,65535][i%2],beforeCycles=b[0]-a[0],afterCycles=d[0]-c[0],
            savedCycles=b[0]-a[0]-d[0]+c[0]))
    report=dict(scope="isolated AVR actual-source function comparison; not whole firmware WCET",cases=rows,resources=resources)
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
