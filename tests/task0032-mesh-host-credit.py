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
    first=dict(frameId=22,start=commits[200]['cycle'],hardwareEnd=commits[201]['cycle'],
               foregroundRxReads=deepcopy(commits[200:202]))
    prefix=dict(actualRx=dict(byteReads=deepcopy(wire[:200])))
    extra=dict(actualRx=dict(byteReads=wire),actualForeground=dict(rxCommittedReads=commits),
               actualDms=dict(transactionMotionAndRxOverlap=[first]))
    def service(credit):
        host=dict(limit=credit,minimumFrameStartPeriodCycles=16000,fixedTailRelease=None,
                  commands=[dict(wireStart=85*16000)])
        return dict(hostCredit=dict(closedLoop=host),storageIngress=dict(positiveIngressCoverage=True))
    tx=dict(transactionId=22,start=first['start'],end=first['hardwareEnd'],
            txFrameIds=[1],udreStarts=[first['start']+1])
    extra['actualCommands']=dict(twiOverlap=dict(transactions=[tx]))
    prefix['actualMeshLiveService']=service(63)
    extra['actualMeshLiveService']=service(63)
    def small():
        check_dms_extension(prefix,extra,credit=63)
    small()
    for field,value in (('txFrameIds',[]),('udreStarts',[]),('transactionId',21),('end',0)):
        old=tx[field]
        tx[field]=value
        rejected(small)
        tx[field]=old
    for row in (prefix,extra):
        host=row['actualMeshLiveService']['hostCredit']['closedLoop']
        for field,value in (('limit',127),('minimumFrameStartPeriodCycles',16001),
                            ('fixedTailRelease',dict(afterFrames=6,notBeforeCycle=1600000))):
            old=host[field]
            host[field]=value
            rejected(small)
            host[field]=old
        host['commands'][0]['wireStart']+=1
        rejected(small)
        host['commands'][0]['wireStart']-=1
    control=prefix.pop('actualMeshLiveService')
    control['storageIngress']['positiveIngressCoverage']=False
    prefix['actualMeshIngressCoverageControl']=dict(verifiedStorageAndMotion=control)
    small()
    extra['actualMeshLiveService']['storageIngress']['positiveIngressCoverage']=False
    rejected(small)
    del prefix['actualMeshIngressCoverageControl']
    prefix['actualMeshLiveService']=service(127)
    extra['actualMeshLiveService']=service(127)
    rejected(small)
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
            del row['actualMeshLiveService']['profile']
    for row,key in ((wire[199],'start'),(wire[199],'value'),(commits[200],'index'),
                    (commits[200],'value'),(first['foregroundRxReads'][0],'cycle')):
        row[key]^=1
        rejected(check)
        row[key]^=1
    first.update(start=commits[199]['cycle'],hardwareEnd=commits[200]['cycle']-1,
                 foregroundRxReads=commits[199:200])
    rejected(check)
    print('DMS extension requires the same prefix and real appended commits PASS')


def fault_program_controls():
    from mesh_fault_linked import verify_header_program
    from mesh_live_linked import ReadyAtAddressStart, initial_image, header, HEADER_ADDRESS
    device=ReadyAtAddressStart(initial_image())
    data=HEADER_ADDRESS.to_bytes(2,'big')+header(5)
    device.stop(dict(addressAccepted=True,addressByte=0xa0,
        transmitted=[dict(value=b) for b in data]),100)
    nack=dict(startWrite=200,addressStart=400,stopComplete=2200,addressAccepted=False,transmitted=[])
    ack=dict(startWrite=79752,addressStart=80200,stopComplete=81900,addressAccepted=True,transmitted=[])
    def verify(ee, probes, at, required=False):
        return verify_header_program(ee,100,probes,at,required)
    assert verify(device,[nack],80099,True)['programPending']
    assert device.pending is not None and device.memory==initial_image()
    rejected(lambda:verify(device,[],80099))
    rejected(lambda:verify(device,[nack],80100))
    device.advance(80100)
    assert verify(device,[nack],80100)['committedImageVerified']
    assert verify(device,[nack,ack],82000)['finalPollAck']
    rejected(lambda:verify(device,[nack],82000,True))
    rejected(lambda:verify(device,[ack],82000))
    # START before ready, recognition at or after ready is a real ACK.
    assert verify(device,[nack,dict(ack,addressStart=80100)],82000)['finalPollAck']
    rejected(lambda:verify(device,[nack,dict(ack,addressStart=80099)],82000))
    rejected(lambda:verify(device,[nack,dict(ack,startWrite=80200)],82000))
    rejected(lambda:verify(device,[dict(ack,addressAccepted=False)],82000))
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


