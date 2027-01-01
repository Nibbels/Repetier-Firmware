#!/usr/bin/env python3
"""Directed independent credit scheduler tests (not an AVR execution)."""
from collections import deque
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from mesh_host_credit import CreditHost
from mesh_live_linked import credit_blocked_coverage_control, require_storage_ingress, verified_read_cycles
from usart_rx import UsartRx


def rx():
    return SimpleNamespace(frames=[],events=deque(),last_cycle=0)


def rejected(call):
    try:call()
    except AssertionError:pass
    else:raise AssertionError('missing or forged ingress/credit proof accepted')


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
    return result,[f['complete']+1 for f in hardware.frames]


def batched_credit():
    # A pair of ACKs funds one large frame. The first alone cannot fund
    # it, even with ample wire time or repeated calls at the same cycle.
    class TracedHost(CreditHost):
        def _fill(self, now):
            calls.append(now)
            super()._fill(now)

    for credit in (63,127):
        calls=[]
        frames=[bytes(21),bytes(credit-21),bytes(credit)]
        host=TracedHost(rx(),frames,credit=credit,start=1000)
        tx=SimpleNamespace(completed=[])
        last=host.scheduled[-1]['lastFrameComplete']
        for value in b'ok 1\r\nok 2\r\n':
            last+=640
            tx.completed.append(dict(id=len(tx.completed),value=value,complete=last))
        for now in (last+639,last+640,last+640,last+641):
            host.observe(now,tx)
        assert calls==[0,last+639,last+640]
        assert [r['line'] for r in host.received]==[1,2]
        assert len(host.scheduled)==3 and host.outstanding==credit
        assert host.scheduled[-1]['wireStart']==last+641

        calls.clear()
        group=TracedHost(rx(),frames,credit=credit,start=1000)
        group.observe(last+640,tx)
        group.observe(last+640,tx)
        assert calls==[0,last+640]
        assert group.scheduled==host.scheduled and group.received==host.received
        assert group.rx.frames==host.rx.frames and group.rx.events==host.rx.events
    print('Host credit returns with individual and batched ACKs PASS')


def fixed_tail_release():
    frames=tuple(bytes([line])*10 for line in range(1,21))
    hardware=rx()
    host=CreditHost(hardware,frames,credit=63,start=85*16000,frame_period=16000,
                    tail_release=(6,100*16000))
    original=CreditHost(rx(),frames,credit=63,start=85*16000,frame_period=16000)
    assert host.scheduled==original.scheduled
    assert hardware.frames==original.rx.frames and hardware.events==original.rx.events
    assert [r['wireStart'] for r in host.scheduled]==[ms*16000 for ms in range(85,91)]
    tx=SimpleNamespace(completed=[])
    def ack(target,wire,line,cursor):
        before=len(target.scheduled)
        for value in f'ok {line}\r\n'.encode('ascii'):
            cursor+=640
            wire.completed.append(dict(id=len(wire.completed),value=value,complete=cursor))
            target.observe(cursor,wire)
            assert len(target.scheduled)==before
        target.observe(cursor+639,wire);assert len(target.scheduled)==before
        target.observe(cursor+640,wire)
        assert len(target.scheduled)==min(before+1,20)
        assert target.outstanding<=63
        return cursor+640
    cursor=92*16000
    for line in range(1,7):cursor=ack(host,tx,line,cursor)
    assert cursor<100*16000 and len(host.scheduled)==12
    assert [r['wireStart'] for r in host.scheduled[6:]]==[ms*16000 for ms in range(100,106)]
    assert host.outstanding==host.peak==60
    assert all(r['queued']<100*16000 for r in host.scheduled[6:])
    host.observe(100*16000-1,tx)
    assert host.outstanding==60 and len(host.scheduled)==12
    # A queued future command is still charged and cannot be acknowledged
    # before its last byte has physically completed, even after the pause.
    rejected(lambda:ack(deepcopy(host),deepcopy(tx),7,100*16000))
    cursor=100*16000
    for line in range(7,21):
        cursor=ack(host,tx,line,max(cursor,host.scheduled[line-1]['lastFrameComplete']))
    report=host.report()
    assert report['fixedTailRelease']==dict(afterFrames=6,notBeforeCycle=100*16000)
    assert report['peakReservedBytes']==60 and host.outstanding==0
    assert [r['value'] for r in hardware.frames]==list(b''.join(frames))
    assert all(b['wireStart']-a['wireStart']>=16000 for a,b in zip(host.scheduled,host.scheduled[1:]))
    assert all(a['complete']<b['start'] for a,b in zip(hardware.frames,hardware.frames[1:]))
    for barrier in ((0,100*16000),(20,100*16000),(6,85*16000)):
        rejected(lambda:CreditHost(rx(),frames,credit=63,start=85*16000,tail_release=barrier))
    print('fixed external tail pause: unchanged prefix, real delayed ACK funding, all future bytes charged, full200-byte retirement PASS')


