"""RF2000 #2952. Host-side 0.2 mm XEF geometry. The 40 B case is arithmetic only.
Usage: python3 -B task0032-x-history.py CHECKOUT X_BUDGET_SCRIPT Y_QUEUE_SCRIPT
Requires the separate audited 318-cycle prefix for this exact image.
"""
from pathlib import Path
from hashlib import sha256
import struct
import subprocess
import sys
import tempfile

def verify_widths(root, work):
    source = r"""
#include <cassert>
#include <cstdio>
#include "BinaryFrame.h"
int main() {
    unsigned char frame[22];
    for(int n=0;n<800;++n) for(int width=19;width<=22;width+=3) {
        assert(fread(frame,1,width,stdin)==unsigned(width));
        assert(BinaryFrame::size(frame)==width && BinaryFrame::validChecksum(frame,width));
        frame[width-1]^=1;
        assert(!BinaryFrame::validChecksum(frame,width));
    }
    assert(getchar()==EOF);
}
"""
    wire=bytearray()
    for i in range(1,801):
        args=(14+i,1,i/5,i/80,6000)
        for payload in (struct.pack('<HHBfff',0x1cd,*args),struct.pack('<HHHHfff',0x11cd,0,*args)):
            a=b=0
            for byte in payload:
                a=(a+byte)%255
                b=(b+a)%255
            wire.extend(payload+bytes((a,b)))
    exe=work/'wire'
    subprocess.run(['g++','-std=c++14','-I',root/'Repetier','-x','c++','-','-o',exe],input=source.encode(),check=True)
    subprocess.run([exe],input=wire,check=True)
    print('V1/V2',19,22,'valid=1600 damaged=1600',sha256(wire).hexdigest(),flush=True)

def build(root, budget, harness, work):
    assert sha256(budget.read_bytes()).hexdigest()=='f9ce50a77605d4bf2ee7852c5ce7f20a6be84e9416fbba7eab44b380aef4cee4'
    # Reuse just the source-pinned diagnostic fixture. Change the synthetic
    # feed, targets and expected positions. Leave every firmware file intact.
    src=budget.read_text().split('def measure(')[0]
    for old,new in [
        ('if(currentLine>=79) assert(requested>=1401);','if(currentLine>=79) assert(requested>=1051);'),
        ('g1*19000u/unsigned(drop)','g1*unsigned(drop)/20000u'),
        ('g1==2560','g1==800'),('float(g1)*scale[0]/16','float(g1)*scale[0]/5'),
        ('int(g1/256)*280','int(g1*7/2)'),
        ('!extrusionPlanner.stepRemainder()', 'std::fabs(extrusionPlanner.stepRemainder())<0.005f'),
        ('1422+done[0]-10','1402+done[0]-30')]:
        assert src.count(old)==1
        src=src.replace(old,new)
    scope={}
    exec(src,scope)
    return scope['assemble'](root,harness,work)

def series(exe,count,width):
    # Width selects only the estimator clock. Zero is ideal immediate refill.
    payload=f'40 {width*1000}\n'+''.join(f'{i+14} 1 0 {i/5} 0 0 1 {i/80} 6000\n' for i in range(1,count+1))
    out=subprocess.check_output([exe,'queue-grid'],input=payload.encode())
    rows=[tuple(map(int,r.split())) for r in out.splitlines()]
    assert len(rows)==count
    for i,(line,n,e,d,cap,start,end,grid,second,ticks,join) in enumerate(rows,1):
        assert line==i+14
        if 64<i<=max(192,count-90):
            assert n in (30,31) and e in (3,4) and d==40 and cap==15238
            assert grid and join and ticks==1051*n
    return rows

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    root,budget,harness=(Path(f).resolve() for f in sys.argv[1:])
    with tempfile.TemporaryDirectory() as d:
        verify_widths(root,Path(d))
        exe=build(root,budget,harness,Path(d))
        reference=series(exe,800,0)
        for width in (0,19,22,40):
            assert series(exe,256,width)[64:192]==reference[64:192]
            assert series(exe,800,width)[64:-90]==reference[64:-90]
        mid=reference[64:192]
        slots=sum(r[1] for r in mid)
        ticks=sum(r[9] for r in mid)
        assert slots==3901 and ticks==4099951
        rate=16_000_000*128/ticks
        print('N79..206',slots,ticks,round(rate,3),[round(rate*w,2) for w in (19,22,40)])
        # 127 B credit, two FIFO entries, one in flight, 40 paired slots.
        # Discard all seams even if successive segment starts are anchored.
        assert (127+18)//19+2+1+2*40==90
        full=reference[64:-90]
        gaps=sum(r[1]-1 for r in full)
        assert len(full)==646 and gaps==19042
        assert gaps*1051>800*22*800
        assert gaps*1051<800*40*800<gaps*(1051+318)
        print('conditional only, no segment seams',gaps,gaps*1051,gaps*(1051+318))
