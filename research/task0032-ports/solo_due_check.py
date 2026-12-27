"""Reconcile local queue, physical timing, E stores and foreground service."""
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from solo_due_run import group, IMAGES
import solo_rate_check as checks
from solo_due_floor import cost
from solo_feed_debt_check import trace, controls, endpoint

SITES={
    'level':(0x1707a,0x28484),'ahead':(0x1707a,0x28484),
    'due':(0x1707a,0x28484),'stack':(0x27a24,0x24d28),
    'steady':(0x1707a,0x28484),'sooner':(0x1707a,0x28484),
}
RECORDS={
    'ahead':'1eb76c5cffc7d4f74ba03d43094e59c7708a271daf59820b66149eb709ac4078',
    'level':'a3c9b935bc3018422df66ae3f5832baff82e5e5aa8330bacfb8cf93c99e49322',
    'sooner':'c45bf99ec53a0c8c4759a926d2e93ed961162f60f0c4c3561be253ca1c4f46c8',
    'steady':'3dd5ca9433e83bcaba362695b5bcc9a20dbf055b96ab174d1027c7fef868eecb',
    'stack':'cc717d7f55d98841017aeb309f488e4ff1b09c5590ea14e006ca249bfa0dd388',
    'due':'8a543e099bf42684df87c7f265c43b3427ca1608773be3255c3c77a32f4f965b',
}


def check(objdump,folder,records,booking):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    assert name in IMAGES
    with patch.dict(checks.EXTRA,IMAGES),patch.dict(checks.SITES,SITES),patch.dict(checks.RECORDS,RECORDS):
        linked=checks.sites(objdump,folder,name)
        checks.bind(name,[records])
    board=folder/group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    for case in ('dry','wet','split'):
        d=checks.read(records,'ramp' if case=='wet' else case)
        assert 'tie' not in d and 'failed' not in d
        print('RAMP',json.dumps(checks.audit(d,case,1)),flush=True)
    d=checks.read(records)
    report=checks.long_route(d)
    assert report['group']==1 and report['minStep']>=1072
    report.update(checks.intervals(d,report))
    print('LONG',json.dumps(report),flush=True)
    print('FLOOR',json.dumps(cost(d,report)),flush=True)
    ref=checks.read(records,'feed')
    for ms in (0,275):
        d=checks.read(records,'pause275') if ms else ref
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        summary=checks.inspect(d,ms,ref,**linked)
        print('FEED',json.dumps(summary),flush=True)
        print('RATE',json.dumps(checks.test(d,summary)),flush=True)
        result=trace(d,d['eLog'],pc,timing)
        result['controls']=controls(d,d['eLog'],pc,timing)
        print('E',json.dumps(result),flush=True)
        window=checks.scan(d)
        checks.dense(d,window)
        print('WINDOW',json.dumps(window),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply OBJDUMP build-dir completed-routes booking.json')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
