"""Audit the single #2995 buffered contour with both heater channels enabled."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_bed_check as bed,solo_host_frames as frames
from joint import solo_layers as layers,solo_credit as credit

PREFIX=['G28\n','M104 S210\nM140 S60\nG1 Z0.2 F300\nG1 X9.4 F5880\nM400\nM114\nN14 M110*22\n']
# Independently encoded V1 N232 M140 S0. Only this extra shutdown
# command is appended to the otherwise unchanged numbered host stream.
SHUTDOWN=bytes.fromhex('8304e8008c00000000fcdc')


def wire(d,start):
    assert [s for _,s in d['sender']]==PREFIX
    assert [t for t,_ in d['sender']]==[s['at']+10000 for s in d['states'][:4:2]]
    data=[[t+640*i,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    prefix=len(data)
    limit,expected=frames.make('buffer')
    assert [n for n,p in enumerate(expected,15) if len(p)==7 and p[4]==105]==[58,109,160,211]
    expected.append(SHUTDOWN)
    stats=credit.window(d['packets'],d['acks'])
    assert stats==dict(maxBytes=95,maxFrames=5,frames=218,bytes=3980)
    at=start+10000
    for i,((n,begin,end),frame) in enumerate(zip(d['packets'],expected,strict=True)):
        if i>=limit:
            at=max(at,d['acks'][i-limit][1]+640)
        assert n==i+15 and begin==at
        for v in frame:
            at+=640
            data.append([at,v])
        assert end==at
    age=bed.audit_wire(d,data)
    reads=d['reads'][prefix:]
    assert len(reads)==3980
    peak=[u for u,t,_ in reads if t-u==age]
    assert peak==[d['packets'][105-15][1]+640]  # N105 is a move, not M105
    return reads,dict(**stats,wholeMaxRx=age,jobMaxRx=max(t-end for end,t,_ in reads))


def motion(d,start):
    # The original corner audit expects M114 followed by M104 as its end.
    # Limit its input to the job and leave the additional M140 to the
    # shutdown audit. No startup pulse can enter the contour reconstruction.
    job=dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>start],
             checkpoints=d['checkpoints'][:-1])
    assert job['pulses'][0][0]>layers.xyz.START
    corners=layers.xyz.check(job)
    e=layers.flow.check(job,corners)
    assert e['net']==842 and d['depth']==40
    return dict(duration=layers.elapsed(d['retired'],corners),extrusion=e,
                drains=sum(r[1]==0 for r in d['retired'][:-1]),peak=d['depth'])


def reports(d,start):
    prefix=d['tx'][:start['tx']].splitlines()
    assert [s for s in prefix if s.startswith('Target')]==['TargetExtr0:210','TargetBed:60']
    lines=d['tx'][start['tx']:].splitlines()
    assert [s for s in lines if s.startswith('ok ')]==[f'ok {n}' for n in range(15,233)]
    assert not any(s.startswith(('Error','Resend','Skip')) or s=='ok' for s in lines)
    assert [s for s in lines if s.startswith('X:')]==[
        'X:9.40 Y:0.00 Z:0.20 E:0.00','X:33.17 Y:1.27 Z:2.00 E:3.00']
    assert [s for s in lines if s.startswith('Target')]==['TargetExtr0:0','TargetBed:0']
    temps=[s for s in lines if s.startswith('T:')]
    assert temps and all(s.startswith('T:190.0 /210 @:250 B:23.0 /60 B@:255') for s in temps)
    return dict(polls=4,reports=len(temps),busy=lines.count('busy: processing'),wait=lines.count('wait'))


def heating(d,reads,start):
    both,state=bed.power(d)
    assert state(start)[0]==6 and not any(state(d['states'][-1]['at']))
    stats=bed.overlap(d,state,shutdown=(0,1))
    ages=[t-u for u,t,_ in reads]
    high=[t-u for u,t,_ in reads if state(t)==(6,6)]
    assert high and all(state(t)[0]==6 for _,t,_ in reads)
    during=[r for r in d['temperatures'] if start<r[0]<=d['acks'][-1][1]]
    assert len(during)==118
    assert [n for _,_,_,n,en in during if en&2]==[40]*4
    assert [tx for _,tx in d['controllers'] if tx]==[1]
    return dict(**stats,bothHighCycles=both,dualReads=len(ages),highReads=len(high),
                maxHighRx=max(high),jobCli=len(during),
                jobTxAtCli=sum(tx>0 for _,tx,*_ in during),
                jobEmptyWithTx=sum(tx>0 and depth==0 for _,tx,_,depth,_ in during))


def check(d):
    assert d['mode']=='heated-buffer' and d['bank']==bed.BANK
    assert d['adc13']==107 and not d['adcLost']
    bed.clocks(d)
    assert [s['commands'] for s in d['states']]==[0,1,1,7,7,225,225]
    first=d['states'][4]
    last=d['states'][-1]
    assert first['xyz']==[1432,0,256] and not any(s['terminal'] or s['loss'] for s in d['states'])
    assert not last['e'] and last['tx']==len(d['tx']) and last['at']>=d['acks'][-1][1]
    assert [r[:2] for r in d['checkpoints']]==list(map(list,enumerate(d['commands'],1)))
    assert all(t<call for (_,_,t),call in zip(d['packets'],d['commands'][7:],strict=True))
    start=first['at']
    reads,stats=wire(d,start)
    result=dict(**stats,**reports(d,first),**motion(d,start),**heating(d,reads,start))
    expected=dict(wholeMaxRx=719,jobMaxRx=719,reports=4,drains=0,grants=[62,62],
                  nestedTx=754,nestedAtEC26=0,maxTxAtCli=0,empty=0,armedE=4,
                  bothHighCycles=95273319,dualReads=3980,highReads=3918,maxHighRx=719)
    assert all(result[k]==v for k,v in expected.items()),result
    assert result['duration']['clocks']==84875398
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace JSON with assertions enabled')
    print(json.dumps(check(json.loads(Path(sys.argv[1]).read_text())),sort_keys=True))