def readback_controls():
    from mesh_fault_linked import verify_header_readback, POWERED_FAULT_START
    from mesh_live_linked import HEADER_ADDRESS, header
    start=POWERED_FAULT_START
    loss=dict(byte=dict(start=start),cycle=start+800)
    ack=dict(id=12,addressAccepted=True,transmitted=[],startWrite=start-10000,
             addressStart=start-9800,stopComplete=start-8000)
    pointer=dict(id=13,addressAccepted=True,addressByte=0xa0,startWrite=start-3000,
        addressStart=start-2800,stopWrite=start+2200,stopComplete=start+2360,
        transmitted=[dict(value=b) for b in HEADER_ADDRESS.to_bytes(2,'big')],received=[])
    read=dict(id=14,addressAccepted=True,addressByte=0xa1,startWrite=start+3000,
        addressStart=start+3200,stopWrite=start+40000,stopComplete=start+40160,
        received=[dict(address=a,value=b) for a,b in enumerate(header(5),HEADER_ADDRESS)],transmitted=[])
    bus=SimpleNamespace(transactions=[ack,pointer,read],transaction=None,pending=None,status_pending=None,
                        phase='idle',control=4,status=0xf8)
    frames=[dict(id=t['id'],owner=8100,addressByte=t.get('addressByte',0xa0),length=n,
                 startWrite=t['startWrite'],completion=t['stopComplete']+60)
            for t,n in zip(bus.transactions,(0,2,18))]
    def check():
        return verify_header_readback(bus,frames,loss,start+41000)
    assert check()['verifiedBytes']==18
    for obj,changes in ((vars(bus),dict(transaction=read,pending={},status_pending={},phase='stop-moving')),
                        (loss['byte'],dict(start=106*16000)),(loss,dict(cycle=pointer['stopWrite'])),
                        (ack,dict(addressAccepted=False)),(pointer,dict(received=[1],addressAccepted=False)),
                        (pointer['transmitted'][0],dict(value=0)),
                        (read,dict(received=read['received'][:-1],transmitted=[1],addressAccepted=False)),
                        (read['received'][-1],dict(address=0,value=0)),
                        (frames[1],dict(completion=read['startWrite'])),
                        (frames[2],dict(id=15,owner=0,length=17,addressByte=0xa0,completion=start+41000))):
        for key,value in changes.items():
            before=obj[key]
            obj[key]=value
            rejected(check)
            obj[key]=before
    print('sticky FE during pointer requires ACK and full header readback before admission PASS')


def stopped_probe_controls():
    from mesh_fault_linked import verify_stopped_probe
    poll=dict(id=3,addressByte=0xa0,addressAccepted=False,transmitted=[],received=[])
    bus=SimpleNamespace(transactions=[poll],transaction=None,pending=None,status_pending=None,
                        phase='idle',control=4,status=0xf8)
    frame=dict(id=3,owner=8000,addressByte=0xa0,length=0)
    def check(active=8000,buffer=8004,fields=(0xa0,0,0,5)):
        return verify_stopped_probe(bus,frame,active,buffer,fields)
    assert check()['stopAfterAddressNack']
    for obj,changes in ((vars(bus),dict(transaction=poll,pending={},status_pending={},
                                       phase='stop-moving',control=20,status=0x20)),
                        (poll,dict(id=2,addressAccepted=True,transmitted=[1],received=[1])),
                        (frame,dict(addressByte=0xa1,length=1,completion=1000))):
        for key,value in changes.items():
            before=obj.copy()
            obj[key]=value
            rejected(check)
            obj.clear()
            obj.update(before)
    rejected(lambda:check(active=0))
    rejected(lambda:check(buffer=8005))
    for fields in ((0xa1,0,0,5),(0xa0,1,0,5),(0xa0,0,1,5),(0xa0,0,0,2)):
        rejected(lambda:check(fields=fields))
    # Require all independent heated inputs in each control ordering.
    from unittest.mock import patch
    import mesh_fault_linked as faults
    img=SimpleNamespace(board='RF2000-X44')
    with patch.object(faults,'_fault_at',side_effect=lambda *args:[args[-3:]]):
        for order in ('early','late'):
            for fault in ('M112','sticky-FE'):
                assert faults.replay_fault_case(None,img,None,None,fault,order,True)==[
                    (order,True,t*16000) for t in (105,106,107)]
            assert faults.replay_fault_case(None,img,None,None,'M112',order)==[(order,False,101*16000)]
    print('M112 and FE heated triples and stopped NACK probe with active software owner PASS')


