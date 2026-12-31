"""Finite H2 CPU windows for the four heated, buffered Solo contours."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_joint_cpu as cpu
from joint import solo_focus_check as focus

PINS={
    'steady':'006d8f11e2538d949569c2aeeb471e31b72a8293b3a70c041691148cf1b927c5',
    'pause':'1268bb8713f46f7e905f91ced3bf110edbd6095244aadd43a7df7b4484f1e448',
    'aligned':'b22e3583607b2ae541f7fd2da83bfbeb970916e21a16d010670f78cfff334d8e',
    'fault':'5065d77a56f06d34065f6034837b253899ee915750b847b9f2dd1988ae0c7238',
}
PERIOD=16384


def analyze(d,dense):
    # The contour check includes wire/UDR, Timer0 clocks, PWM and ADC order.
    stats=focus.check(d)
    rows=d['rows']
    assert all(a[-1]<=b[1] for calls in rows.values() for a,b in zip(calls,calls[1:]))
    # Exclude the extra N232 M140 from the command view for cpu.dense.
    # N15 M114 up to, but excluding, N230 M114 after N229 M400.
    commands=d['commands'][:-1]
    assert len(commands)==224 and [p[0] for p in d['packets'][-4:]]==[229,230,231,232]
    lo,hi=commands[7],commands[-2]
    parts=list(cpu.partition(rows,lo,hi))
    busy=[]
    for a,b,v in parts:
        if v:
            if busy and busy[-1][1]==a:
                busy[-1][1]=b
            else:
                busy.append([a,b])
    outside=sum(b-a for a,b,v in parts if not v)
    assert outside+sum(b-a for a,b in busy)==hi-lo
    longest,at=max((b-a,a) for a,b in busy)
    mix=cpu.witness(rows,at,longest,0)
    assert any((start,end)==(at,at+longest) for _,start,end in rows['17'])
    marks=[t-at for _,t,_,_ in d['published'] if at<=t<at+longest]
    assert marks==([4528] if d['focus']=='aligned' else [])
    # A busy run one clock longer must be impossible, even between IRQs.
    windows={}
    for width in (PERIOD,longest+1):
        t,free=cpu.minimum(parts,width)
        assert free>0
        windows[width]=cpu.witness(rows,t,width,free)
    assert windows[longest+1]['free']==1
    result=dict(span=hi-lo,outside=outside,longest=(longest,at),longestMix=mix,windows=windows)
    if dense:
        cpu.dense(dict(d,commands=commands),result)
        assert result['longestMix']==mix
    pwm=rows['22']
    result.update(rx=stats['wholeMaxRx'],overflowAck=stats['overflow'],
                  pwm=max(w-due for due,_,w,_ in pwm),adcGroups=len(d['published']),
                  adcLag=max(t-pwm[n-1][0] for n,t,_,_ in d['published']))
    return result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2 or sys.argv[2:] not in ([],['--dense']):
        raise SystemExit('Supply heated contour directory [--dense] with assertions enabled')
    cpu.controls()
    assert PINS.keys()==focus.PROFILES.keys()
    for name,pin in PINS.items():
        raw=(Path(sys.argv[1])/name).read_bytes()
        assert sha256(raw).hexdigest()==pin
        data=json.loads(raw)
        assert data['focus']==name
        print(name,json.dumps(analyze(data,bool(sys.argv[2:])),sort_keys=True),flush=True)