def capture_integrity():
    wire=[(1000+i*640,1616+i*640,i) for i in range(10)]
    hardware=UsartRx(wire)
    for _,complete,_ in wire:
        hardware.begin_read(complete+10,complete+11)
        hardware.advance(complete+11)
    reads=hardware.report()['byteReads']
    cycles=verified_read_cycles(reads,wire)
    require_storage_ingress(2000,3000,cycles)
    for missing in ([],reads[:-1]):
        rejected(lambda:verified_read_cycles(missing,wire))
    for field,value in (('id',99),('value',255),('complete',42),('readComplete',42)):
        fake=deepcopy(reads);fake[1][field]=value
        rejected(lambda:verified_read_cycles(fake,wire))
    print('positive ingress requires a complete ordered wire-bound UDR capture; missing/fabricated read records rejected PASS')


def coverage_control(host,read_cycles):
    # These are supplied scheduler/peripheral timelines, not AVR evidence.
    # All six initial frames end before50k; first real synthetic ACK is later
    # than60k. More frames exist, but the63-byte window cannot fund them yet.
    begin,publish=50000,60000
    control=credit_blocked_coverage_control(host,begin,publish,read_cycles)
    assert not control['positiveIngressCoverage']
    assert control['queuedFramesAtStorageStart']==6 and control['chargedBytesAtStorageStart']==60
    # No missing/boundary-only capture may pass the positive overlap gate.
    for reads in ([],[begin],[publish],[begin-1,publish+1]):
        rejected(lambda:require_storage_ingress(begin,publish,reads))
    require_storage_ingress(begin,publish,[begin+1])
    rejected(lambda:credit_blocked_coverage_control(host,begin,publish,[begin+1]))
    for missing in ([],read_cycles[:-1]):
        rejected(lambda:credit_blocked_coverage_control(host,begin,publish,missing))
    for mutate in (
        lambda h:h.update(limit=127),
        lambda h:h.update(fixedTailRelease=dict(afterFrames=6,notBeforeCycle=1600000)),
        lambda h:h['commands'].pop(),
        lambda h:h['ledger'][5].update(outstanding=50),
        lambda h:h['commands'][5].update(lastFrameComplete=begin+1),
        lambda h:h['ledger'][6].update(cycle=begin+1),
        lambda h:h['ledger'][6].update(kind='queue'),
        lambda h:h['ledger'][6].update(wireComplete=publish-1),
        lambda h:h['commands'][6].update(queued=h['commands'][6]['queued']+1),
    ):
        changed=deepcopy(host);mutate(changed)
        rejected(lambda:credit_blocked_coverage_control(changed,begin,publish,read_cycles))
    print('positive ingress stays mandatory; credit-starved control rejects missing/fabricated capture or ACK/credit premises PASS')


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

