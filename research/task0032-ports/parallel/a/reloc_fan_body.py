"""Reschedule credited packet N197 for each byte position around B42240."""
import json
import os
from pathlib import Path
import traceback
from unittest.mock import patch

import reloc_x_adc_body as body
from reloc_fan import LATE,FAN
from joint_rx import snapshot

B=body.B
ORDER=(10,1,19,9,11,2,18,8,12,3,17,7,13,4,16,6,14,5,15)
assert sorted(ORDER)==list(range(1,20))


def pack(value):
    return json.dumps(value,separators=(',',':'))+'\n'


def prefix(src,pc):
    probe=snapshot(src)
    probe.t5.advance(probe.cy-probe.epochs[5])
    assert not probe.t5.events[2]
    items={k:getattr(src,k) for k in ('received','reads','commands','acked','sent','eBook','retired',
           'e_edges','pulses','grants','bedgrants','txevents','published','controllers','pwm','fan_writes')}
    items.update(rows=src.rows,port=src.port(pc),cut=src.cy,
                 grant5=probe.t5.due(2)+probe.epochs[5],epoch5=probe.epochs[5],
                 epoch3=src.epochs[3],wrap=src.first_wrap,
                 demand=src.mem[0x7f7],kick=src.get(0x4dc,2),divisor=src.mem[0x285],
                 packet160=src.packets[145].hex())
    return items


def run_group(state,pc,slot):
    begin=B-640*slot
    out=state.out/('position-%02d.jsonl'%slot)
    tmp=out.with_suffix('.partial')
    with tmp.open('w') as f:
        for i in range(640):
            try:
                pair=body.trial(state,pc,begin+i)
            except Exception:
                print('FAILED',slot,i,begin+i,flush=True)
                raise
            f.write(pack(pair))
            if i%160==0:
                f.flush()
                print('GROUP',slot,i,flush=True)
    tmp.replace(out)


def sweep(src,pc):
    p=prefix(src,pc)
    print('BOOT',src.cy,src.acked[-1],src.sent[-1],src.fan_writes,len(src.pwm),
          p['kick'],p['demand'],p['divisor'],p['grant5'],p['port'],flush=True)
    assert src.sent[-1]==(197,LATE,LATE+12160) and src.acked[-1][0]==192
    assert src.cy<=B-12160 and not src.irq and not src.fifo
    assert src.packets[145]==FAN and p['demand'] and not p['kick']
    (src.out/'prefix.json').write_text(pack(p))
    with patch.object(body,'LATE',LATE),patch.object(body,'FIRST',src.acked[-1][1]+1280):
        ctrl=body.trial(src,pc,LATE)
        print('CONTROL',[(s['pc'],s['t'],s['motion']) for s in ctrl[0]['points']],
              ctrl[0]['e_edges'],ctrl[0]['published'],ctrl[1]['fan'],flush=True)
        (src.out/'control.json').write_text(pack(ctrl))
        state=body.trimmed(src)
        state.rows[22]=src.rows[22][:]
        state.published=src.published[:]
        state.pwm=state.pwm[-1:]
        for start in [LATE,B-12160,B-5846,B-1]:
            raw=body.trial(src,pc,start)
            assert raw==body.trial(state,pc,start)
            print('CHECK',start,len(raw[0]['reads']),raw[0]['published'],raw[1]['fan'],flush=True)
        workers=3
        children=[]
        for j in range(workers):
            pid=os.fork()
            if pid:
                children.append(pid)
                continue
            try:
                for slot in ORDER[j::workers]:run_group(state,pc,slot)
            except BaseException:
                traceback.print_exc()
                os._exit(1)
            os._exit(0)
        codes=[os.waitpid(pid,0)[1] for pid in children]
        assert not any(codes),codes
