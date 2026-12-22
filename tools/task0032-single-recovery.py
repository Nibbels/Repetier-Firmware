"""One corrupt Binary V2 command while printing, one outstanding request.

Drive the external serial pins of the pinned RF2000-Single replay. The
warm prefix, parser, timer, PWM, motion and host credit checks still run.
"""
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

D = Path(__file__).resolve().parent
load = runpy.run_path(str(D/'task0032-single-replay.py'))
edit = load['edit']
BOARD = 'RF2000-Single'
REPLY = b'Error:Wrong checksum\r\n\r\nResend:34\r\nok\r\n'


def damaged(packet):
    assert len(packet) == 18
    return packet[:-1]+bytes([packet[-1]^1])


def observers(tools):
    # The healthy fixture expects one complete frame and one response
    # per command. Account for the rejected frame and control bytes
    # separately. No edits to CPU state, firmware, or device simulation.
    root = tools/'task0032'
    cmd = root/'command_foreground.py'
    edit(root/'foreground_fixture.py', '        row = self.pending_rx_read',
         '''        row = self.pending_rx_read
        if pc == 0x13318:
            # Authenticated Solo image. Recovery rearms the empty ring.
            assert row is None and not self.c.flag(7)
            assert self.rx_base == 0x520 and self.rx_size == 256
            assert value == self.c.mem[0x620] == self.c.mem[0x621] == 612 % 256
            assert len(self.rx_reads) == 612 and not hasattr(self,'rearm_at')
            self.rearm_at = cycle
            return''')
    edit(cmd,'        self.frame_rejection=None',f'''        self.frame_rejection=None
        self.control=b''
        self.expected_control={REPLY!r}
        self.rejected=[]''')
    edit(cmd,'        assert raw==(expected', '''        if len(self.frames)==33 and not self.rejected:
            assert raw==expected[:-1]+bytes([expected[-1]^1]) and len(self.admitted)==33
            assert self.c.get(self.session,4)==33 and self.pending==0
            return dict(rejected=True,rawFrameHex=raw.hex(),address=ptr)
        assert raw==(expected''')
    edit(cmd,'    def check_frame_publication(self,d):','''    def check_frame_publication(self,d):
        if d.get('rejected'):
            assert self.c.get(self.session,4)==33 and self.pending==0
            assert len(self.admitted)==len(self.staged)==len(self.published)==33
            self.rejected.append(self.clock.now())
            return''')
    edit(cmd,'            self.frames.append(witness)',"""            if not witness.get('rejected'):
                self.frames.append(witness)""")
    edit(cmd,"            self.frames.append(dict(start=row['start'],end=row['end'],**d))",
         """            if not d.get('rejected'):
                self.frames.append(dict(start=row['start'],end=row['end'],**d))""")
    edit(cmd,"        elif kind=='span':\n            count=c.r[22];ptr=c.pair(24)", """        elif kind=='span':
            count=c.r[22];ptr=c.pair(24)
            if not self.pending:
                assert len(self.admitted)==33 and count
                data.update(kind='control',before=len(self.control),amount=count)
                return""")
    edit(cmd,"        elif kind=='span':\n            assert self.c.r[24]", """        elif kind=='control':
            assert self.c.r[24]==1 and len(self.control)==d['before']+d['amount']
        elif kind=='span':
            assert self.c.r[24]""")
    edit(cmd,'            assert count and self.pending',"""            if not self.pending:
                assert count and len(self.admitted)==33
                self.control+=bytes(c.mem[self.tx+((self.head+i)&63)] for i in range(count))
                assert self.expected_control.startswith(self.control),self.control
                self.head=value
                return
            assert count and self.pending""")
    edit(cmd,"            assert c.symget('UsbSerial::txPublished_',2)==total",
         """            total+=len(self.control)
            assert c.symget('UsbSerial::txPublished_',2)==total""")
    edit(cmd,"        assert tx_report['wireBytes']==list(acknowledgements(self.lines))",
         """        assert len(self.rejected)==1 and self.control==self.expected_control
        assert bytes(tx_report['wireBytes'])==acknowledgements(self.lines[:-1])+self.control+acknowledgements(self.lines[-1:])""")
    edit(cmd,"            frames=tx_report['completedFrames'][cursor:cursor+count]",
         """            if published['line']==34:cursor+=len(self.control)
            frames=tx_report['completedFrames'][cursor:cursor+count]""")
    edit(root/'mesh_host_credit.py',"sum(r['bytes'] for r in self.scheduled)==len(self.rx.frames)",
         "sum(r['bytes'] for r in self.scheduled)+31+18==len(self.rx.frames)")
    edit(root/'g1_stream_linked.py',"    wire=b''.join(manifest.frames)",
         """    wire=host.wire()
    assert commands['inputHex']==b''.join(manifest.frames).hex()
    commands['rejectedAt']=fg.commands.rejected[0]
    commands['rearmAt']=fg.rearm_at""")