def dms_extension_controls():
    from mesh_live_linked import check_dms_extension
    wire=[dict(start=640*i,complete=640*i+616,value=i) for i in range(240)]
    commits=[dict(index=i,value=i,cycle=640*i+720) for i in range(240)]
    first=dict(start=commits[200]['cycle'],hardwareEnd=commits[201]['cycle'],
               foregroundRxReads=deepcopy(commits[200:202]))
    prefix=dict(actualRx=dict(byteReads=deepcopy(wire[:200])))
    extra=dict(actualRx=dict(byteReads=wire),actualForeground=dict(rxCommittedReads=commits),
               actualDms=dict(transactionMotionAndRxOverlap=[first]))
    prefix['actualMeshLiveService']={}
    extra['actualMeshLiveService']={}
    def check():
        check_dms_extension(prefix,extra)
    check()
    from mesh_live_linked import measured_profile_case
    from hashlib import sha256
    for direction in ('down','up'):
        profile=measured_profile_case(direction)
        def measured():
            check_dms_extension(prefix,extra,profile)
        rejected(measured)  # losing both measured seeds must not turn this into an off case
        seed=dict(slot=profile.slot,deltaMicrometers=profile.delta,
                  initialEepromSha256=sha256(profile.image()).hexdigest(),finalOffsetHex='00')
        prefix['actualMeshLiveService']['profile']=deepcopy(seed)
        rejected(measured)
        extra['actualMeshLiveService']['profile']=deepcopy(seed)
        measured()
        rejected(check)
        extra['actualMeshLiveService']['profile']['finalOffsetHex']='01'
        rejected(measured)
        for key in ('slot','deltaMicrometers','initialEepromSha256'):
            for row in (prefix,extra):
                row['actualMeshLiveService']['profile']=dict(seed,**{key:None})
            rejected(measured)
        for row in (prefix,extra):
            row['actualMeshLiveService'].clear()
    for row,key in ((wire[199],'start'),(wire[199],'value'),(commits[200],'index'),
                    (commits[200],'value'),(first['foregroundRxReads'][0],'cycle')):
        row[key]^=1
        rejected(check)
        row[key]^=1
    first.update(start=commits[199]['cycle'],hardwareEnd=commits[200]['cycle']-1,
                 foregroundRxReads=commits[199:200])
    rejected(check)
    print('DMS extension requires the same prefix and real appended commits PASS')


def paired_dms_schedules():
    # Keep both frozen inputs, including the measured profiles. A missing
    # run must fail even if joining its rows would visit no pairs.
    from unittest.mock import patch
    import mesh_live_linked as mesh
    for board,credit in (('RF1000',63),('RF1000',127),('RF2000-X44',63),
                         ('RF2000-X44',127),('RF2000v2',127)):
        img=SimpleNamespace(board=board)
        for profile in ([None,mesh.measured_profile_case('down')] if credit==127 else [None]):
            def run():
                return mesh.replay_mesh_case(None,img,None,None,credit,'early',profile,
                                             coverage_control=credit==63)
            with patch.object(mesh,'_mesh_phase',side_effect=[['first'],['second']]) as phase, \
                    patch.object(mesh,'check_dms_extension') as check:
                assert run()==['first','second']
                assert [c.kwargs['dms_length'] for c in phase.call_args_list]==[20,24]
                for call in phase.call_args_list:
                    assert call.args[4:]==(credit,'early',profile,None,False,85*16000,False)
                check.assert_called_once_with('first','second',profile)
            for missing in (([],['second']),(['first'],[])):
                with patch.object(mesh,'_mesh_phase',side_effect=missing):
                    rejected(run)
    print('both fixed DMS streams and the cross-check are mandatory PASS')


def m112_storage_inputs():
    from unittest.mock import patch
    import mesh_fault_linked as mesh
    img=SimpleNamespace(board='RF2000-X44')
    for powered,starts in ((False,[101]),(True,[106,107])):
        expected=[ms*16000 for ms in starts]
        with patch.object(mesh,'_fault_at',side_effect=lambda *args: [args[-1]]) as run:
            assert mesh.replay_fault_case(None,img,None,None,'M112',powered=powered)==expected
            assert [call.args[-1] for call in run.call_args_list]==expected
    print('X44 M112 powered storage and original control stimuli PASS')


