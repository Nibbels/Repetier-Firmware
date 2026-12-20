"""Private post-startup G1/G92 sample. Supply sample, #2946 root, Y replay script.
The ideal duration follows the programmed F with instantaneous speed changes.
The second model adds unmodified host StepExecutor slot requests at queue depth
40, excluding inactive waits. Neither measures wire, ACK or physical execution.
"""
from bisect import bisect_left
from functools import reduce
from itertools import accumulate
from math import isqrt, sqrt
from operator import xor
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

PS=10**12
BYTE=PS//20000
TICK=PS//16000000

def requests(sample,root,harness):
    m=runpy.run_path(str(harness))
    build=m['build']
    events=m['EVENTS']
    # The delay returned at an activation/previous slot belongs to the NEXT
    # primary step, including repeat and seamless successor transitions.
    for a,b in (
        ('auto tick=[&](){','unsigned requested=0;\nauto tick=[&](){'),
        ('    settleECompare();','    requested=unsigned(delay);\n    settleECompare();'),
        ('            for(int k=1;k<=n;k++) {','            uint64_t ticks=0;\n            for(int k=1;k<=n;k++) {'),
        ('                tick();','                assert(requested>=512);ticks+=requested;\n                tick();'),
        ('            const unsigned turn=', '            std::printf("%d %llu\\n",currentLine,(unsigned long long)ticks);\n            const unsigned turn=')):
        events=m['once'](events,a,b)
    build.__globals__['EVENTS']=events
    data=m['inputs'](sample) # Includes the full private input hash check.
    with tempfile.TemporaryDirectory() as work:
        exe=build(root.resolve(),Path(work),m['PRINTER'][1],events=True)
        result=subprocess.run([exe,'queue-grid'],input=b'40 0\n'+data,stdout=subprocess.PIPE,check=True)
    table=dict(tuple(map(int,x.split())) for x in result.stdout.splitlines())
    assert len(table)==320283
    return table

def rows(sample,delays):
    pos=[0]*4
    n=0
    for i,line in enumerate(sample.read_text().splitlines(),1):
        raw=line.split(';',1)[0].strip()
        if not raw: continue
        c,*args=raw.split()
        if c not in ('G1','G92'):
            assert i<=8250 or i>339139
            continue
        p={x[0]:x[1:] for x in args}
        if 'F' in p: f=int(p['F'])
        start=pos[:]
        for j,k in enumerate('XYZE'):
            if k not in p: continue
            num,_,frac=p[k].partition('.')
            assert len(frac)<=4
            pos[j]=int(num+frac.ljust(4,'0'))
        if i<=8250: continue
        n+=1
        sq=sum((a-b)**2 for a,b in zip(start[:3],pos[:3]))
        q=(sq or (start[3]-pos[3])**2) if c=='G1' else 0
        # Exact lower duration in ps, less than one ps lost per frame.
        ideal=isqrt(q*(60*PS//10000)**2)//f
        # BinaryFrame.h: flags, N, G, checksum + 4 per explicit float.
        # V2 adds one extra flag word and a wider G. No text or extensions.
        v1=7+4*len(p)
        text=f'N{n} {raw}'.encode('ascii')
        asc=len(text)+len(str(reduce(xor,text)))+2 # *decimal XOR then LF
        assert asc<=96 and set(p)<=set('XYZEF')
        yield i,ideal,delays.get(i,0)*TICK,v1,v1+3,asc,sqrt(sq)/10000

def longest(prefix,lines,expected):
    # For every right endpoint choose the earliest eligible left endpoint.
    # This includes zero-duration commands. Check ALL longer windows via
    # running prefix maxima and ensure outward rounding cannot flip a result.
    maxima=list(accumulate(prefix,max))
    length=i=j=0
    for end,v in enumerate(prefix):
        start=bisect_left(maxima,v)
        if end-start>length: length,i,j=end-start,start,end
    assert length==expected and prefix[i]-prefix[j]>=length
    gap=min(prefix[end]-maxima[end-length-1] for end in range(length+1,len(prefix)))
    assert gap>0
    return length,lines[i],lines[j-1],round(gap/BYTE,4)

def check(sample,root,harness):
    table=requests(sample,root,harness)
    line,ideal,requested,v1,v2,ascii_,d=zip(*rows(sample,table))
    assert len(line)==319466 and (line[0],line[-1])==(8252,339139)
    i=bisect_left(line,317509)
    j=bisect_left(line,317916)
    assert j-i==256 and sum(bool(x) for x in requested[i:j])==251
    print('mixed mm',sum(d[i:j]),'ideal s',sum(ideal[i:j])/PS,'slot s',sum(requested[i:j])/PS)
    for label,seq,want in [('V1',v1,(19,2)),('V2',v2,(23,2)),('ASCII',ascii_,(377,9))]:
        b=list(accumulate(seq,initial=0))
        n=b[j]-b[i]
        print(label,'bytes',n,'20k s',n/20000)
        for t,expected in zip((ideal,requested),want):
            a=list(accumulate(t,initial=0))
            peak=max(range(len(line)-255),key=lambda x:(b[x+256]-b[x])/(a[x+256]-a[x]))
            # A window fits 20k demand iff ending time excess is at most starting excess.
            diff=[x-y*BYTE for x,y in zip(a,b)]
            print('longest',longest(diff,line,expected),'peak256',line[peak],line[peak+255],
                  round(PS*(b[peak+256]-b[peak])/(a[peak+256]-a[peak]),3),
                  'selected',round(PS*n/(a[j]-a[i]),3))
        # Healthy command publication precedes ACK. Count the dispatching
        # command in FIFO. Even if every motion slot contains a repeat,
        # at most 2*40+2 admitted G1 can be unfinished.
        moves=[x for x in requested[i:j] if x]
        assert sum(moves[:-82])==17697699*TICK
        p=bisect_left(b,b[j]-127,lo=i,hi=j+1)
        need=sum(bool(x) for x in requested[i:p])-82
        print('at least retired by last ACK / RX under credit 127',len(moves)-82,need,
              'slot s',sum(moves[:-82])/PS,sum(moves[:need])/PS)

if __name__=='__main__':
    if not __debug__: raise SystemExit('Assertions required')
    check(*map(Path,sys.argv[1:]))
