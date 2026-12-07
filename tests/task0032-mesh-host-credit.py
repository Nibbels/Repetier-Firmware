#!/usr/bin/env python3
"""Directed independent credit scheduler tests (not an AVR execution)."""
from collections import deque
from pathlib import Path
from types import SimpleNamespace
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from mesh_host_credit import CreditHost


def rx():
    return SimpleNamespace(frames=[],events=deque(),last_cycle=0)


def test(credit):
    frames=tuple(bytes([line])*10 for line in range(1,21))
    hardware=rx()
    host=CreditHost(hardware,frames,credit=credit,start=1000,ack_delay=640)
    tx=SimpleNamespace(completed=[])
    initial=credit//10
    assert len(host.scheduled)==initial and len(hardware.frames)==10*initial
    assert host.peak==10*initial
    cursor=100000
    for line in range(1,21):
        # An actual ACK comprises the complete numbered reply. The
        # synthetic TX fixture offers these byte completions one by one.
        before=len(host.scheduled)
        msg=f'ok {line}\r\n'.encode('ascii')
        for v in msg:
            cursor+=640
            tx.completed.append(dict(id=len(tx.completed),value=v,complete=cursor))
            host.observe(cursor,tx)
            assert len(host.scheduled)==before
        host.observe(cursor+639,tx);assert len(host.scheduled)==before
        host.observe(cursor+640,tx)
        assert len(host.scheduled)==min(before+1,20)
        assert host.outstanding<=credit
        cursor+=640+100000
    result=host.report()
    assert result['peakReservedBytes']==10*initial
    assert [r['value'] for r in hardware.frames]==list(b''.join(frames))
    assert all(a['complete']<b['start'] for a,b in zip(hardware.frames,hardware.frames[1:]))
    assert [e[2] for e in hardware.events if e[1]=='start']==list(range(200))
    print(credit,'byte window: initial saturation, partial ACK, receive delay, 20 complete credit returns PASS')


def rejects():
    host=CreditHost(rx(),(bytes(10),),credit=63,start=1000)
    try:host.observe(10000,SimpleNamespace(completed=[dict(id=0,value=ord('x'),complete=10000)]))
    except AssertionError:pass
    else:raise AssertionError('wrong wire byte released credit')
    host=CreditHost(rx(),(bytes(10),),credit=63,start=1000)
    tx=SimpleNamespace(completed=[dict(id=i,value=v,complete=2000+i*640) for i,v in enumerate(b'ok 1\r\n')])
    try:host.observe(10000,tx)
    except AssertionError:pass
    else:raise AssertionError('ACK before complete command was admitted')
    print('wrong ACK and premature ACK negative controls PASS')

if __name__=='__main__':
    test(63);test(127);rejects()