def paired_wire_coverage():
    from unittest.mock import patch
    import mesh_live_linked as mesh
    # Only the original tail input may serve as a negative control.
    # Keep both ADC-independent, fixed host schedules in both TWCR orders.
    tail=(6,100*16000)
    def case(*args):
        return [(args[4],args[5],args[7],args[9],args[10])]
    with patch.object(mesh,'_mesh_phase',side_effect=case):
        for board in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
            paired=board in ('RF1000','RF2000-X44')
            for order in ('early','late'):
                rows=mesh.replay_mesh_case(None,SimpleNamespace(board=board),None,None,63,
                                           order,tail_release=tail)
                expected=[(63,order,tail,85*16000,paired)]
                if paired:
                    expected.append((63,order,tail,85*16000+8000,False))
                assert rows==expected
    print('Deferred 63-byte wire controls and mandatory duplex witnesses PASS')


def mesh_status_orders():
    from mesh_live_linked import replay_mesh_orders,verify_mesh_orders
    from twi_peripheral import SingleShotAds
    from usart_tx import UsartTx
    # RF1000, 63-byte credit, original 20-command prefix. Transaction
    # 24 starts with two old bytes and the conversion ends in SCL bit 1.
    key=(1,2079854,2081294,2080000)
    def run(tx,status_order=None):
        sensor=SingleShotAds(status_order=status_order)
        received=[sensor.byte(i,start,start+1440)
                  for i,start in enumerate((2064611,2072307,2079854))]
        sensor.advance(2081294)
        busy=received[2]['value']==0x9c
        twi=dict(sensor=sensor.report(),controlReadOrder='early',
                 transactions=[dict(id=24,addressByte=0x93,startWrite=2050532,received=received)])
        def frame(i,phase,data):
            return dict(id=i,phase=phase,completion=dict(transfer=dict(bytes=data)))
        first=frame(24,4,[v['value'] for v in received])
        first['gaugeReturn']=dict(state=dict(sequence=0,historySize=0,phase=4 if busy else 5))
        fresh=[0xfb,0x2e,0x1c]
        frames=[first]+([frame(25,4,fresh)] if busy else [])+[frame(26,5,fresh),frame(27,3,[])]
        # A real empty-buffer TX tie only on the busy branch.
        if busy:
            tx.write(1,17)
            tx.write(704,23)
            tx.advance(2000)
        return dict(actualPeripherals=dict(actualTwi=twi),actualTx=tx.report(),
                    actualDms=dict(frames=frames,publications=[dict(frameId=26)]))
    rows=replay_mesh_orders(run)
    assert len(rows)==3
    verify_mesh_orders(rows,key)
    for i in range(3):
        rejected(lambda:verify_mesh_orders(rows[:i]+rows[i+1:],key))
        rejected(lambda:verify_mesh_orders(rows+[rows[i]],key))
        for field in ('byteStart','byteComplete','conversionReadyCycle','resultId','value','statusSample'):
            invalid=deepcopy(rows)
            byte=invalid[i]['actualPeripherals']['actualTwi']['transactions'][0]['received'][2]
            if field=='statusSample':
                del byte[field]
            else:
                byte[field]+=1
            rejected(lambda:verify_mesh_orders(invalid,key))
        invalid=deepcopy(rows)
        invalid[i]['actualDms']['frames'][0]['phase']=5
        rejected(lambda:verify_mesh_orders(invalid,key))
    invalid=deepcopy(rows)
    invalid[0]['actualTx']['emptyCompletionStore']['cycle']+=1
    rejected(lambda:verify_mesh_orders(invalid,key))
    rejected(lambda:verify_mesh_orders([rows[0],rows[0],rows[2]],key))
    rejected(lambda:verify_mesh_orders(rows,(1,2079855,2081295,2080000)))
    assert replay_mesh_orders(lambda tx:tx.report())==[UsartTx().report()]
    print('RF1000 credit 63 ADS status outcomes and per-branch TX orders PASS')


if __name__=='__main__':
    paired_wire_coverage()
    mesh_status_orders()
    dms_extension_controls()
    fault_program_controls()
    readback_controls()
    stopped_probe_controls()
    host,reads=test(63);test(127);rejects();fixed_tail_release();capture_integrity();coverage_control(host,reads)