def sender(base, restart):
    class Replay(base):
        extra_at = None

        def _fill(self, now):
            # Keep only N34 outstanding when injecting the checksum error.
            original = self.frames
            try:
                self.frames = original[:-1]
                if len(self.received) >= 33:
                    self.frames += (damaged(original[-1]),)
                super()._fill(now)
            finally:
                self.frames = original

        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            assert len(self.frames)==34 and self.ack_frames[-1]==b'ok 34\r\n'
            self.ack_frames=self.ack_frames[:-1]+(REPLY+self.ack_frames[-1],)

        def observe(self, now, tx):
            super().observe(now,tx)
            if self.ack_line==33 and self.ack_byte==len(REPLY) and self.extra_at is None:
                assert self.outstanding==18 and len(self.received)==33
                assert len(self.rx.frames)==34*18
                self.extra_at=max(now+1,tx.completed[self.tx_index-1]['complete']+640,restart)
                at=self.extra_at
                for value in bytes(31)+self.frames[-1]:
                    i=len(self.rx.frames)
                    assert at>self.rx.last_cycle and self.rx.frames[-1]['start']+640<=at
                    self.rx.frames.append(dict(id=i,start=at,complete=at+616,value=value,status=0))
                    self.rx.events.extend(((at,'start',i),(at+616,'complete',i)))
                    at+=640

        def wire(self):
            assert self.extra_at is not None
            return b''.join(self.frames[:-1])+damaged(self.frames[-1])+bytes(31)+self.frames[-1]
    return Replay


