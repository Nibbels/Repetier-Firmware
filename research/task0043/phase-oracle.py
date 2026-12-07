"""Independent phase oracle for the abstract staged ADC control.

Uses the already compiled actual-source staged-adc consumer. This does not
simulate physical flow or reproduce the real motion executor. The independent
1ms service lattice fixes a known 129ms publication cadence for this fixture.
"""
import hashlib
import pathlib
import re
import subprocess
import sys
import tempfile
pattern=re.compile(r'Task0043 staged ADC phase: delayMs=(\d+) first=(\d+),(\d+),(\d+) longest=(\d+),(\d+),(\d+) firstUs=(\d+),(\d+),(\d+) faults=(\d+) PASS\n')

def trace(root, quality):
    pending=lead=base=forward=reverse=owner=credit=0
    rows=['S 0 0 0 0 0 0 0 0 0']
    snapshots=[(0,0,0,0,0)]
    for ms in range(1,7201):
        stage=(ms-1)//2400+1
        if ms==3500:owner+=1
        target=(ms//20)%2
        if target!=lead:
            delta=target-lead;lead=target;pending+=delta
            rows.append(f'A {delta} {pending} {lead}')
        credit+=420 if stage==2 else (100 if quality and 400<=ms<850 else 210)
        if credit>=1000:
            credit-=1000;base+=1;pending+=1
            rows.append(f'A 1 {pending} {lead}')
        while pending:
            if pending>0:pending-=1;forward+=1
            else:pending+=1;reverse+=1
            rows.append(f'Q {pending} {lead}')
        rows.append(f'S {ms*16000} {stage} {pending} {lead} {base} 0 {forward} {reverse} {owner}')
        snapshots.append((stage,base,forward,reverse,owner))
    p=root/f'abstract-{int(quality)}.txt';p.write_text('\n'.join(rows)+'\n')
    return p,snapshots

def expected(snapshots,phase):
    labels=[0]+[s[0] if s[4]==snapshots[i-1][4] else 0 for i,s in enumerate(snapshots[1:],1)]
    age=[0]
    for i in range(1,len(labels)):
        age.append(age[-1]+1 if labels[i]==labels[i-1] else 1)
    required={i:[] for i in (1,2,3)}; accepted={i:set() for i in (1,2,3)}
    # The 1ms synthetic service schedule and the model's 125ms conversion
    # produce configure/read/trigger at delay+0/1/2, then a 129ms cadence.
    starts=range(phase+2,7201,129)
    for ix,a in enumerate(starts):
        stage=labels[a]
        if stage==0 or age[a]<250:continue
        required[stage].append(ix)
        b=a+129
        if b>7200 or any(v!=stage for v in labels[a:b+1]):continue
        first,last=snapshots[a],snapshots[b]
        base=last[1]-first[1];net=last[2]-first[2]-last[3]+first[3]
        lo,hi=(1350,1650) if stage==2 else (675,825)
        if all(lo*280*(129000+4)<=p*10**9<=hi*280*(129000-4) for p in (base,net)):
            accepted[stage].add(ix)
    first=[];longest=[];offset=[]
    for stage in (1,2,3):
        req=required[stage];acc=accepted[stage]
        n=0
        for k,ix in enumerate(req[:4]):
            if ix not in acc or k and ix!=req[k-1]+1:break
            n+=1
        first.append(n)
        longest.append(max((len(run) for run in runs(sorted(acc))),default=0))
        offset.append((phase+2+req[0]*129)*1000 if req else 0)
    return (phase,*first,*longest,*offset,0)

def runs(xs):
    run=[]
    for x in xs:
        if run and x!=run[-1]+1:yield run;run=[]
        run.append(x)
    if run:yield run

def verify(exe, root):
    root=pathlib.Path(root)
    for quality in (False,True):
        p,s=trace(root,quality)
        first=any4=0;rows=[]
        for phase in range(125):
            line=subprocess.check_output([str(exe),str(p),str(phase)],text=True,timeout=30)
            m=pattern.fullmatch(line);assert m,line
            actual=tuple(map(int,m.groups()));exp=expected(s,phase)
            assert actual==exp,(quality,phase,actual,exp)
            first+=min(actual[1:4])==4;any4+=min(actual[4:7])>=4;rows.append(line)
        d=''.join(rows).encode();(root/f'abstract-{int(quality)}-phases.txt').write_bytes(d)
        result=f'qualityMiss={int(quality)} phases=125 allFirst={first} allAny={any4} sha256={hashlib.sha256(d).hexdigest()} PASS'
        assert any4==125 and first==(0 if quality else 125)
        print(result,flush=True)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit("usage: phase-oracle.py /path/to/compiled/staged-adc")
    with tempfile.TemporaryDirectory(prefix="rfx-task0043-phase-oracle-") as temp:
        verify(pathlib.Path(sys.argv[1]).resolve(),temp)
