"""Reconstruct the physical model outputs and independent ACK and pulse balances."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import solo_route_check as base

ASCII = ["G28\n", "M104 S210\nM105\nG1 Z0.2 F300\nG1 X35 E0.5 F5880\nM400\nM114\n",
         "G1 X1 E1 F5880\nM400\nM114\nG1 E0.9 F1200\nM400\nM114\nM104 S0\n"]


def wire(d, binary, *, pause=0):
    parts = [s for _,s in d['sender']]
    if binary:
        a, marker = parts[1].split('N14 M110*')
        assert len(parts)==2 and parts[0]==ASCII[0] and a==ASCII[1].replace('X35 E0.5','X9.4')
        crc = 0
        for char in 'N14 M110':
            crc ^= ord(char)
        assert marker == str(crc)+'\n'
    else:
        assert parts==ASCII and d['tx'].count('ok 0\r\n') == 14
    packets = [[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    if binary:
        acks = d['acknowledgements']
        assert len(acks)==len(d['packets'])==259
        data = bytes(v for _,v in d['received'][len(packets):])
        assert len(data)==256*22+34
        assert 'Resend' not in d['tx'] and 'Skip' not in d['tx']
        cut = 0
        for i, ((n,t,end),(ack,done)) in enumerate(zip(d['packets'],acks,strict=True)):
            assert n == ack == i+15 and t > packets[-1][0]-1 and t < end < done
            assert d['tx'].count('ok '+str(n)+'\r\n')==1
            if i>=5:
                assert t == max(acks[i-5][1]+640, packets[-1][0]) + (pause if n==238 else 0)
            if n<=270:
                expected = struct.pack('<HHHHfff',4557,0,n,1,(n-14)/5,(n-14)/80,5880)
            else:
                expected = (struct.pack('<HHHH',4227,0,n,400 if n==271 else 114) if n<273
                            else struct.pack('<HHHHi',5251,0,273,104,0))
            size = len(expected)+2
            block = data[cut:cut+size]
            assert end == t+640*size and block[:-2]==expected
            assert block[-2]==sum(expected)%255
            assert block[-1]==sum((len(expected)-k)*b for k,b in enumerate(expected))%255
            packets.extend([t+(j+1)*640,v] for j,v in enumerate(block))
            cut += size
        assert cut==len(data)
    return base.audit_wire(d,packets)


def motor(d):
    steps, times, net = [0], [], 0
    controls = d['controls']
    signal = [(t,1 if v&64 else -1,bool(v&16)) for t,v,_ in controls]
    pulses, previous = [], False
    for (t,s,high), (_,v,_) in zip(signal,controls):
        assert not v&0x28
        if high != previous:
            assert v&4
            pulses.append((t,s,high))
        previous=high
    assert not previous and pulses==[(t,s,h) for t,s,h,_ in d['extruder']]
    assert len(pulses)%2==0
    durations = []
    serviced = d['rows']['21']
    assert all(due<=start<done for due,start,done in serviced)
    slots = [t for _,t,_ in serviced]
    for i, (rise,fall) in enumerate(zip(d['extruder'][::2],d['extruder'][1::2],strict=True)):
        t, sign, high, count = rise
        assert (not times or t>times[-1]) and sign in (-1,1) and high
        assert fall[1:]==[sign,False,count] and count==bisect_right(d['commands'],t)
        j=bisect_right(slots,t)-1
        assert j>=0 and slots[j]<t<fall[0]<serviced[j][-1]
        durations.append(fall[0]-t)
        times.extend([t,fall[0]])
        net+=sign
        steps.extend([net,net])
    assert net==d['finalE']
    return times, steps, min(durations,default=None)


def nested_tx(d):
    # Reconstruct nesting independently of the observer's return PC log.
    rows = d['rows']
    t1 = rows['17']
    times = [start for _,start,_ in t1]
    ends = [ready for ready,_,_ in d['reads']]
    assert ends==sorted(ends)
    nested = []
    for _,start,end in rows['26']:
        p = bisect_right(times,start)-1
        if p>=0 and t1[p][-1]>start:
            assert end<=t1[p][-1]
            nested.append((start,end))
    overlaps = []
    for (a,b), (t,pc,o,c,e) in zip(nested,d['nested'],strict=True):
        assert a==t and 0<o-a<=16384
        # Before the first COMPB, OCR0B still holds the startup target.
        if a<rows["22"][0][0]:
            assert c==rows["22"][0][0]==10345920 and 0<c-a<=16384
        else:
            assert 0<c-a<=4096
        assert (o+64-c)%4096==0
        j = bisect_right(ends,a-1)
        if j<len(ends) and ends[j]<=b:
            ready, read, byte=d['reads'][j]
            overlaps.append((j,byte,pc,a,b,ready,read,o-a,c-a,e))
    return nested,overlaps


def binary_trace(d):
    rows = d['rows']
    nested,overlaps = nested_tx(d)
    assert overlaps==[(56,78,0xec12,114672122,114672196,114672175,114672230,2950,3014,None)]
    assert len(nested)==859 and len(rows['26'])==2726
    assert (len(rows['21']),len(rows['22']),len(d['published']))==(1816,34649,1082)
    assert max(store-due for due,_,store,_ in rows['22'])==668
    assert max(t-s for s,t,_ in d['reads'][68:5700])==918
    assert d['sampledDepth']==40 and 'X:51.20 Y:0.00 Z:0.20 E:3.20\r\n' in d['tx']
    # The first absolute move reverses from X9.4 to X0.2.
    x = [(t,sign) for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    assert [s for _,s in x]==[False]*1402+[True]*7772
    # Exclude N15, N16 and N270 to match the N17..269 motion cut.
    cut = [t for t,_ in x[1402+31:-31]]
    assert len(cut)==7710 and cut[-1]-cut[0]==26566895
    assert max(y-x for x,y in zip(cut,cut[1:]))==6028
    assert d['commands'][-3] < x[-1][0] < d['commands'][-2]
    return dict(nested=len(nested),overlap=overlaps,clocks=cut[-1]-cut[0])


def negatives(d):
    # Put back the original item before the next test. Each change must
    # fail in the specific dependent calculation, without using a file hash.
    checks = [
        (d['packets'][17], 1, 1, lambda: wire(d,True)),
        (d['acknowledgements'][15], 0, 1, lambda: wire(d,True)),
        (d['reads'][100], 1, 1280, lambda: wire(d,True)),
        (d['extruder'][2], 1, -2, lambda: motor(d)),
        (d['controls'][2], 1, 16, lambda: motor(d)),
        (d['rows']['22'][500], 2, 4032, lambda: base.clocks(d)),
        (d['pulses'][20], 3, 2, lambda: base.path(d,print_count=266)),
        (d['checkpoints'][-2], 4, 1, lambda: check(d,'binary')),
        (d['checkpoints'][-2], 5, 1, lambda: check(d,'binary')),
        (next(r for r in d['nested'] if r[0]==114672122),1,2,lambda:binary_trace(d))]
    for row,column,delta,f in checks:
        saved = row[column]
        row[column] += delta
        try:
            f()
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',column,saved))
        finally:
            row[column] = saved
    print('BINARY_CONTROLS',len(checks))


def check(d, mode):
    binary = mode=='binary'
    hotend_only = mode=='hotend'
    assert mode in ('hotend','both','binary')
    assert d['mode']==('binary' if binary else 'print')
    assert d['external']==sha256(base.external_mesh(False)).hexdigest()
    assert d['adc13']==107 and not d['adcLost'] and 'T:190.0 /210' in d['tx']
    assert 'TargetExtr0:0\r\n' in d['tx']
    assert d['grants'] and d['x4'] and d['x4'][0][1] and not d['x4'][-1][1]
    assert d['commands'][1]<d['x4'][0][0]<d['x4'][-1][0]
    assert d['leaseMask'][-1][1]==0 and [v for _,v in d['x44']]==[True]
    age = wire(d,binary)
    ovf = base.clocks(d)
    times, positions = base.path(d,print_count=266 if binary else 14)
    et, steps, width = motor(d)
    cmd = d['commands']
    assert len(d['checkpoints'])==len(cmd)
    for i, t in enumerate(cmd):
        count=bisect_right(et,t)
        assert d['checkpoints'][i]==[i+1,t,*positions[bisect_right(times,t)],steps[count],count]
    if not hotend_only:
        assert d["bank"]=="4b7fb463be1148982a62de1717ec361c008ea4fb8aff7f8fe9a7791d08506499"
    if hotend_only:
        assert d['bank']=='89cf95abae8575a674a2d9cdf9178e9f142b44c60f4a2d86cd9466761a173aa6'
        assert d['tx'].count('Error: PID tune required before printing')==3
        assert not et and not d['rows']['21']
        expected = [(n,0,256,0) for n in (7,10,13)]
    elif binary:
        assert 'Error:' not in d['tx']
        expected = [(7,1432,256,0),(265,7802,254,896)]
    else:
        assert 'Error:' not in d['tx']
        expected = [(7,5333,248,140),(10,152,256,280),(13,152,256,252)]
    margins=[]
    for n,x,z,e in expected:
        t=cmd[n-1]
        assert d['checkpoints'][n-1][2:6]==[x,0,z,e],d['checkpoints'][n-1]
        assert not bisect_right(et,t)%2
        lastz=max(a for a,axis,_,high,*_ in d['pulses'] if axis==2 and high and a<t)
        laste=max((a for a in et[::2] if a<t),default=None)
        margins.append([t-lastz,t-laste if laste else None])
    for s,(_,x,z,e) in zip(d['states'][3:], [expected[0]]*2+[expected[-1]]*2,strict=True):
        assert s['xyz']==[x,0,z] and s['z']==[z,256,0,z-256,z-256] and s['cmp']
        assert steps[bisect_right(et,s['at'])]==e
    assert d['states'][-1]['edges']==bisect_right(times,cmd[expected[-1][0]-1])
    assert len(et)==bisect_right(et,cmd[expected[-1][0]-1])
    result = binary_trace(d) if binary else {}
    assert (len(et)//2,steps[-1],width)==dict(hotend=(0,0,None),both=(320,252,31),binary=(910,896,31))[mode]
    return dict(**result,case=mode, maxRx=age, maxOverflow=ovf, bytes=len(d['reads']), pulses=len(et)//2,
                reverse=(len(et)//2-steps[-1])//2, net=steps[-1], high=width, margins=margins,
                releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply hotend|both|binary and the trace JSON')
    trace = json.loads(Path(sys.argv[2]).read_bytes())
    print(check(trace,sys.argv[1]))
    if sys.argv[1]=='binary':
        negatives(trace)