def validate(row, restart):
    """Match physical arrivals, control response, all admission and step ledgers."""
    from hashlib import sha256
    resume = runpy.run_path(str(D/'task0032-single-resume.py'))
    debt = runpy.run_path(str(D/'task0032-single-debt.py'))
    commands, planner, host = (row[k] for k in ('actualCommands','actualPlanner','hostCredit'))
    e, rx, tx = row['extrusion'], row['actualRx'], row['actualTx']
    good = bytes.fromhex(commands['inputHex'])
    assert sha256(good).hexdigest()==resume['WIRE34'] and len(good)==612
    wire = good[:-18]+damaged(good[-18:])+bytes(31)+good[-18:]
    assert row['inputFrameSha256']==sha256(wire).hexdigest()
    assert rx['udrReads']==rx['softwareRingConsumedBytes']==row['inputBytes']==len(wire)==661
    assert not rx['lostByteIds'] and not rx['dorEvents'] and not rx['firmwareLossFlags']
    reads = rx['byteReads']
    assert bytes(v['value'] for v in reads)==wire
    assert all(v['id']==i and not v['status'] and 0<v['readComplete']-v['complete']<1280
               for i,v in enumerate(reads))
    prefix = b''.join(('ok %d\r\n'%i).encode() for i in range(1,34))
    frames = tx['completedFrames']
    assert bytes(v['value'] for v in frames)==prefix+REPLY+b'ok 34\r\n'
    sent = frames[len(prefix)+len(REPLY)-1]['complete']
    last = reads[612]['start']
    assert last==max(restart,sent+640)
    assert [v['start'] for v in reads[612:]]==[last+640*i for i in range(49)]
    assert host['peakReservedBytes']<=host['limit']==127
    assert host['acknowledgements'][-2]['receivedAt']<=host['commands'][-1]['queued']<reads[594]['start']
    assert reads[611]['readComplete']<commands['rejectedAt']<commands['rearmAt']<sent<last
    assert reads[-1]['readComplete']<commands['admissions'][-1]['cycle']<commands['ackTimeline'][-1]['publicationCycle']
    assert commands['ackTimeline'][-1]['wireComplete']==host['acknowledgements'][-1]['wireComplete']==frames[-1]['complete']
    lines = list(range(1,35))
    for key in ('admissions','ackTimeline','retirements'):
        assert [x['line'] for x in commands[key]]==lines
    assert [x['decoded']['line'] for x in commands['executions']]==lines
    assert [v['generation'] for v in planner['publications']]==lines
    assert [v['generation'] for v in planner['retirements']]==[-3,-2,-1]+lines
    acts = planner['activations']
    assert [v['generation'] for v in acts]==[-3,-2,-1]+lines
    edges = [(v['cycle'],v['generation']) for v in planner['physicalXYZEdges'] if v['axis']=='X' and v['value']]
    assert [g for _,g in edges]==[g for g in [-3,-2,-1]+lines for _ in range(144 if g<0 else 8)]
    periods = [(v['generation'],v['period']) for v in row['armedPrimaryPeriods']]
    assert [g for g,_ in periods]==[g for _,g in edges]
    assert all(y-x>=p>0 for (x,_),(y,_),(_,p) in zip(edges,edges[1:],periods[1:]))
    assert planner['signedPhysicalXYZ']==[704,0,-8] and planner['signedNominalXYZ']==[704,0,0]
    queue = planner['countEvents']
    rejected = commands['rejectedAt']
    assert [v['count'] for v in queue if v['cycle']<=rejected][-1]==24
    assert any(rejected<t<sent for t,_ in edges)
    empty = [x['cycle'] for x in queue if not x['count']]
    assert len(empty)==1+bool(restart) and empty[-1]>edges[-1][0]

    # Validate braking on the real last segment, immediately before
    # starvation or at the normal end for the prompt reply.
    stop = 33 if restart else 34
    braking = [p for g,p in periods if g==stop]
    assert braking==[10506,10506,10548,11178,12684,15045,19608,47338]
    assert (acts[stop+2]['startRate'],acts[stop+2]['endRate'])==(1523,0)
    assert acts[-1]['startRate']==(0 if restart else 1523) and acts[-1]['endRate']==0
    assert e['nominalSteps']==119 and row['slope']['extra']==4
    assert e['signedPhysicalSteps']==sum(v['sign'] for v in e['pulses'])==123
    assert not e['finalLead'] and not e['finalPending']
    profiles = [(a['generation'],a['deltaSigned'],a['maximumRate'],a['leadGain']) for a in acts[3:]]
    debt['trace'](BOARD,profiles,periods[432:],edges[432:],e)
    minima = debt['pulse_limits'](e)
    assert sum(v['delta'] for v in e['publications'] if v['kind']=='lead' and v['cycle']<=rejected)==6

    per = row['actualPeripherals']
    grants = per['actualPoweredLease']['grants']
    assert len(grants)==len(per['watchdogResetInstructions'])==row['actualForeground']['thermalCompletions']
    assert len(grants)==(9 if restart==12800000 else 6)
    assert all(g['duty']==255 for g in grants) and per['actualPoweredLease']['minimumObservedLeaseLeftTicks']>0
    assert not per['adc']['lostResultsWhileLocked']
    final_tail = e['pulses'][-1]['cycle']-empty[-1]
    assert 0<final_tail<debt['pause_family'](BOARD)['drainClocks']
    tail = idle_grants = 0
    if restart:
        assert edges[-9][0]<empty[0]<last<commands['admissions'][-1]['cycle']<edges[-8][0]
        before = [v for v in e['publications'] if v['cycle']<last]
        assert [sum(v['delta'] for v in before if v['kind']==k) for k in ('base','ecmp','lead')]==[115,4,0]
        emitted = [v for v in e['pulses'] if v['cycle']<last]
        assert sum(v['sign'] for v in emitted)==119
        tail = emitted[-1]['cycle']-empty[0]
        assert 0<tail<debt['pause_family'](BOARD)['drainClocks']
        assert emitted[-1]['fall']<last
        idle_grants = sum(emitted[-1]['fall']<g['cycle']<last for g in grants)
        if restart==12800000:
            assert idle_grants>=3
    return dict(rejected=rejected,rearmed=commands['rearmAt'],requestComplete=sent,
                retry=last,admitted=commands['admissions'][-1]['cycle'],empty=empty,
                advanceTail=tail,idleGrants=idle_grants,net=123,peak=e['maximumObservedPending'],
                finalTail=final_tail,minima=minima,releaseProof=False)


