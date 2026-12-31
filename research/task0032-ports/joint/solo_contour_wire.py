"""X44 #2995. Compare the contour replay to the credited Binary V2 job."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_contour_job as job, solo_credit

START=120474342
FRAME=job.FRAME


def replies(raw,x,acks,reads):
    """Match numbered ACKs and require room on the wire for every TX line."""
    if not raw.endswith('\r\n'):
        raise ValueError('Incomplete reply')
    lines=raw[:-2].split('\r\n')
    previous=START
    busy=wait=count=extra=0
    regular=[]
    for line in lines:
        size=len(line)+2
        if line in ('busy: processing','wait'):
            busy+=line=='busy: processing'
            wait+=line=='wait'
            extra+=size
            continue
        regular.append(line)
        if line.startswith('ok '):
            if count>=len(acks) or line!=f'ok {acks[count][0]}':
                raise ValueError('Different ACK number')
            lf=acks[count][1]
            if lf<max(previous+extra*FRAME,reads[count])+size*FRAME:
                raise ValueError('ACK earlier than payload or output permits')
            previous=lf
            count+=1
            extra=0
        else:
            extra+=size
    expected=[f'ok {n}' for n,_ in acks]
    expected.insert(-1,f'X:{x/100:.2f} Y:1.27 Z:2.00 E:3.00')
    expected.append('TargetExtr0:0')
    if regular!=expected:
        raise ValueError('Unexpected output')
    return busy,wait


def check(data):
    x,ms=job.MODES[data['case']]
    packets,acks=data['packets'],data['acks']
    stats=solo_credit.window(packets,acks)
    entry,=(r for r in data['states'] if r['at']==START)
    final=data['states'][-1]
    if (entry['commands']!=7 or final['commands']!=7+len(packets) or
            final['at']<acks[-1][1] or final['tx']!=len(data['tx']) or
            final['loss'] or final['terminal']):
        raise ValueError('Unexpected entry or completion')
    # The seven preceding dispatches include the eight-line ASCII setup.
    received,reads=data['received'],data['reads']
    k=68
    if (len(received)!=len(reads) or len(reads)!=k+stats['bytes'] or
            reads[k-1][1]>=START or received[k-1][0]>=START):
        raise ValueError('Wrong input boundary')
    previous=START+10000
    age=0
    gap=None
    lastRead=START
    tails=[]
    for i,((n,begin,end),buf) in enumerate(zip(packets,job.packets(x),strict=True)):
        if i>=5:
            previous=max(previous,acks[i-5][1]+FRAME)
        if i==job.pause_index(data['case']) and ms:
            gap=previous
            previous+=ms*16000
        if begin!=previous or end!=begin+FRAME*len(buf):
            raise ValueError('Different send time',n)
        previous=end
        for j,value in enumerate(buf,1):
            t=begin+j*FRAME
            ready,at,b=reads[k]
            if received[k]!=[t,value] or (ready,b)!=(t,value):
                raise ValueError('Different byte or arrival',n,j)
            if not (lastRead<at and 33<=at-t<1280):
                raise ValueError('Invalid UDR read',n,j)
            lastRead=at
            age=max(age,at-t)
            k+=1
        tails.append(lastRead)
    if gap!=data['gap']:
        raise ValueError('Different pause origin')
    busy,wait=replies(data['tx'][entry['tx']:],x,acks,tails)
    return dict(**stats,peakRead=age,busy=busy,wait=wait,gapClocks=ms*16000)
