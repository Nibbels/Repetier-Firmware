#!/usr/bin/env python3
"""Independent buffer-state scenarios; no assumed RX response or wire margin."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from usart_rx import UsartRx

frames=[(i*640,i*640+616,65+i) for i in range(4)]

def read(rx, at, expected, status=0):
    assert rx.status(at)&0x9c==0x80|status
    assert rx.begin_read(at,at+1)==expected
    rx.advance(at+1)

# Three complete frames fit in FIFO+shift without data loss. Reading one
# before D starts moves C into the newly vacant FIFO slot.
rx=UsartRx(frames)
rx.advance(1896)
assert len(rx.fifo)==2 and rx.shift['value']==67 and not rx.dropped
read(rx,1918,65)
assert rx.shift is None and [r['value'] for r in rx.fifo]==[66,67]
read(rx,1920,66);read(rx,1922,67);read(rx,2537,68)
assert not rx.pending and not rx.unfinished
assert rx.report()['lostByteIds']==[]
assert not rx.report()['fifo2Certificate']['sufficient']
assert rx.report()['fifo2Certificate']['allOfferedIdsRead']

# Starting D while C is held loses C, retaining A and B. D carries DOR;
# the prior FIFO entries must not retroactively receive D's error flag.
rx=UsartRx(frames)
rx.advance(1920)
assert rx.dropped==[(1920,2)] and rx.shift is None
read(rx,1921,65);read(rx,1923,66)
read(rx,2537,68,8)
assert rx.report()['lostByteIds']==[2]
assert not rx.report()['fifo2Certificate']['sufficient']
assert not rx.report()['fifo2Certificate']['allOfferedIdsRead']
assert rx.report()['maximumCompletedShiftHoldCycles']==24

# DOR waits for the next successful shift->FIFO transfer and can cover
# multiple lost frames. No fabricated interrupt acknowledgement pop.
rx=UsartRx([(i*640,i*640+616,65+i) for i in range(5)])
rx.advance(2560)
assert [i for _,i in rx.dropped]==[2,3]
assert rx.status(2561)==rx.status(2561)==0xa0 and len(rx.fifo)==2
read(rx,2562,65);read(rx,2564,66);read(rx,3177,69,8)
assert rx.report()['lostByteIds']==[2,3]

# A read completing exactly at the critical start is a documented bus
# ordering sensitivity, never silently selected in favor of no loss.
for peripheral_first in (False,True):
    rx=UsartRx(frames,peripheral_first=peripheral_first)
    assert rx.begin_read(1919,1920)==65
    rx.advance(1920)
    assert bool(rx.dropped)==peripheral_first
    read(rx,1921,66)
    if not peripheral_first:read(rx,1923,67)
    read(rx,2537,68,8 if peripheral_first else 0)
    assert rx.report()['lostByteIds']==([2] if peripheral_first else [])

# A full FIFO with a frame still being received is not yet a third
# completed character. Test around all event and bus completion edges.
checks=0
for read_at in (1255,1256,1257,1895,1896,1897,1918,1919,1920,1921):
    for order in (False,True):
        rx=UsartRx(frames,peripheral_first=order)
        read(rx,read_at,65)
        assert [x['value'] for x in rx.reads]==[65]
        for at in (2000,2600,2602,2604):
            rx.advance(at)
            if rx.pending:
                value=rx.fifo[0]['value'];status=rx.fifo[0]['status']
                read(rx,at,value,status)
        rx.report();checks+=1
print(f'USART FIFO: positive, DOR, frame-status, RXC and {checks} event/read-boundary cases PASS')
