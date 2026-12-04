"""Select an original 244-frame XY benchmark; optional coordinate-bearing inputs stay private."""
from collections import Counter,deque
from hashlib import sha256
import argparse,json,struct
from pathlib import Path
from job_input import JOB_SHA,f32,host,pack_g1,read_job,records,sample_e

def select(raw,n):
    scale=f32(4.761875*32)
    def steps(v):return int(f32(v*scale)+.5)
    modal={};base_e=rem=0.;window=deque();total=examined=0;best=None
    for line,cmd,fields in records(raw):
        previous=modal.copy();carry=rem;e=0
        if cmd==b'G92':
            assert set(fields)=={b'E'}
            base_e=host(fields[b'E']);modal[b'E']=base_e
        if cmd==b'G1':
            modal.update({k:host(v) for k,v in fields.items()})
            if b'E' in fields:
                e,rem=sample_e(base_e,modal[b'E'],rem)
                base_e=modal[b'E']
        if (cmd!=b'G1' or not {b'X',b'Y'}<=set(fields)<={b'X',b'Y',b'E',b'F'}
            or set(previous)!={b'X',b'Y',b'Z',b'E',b'F'} or e<0):
            window.clear();total=0;continue
        prim=max(abs(steps(previous[k])-steps(modal[k])) for k in (b'X',b'Y'))
        if not prim or prim<e:
            window.clear();total=0;continue
        window.append((line,fields,previous,carry,prim,e))
        total+=prim
        if len(window)>n:total-=window.popleft()[4]
        if len(window)==n:
            examined+=1
            if best is None or total<best[0]:best=(total,list(window))
    assert best
    total,win=best
    frames=[pack_g1(row[1],i+1) for i,row in enumerate(win)]
    rawfields=b'\n'.join(b'G1 '+b' '.join(k+v for k,v in row[1].items()) for row in win)
    p=win[0][2];carry=win[0][3]
    modal_block=struct.pack('<6f',*[p[k] for k in (b'X',b'Y',b'Z',b'E',b'F')],carry)
    result=dict(sourceJobSHA256=JOB_SHA,mode='binary-v2',frameCount=n,selection='minimum sum of primary slots, tie earliest',
        qualifyingNativeWindows=examined,firstLine=win[0][0],lastLine=win[-1][0],initialFractionalSteps=carry,
        initialFractionalStepsBinary32LE=struct.pack('<f',carry).hex(),startingModalAndCarrySHA256=sha256(modal_block).hexdigest(),
        strippedOriginalCommandsSHA256=sha256(rawfields).hexdigest(),numberedWireSHA256=sha256(b''.join(frames)).hexdigest(),
        wireBytes=sum(map(len,frames)),classesByFrameSize=Counter(map(len,frames)),
        quantizedPrimarySlots=total,nominalExtrusionSteps=sum(row[5] for row in win),
        primaryRateRequiredFor20000AcknowledgedInputBytesPerSecond=20000*total/sum(map(len,frames)),
        internalPrimaryIntervals=sum(max(0,row[4]-1) for row in win),
        internalOnlyLowerClocks=512*sum(max(0,row[4]-1) for row in win))
    private=dict(modal={k.decode():p[k] for k in p},carry=carry,
                 sourceLines=[row[0] for row in win],wireHex=b''.join(frames).hex())
    return result,private

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','aggregate'):p.add_argument(name,type=Path)
    p.add_argument('--private-seed',type=Path)
    a=p.parse_args()
    aggregate,seed=select(read_job(a.source),244)
    a.aggregate.write_text(json.dumps(aggregate,indent=2)+'\n')
    if a.private_seed:a.private_seed.write_text(json.dumps(seed)+'\n')