def controls(row, restart):
    """Each corrupted witness must fail independently."""
    cmd = row['actualCommands']
    mutations = [
        (row['actualRx']['byteReads'][611],'value',lambda v: v^1),
        (row['actualTx']['completedFrames'][-9],'value',lambda v: v^1),
        (row['actualRx']['byteReads'][612],'start',lambda v: v-640),
        (cmd['admissions'][-1],'cycle',lambda _: cmd['rejectedAt']),
        (cmd['executions'][-1]['decoded'],'line',lambda _: 33),
        (row['actualPlanner']['retirements'][-1],'generation',lambda _: 33),
        (row['armedPrimaryPeriods'][-1 if not restart else -9],'period',lambda _: 10506),
        (row['extrusion']['pulses'][-1],'sign',lambda _: 0),
        (row['extrusion'],'finalPending',lambda _: 1),
        (row['actualPeripherals']['actualPoweredLease']['grants'][3],'duty',lambda _: 0)]
    for obj,key,change in mutations:
        with patch.dict(obj,{key:change(obj[key])}):
            try:
                validate(row,restart)
            except AssertionError:
                continue
            raise AssertionError(('missed fault',key))
    return len(mutations)


def run(harness, evidence, restart):
    assert restart in (0,8000000,12800000)
    archive=evidence.with_suffix('.zip')
    with TemporaryDirectory() as work:
        tools=load['specialize'](Path(work),harness,archive)
        observers(tools)
        sys.path.insert(0,str(tools/'task0032-planner'))
        import g1_stream_linked as stream
        import late_frontier as lf
        from warmup_observer import observe_warmups
        mod,img,summary,irq,transport,_=stream.load_inputs(evidence,archive,BOARD)
        case='late-frontier'
        grants=9 if restart==12800000 else 6
        stream.CASES[case]=dict(count=34,xQuantum=8.,eQuantum=3.5,prefixSlots=144,
            start=85*16000,finishMs=100*grants+50,scopeMs=100*grants+90,thermalPasses=grants)
        def trial(tx):
            with patch.object(stream,'CreditHost',sender(stream.CreditHost,restart)),observe_warmups(resume_at=34):
                row=stream.trial(mod,img,irq,transport,case,tx,slope=lf.TailFade(40,grants))
            result=validate(row,restart)
            result['heat']=lf.common(row)
            stats=lf.analyze(json.loads(json.dumps(row)),BOARD,case)
            result['timing']={k:stats[k] for k in ('ovfAck','pwmRearm','udr','fifoSlack')}
            return result,row
        first,second=lf.replay_store_orders(trial)
        assert first[0]==second[0]
        print('RECOVERY',BOARD,first[0],'orders',2,'controls',controls(first[1],restart),flush=True)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),int(sys.argv[3]))