def m112_stop_controls(device,nack,data):
    # NACK and STOP are complete on the bus. The software owner is still
    # waiting for service() to retire that very probe.
    from mesh_fault_linked import FaultWitness
    tx=dict(id=1,startWrite=10,stopWrite=90,stopComplete=100,addressByte=0xa0,
        addressAccepted=True,received=[],transmitted=[dict(value=b) for b in data])
    poll=dict(nack,id=2,stopWrite=1900,addressByte=0xa0,received=[])
    bus=SimpleNamespace(transaction=None,pending=None,status_pending=None,
        phase='idle',control=4,transactions=[tx,poll])
    last=dict(id=2,startWrite=200,owner=32,addressByte=0xa0,length=0)
    dms=SimpleNamespace(twi=bus,external_resets=[],external_owner=lambda x:x,
        external_frames=[dict(id=1,startWrite=10,completion=110),last])
    pointers={'TwiTransfer::active_':32,'TwiTransfer::activeBuffer_':36}
    c=SimpleNamespace(mem=bytearray(64),symget=lambda name,size:pointers[name])
    c.mem[39:43]=bytes((0xa0,0,0,5))
    w=SimpleNamespace(mode='M112',fg=SimpleNamespace(c=c,dms=dms,clock=SimpleNamespace(now=lambda:82000)),
        stores=[],offset=0,mesh=16,mesh_size=2,mesh_initial=bytes(2),eeprom=device)
    def check():return FaultWitness.header_before_readback(w,False)
    assert check()['committedImageVerified']
    for obj,key in ((c.mem,42),(last,'owner'),(last,'length'),(pointers,'TwiTransfer::activeBuffer_')):
        obj[key]^=1
        rejected(check)
        obj[key]^=1
    last['completion']=2100
    rejected(check)
    print('M112 requires the matching unretired NACK probe after STOP PASS')


def fault_program_controls():
    from mesh_fault_linked import verify_header_program
    from mesh_live_linked import ReadyAtAddressStart, initial_image, header, HEADER_ADDRESS
    device=ReadyAtAddressStart(initial_image())
    data=HEADER_ADDRESS.to_bytes(2,'big')+header(5)
    device.stop(dict(addressAccepted=True,addressByte=0xa0,
        transmitted=[dict(value=b) for b in data]),100)
    nack=dict(startWrite=200,addressStart=400,stopComplete=2000,addressAccepted=False,transmitted=[])
    ack=dict(startWrite=80200,addressStart=80400,stopComplete=81900,addressAccepted=True,transmitted=[])
    def verify(ee, probes, at, required=False):
        return verify_header_program(ee,100,probes,at,required)
    assert verify(device,[nack],80099,True)['programPending']
    assert device.pending is not None and device.memory==initial_image()
    rejected(lambda:verify(device,[],80099))
    rejected(lambda:verify(device,[nack],80100))
    device.advance(80100)
    m112_stop_controls(device,nack,data)
    assert verify(device,[nack],80100)['committedImageVerified']
    assert verify(device,[nack,ack],82000)['finalPollAck']
    rejected(lambda:verify(device,[nack],82000,True))
    rejected(lambda:verify(device,[ack],82000))
    # START before readiness, address on/after readiness, then the opposite cases.
    crossing=dict(ack,startWrite=79800,addressStart=80100)
    assert verify(device,[nack,crossing],82000)['finalPollAck']
    assert verify(device,[nack,dict(crossing,addressStart=80101)],82000)['finalPollAck']
    rejected(lambda:verify(device,[nack,dict(crossing,addressStart=80099)],82000))
    rejected(lambda:verify(device,[dict(crossing,addressAccepted=False)],82000))
    rejected(lambda:verify(device,[nack,dict(ack,addressStart=80200)],82000))
    rejected(lambda:verify(device,[nack,dict(ack,addressStart=81500)],82000))
    rejected(lambda:verify(device,[nack,ack,nack],82000))
    rejected(lambda:verify(device,[dict(nack,transmitted=[1])],82000))
    bad=deepcopy(device)
    bad.programs[0]['committedCycle']-=1
    rejected(lambda:verify(bad,[nack],82000))
    for address in (0,HEADER_ADDRESS):
        bad=deepcopy(device)
        bad.memory[address]^=1
        rejected(lambda:verify(bad,[nack,ack],82000))
    print('pending header and both committed pre-readback states PASS')


if __name__=='__main__':
    batched_credit()
    dms_extension_controls()
    paired_dms_schedules()
    m112_storage_inputs()
    fault_program_controls()
    host,reads=test(63);test(127);rejects();fixed_tail_release();capture_integrity();coverage_control(host,reads)
