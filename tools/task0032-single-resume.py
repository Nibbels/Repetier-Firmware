"""Linked resume after a fixed pause with hot E0, bed compensation and Advance.

Arguments: pinned harness, pair directory, board, count, first byte completion of command 33
(or 0 for normal credit), earliest restart of command 34 in CPU clocks.
Append 99, 98 or 90 to set a warm feed in tenths of a mm/s. In this mode
use count 32 for the bound or 34 for a full replay and pass both times as
zero. Only the modal speed of the queued commands changes. The prepared
three-segment carry-in and the bytes on the wire remain identical.
"""
from pathlib import Path
from contextlib import nullcontext
import json
import runpy
import sys
import struct
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

D = Path(__file__).parent.resolve()
loader = runpy.run_path(str(D/'task0032-single-replay.py'))
pair = loader['PAIR']


# First/last eligible byte completion, tightest completion and remaining
# cycles for the first byte. The full 34-command replay checks that read.
FEEDS = {
    ('RF2000-Single', 99): (2825385, 10402304, 2883460, 109),
    ('RF2000-Single', 98): (2824873, 10404951, 5504861, 214),
    ('RF2000-Single', 90): (2824425, 10400583, 3014419, 109),
    ('RF2000-X44', 99): (2823658, 10402585, 2883575, 206),
    ('RF2000-X44', 98): (2823209, 10405314, 5504878, 202),
    ('RF2000-X44', 90): (2823018, 10401718, 3014392, 97),
}
WIRE32 = 'cbc6a907597eae6ebd22e27bb7da1d8490788b204288418f11c0f46fd6b0ceaa'
WIRE34 = '5c473ad98f4421f7dd83a7cbe1034a7d3fa88293b9ac8608b4da12dd3f267abd'


def run(harness, evidence, board, count, at, restart, probe=None, *, feed10=100, burst=False):
    archive = evidence.with_suffix('.zip')
    assert board in pair['BOARDS'] and count in (32,34,38)
    assert restart in (0,8000000,12800000)
    if at == 8388554:
        assert count == 34 and restart == 0
    assert at in ((0, 6422282, 6422182) if board == 'RF2000-Single' else (0, 6422282, 6422528, 8388554))
    if feed10 != 100:
        assert count in (32,34) and not (at or restart) and (probe is None or burst)
        first, last, arrival, reserve = FEEDS[board,feed10]
        if count == 34:
            at = arrival
    if burst:
        assert count == 34 and at and not restart and probe is not None
    with TemporaryDirectory() as work:
        tools = loader['specialize'](Path(work), harness, archive)
        sys.path.insert(0,str(tools/'task0032-planner'))
        import g1_stream_linked as stream
        import late_frontier as lf
        from warmup_observer import observe_warmups, WarmQueue
        from nested_e_linked import OUTPUT
        with ZipFile(archive) as z:
            for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                         board+'/symbols.txt',board+'/disassembly.txt',board+'/build/Repetier.ino.hex'):
                assert (evidence/path).read_bytes()==z.read(path)
            assert pair['digest'](evidence/board/'build/Repetier.ino.hex')==pair['EXPECTED'][board]
        mod,img,summary,irq,transport,_=stream.load_inputs(evidence,archive,board)
        assert summary['sha']==pair['BASE'] and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
        name='late-frontier'
        grants = 9 if restart>8000000 else 6
        stream.CASES[name]=dict(count=count,xQuantum=8.,eQuantum=3.5,prefixSlots=144,
            start=85*16000,finishMs=grants*100+50,scopeMs=grants*100+90,thermalPasses=grants)

        def trial(tx, fade):
            from planner_foreground import fget, fput
            init = stream.initialize_planner

            def preset(c, *args, **kw):
                initial = init(c, *args, **kw)
                assert fget(c, 'Printer::feedrate') == 10 and c.symget('Printer::feedrateMultiply',2) == 100
                if feed10 != 100:
                    fput(c, 'Printer::feedrate', feed10/10)
                return initial

            with patch.object(stream, 'initialize_planner', preset):
                row = stream.trial(mod,img,irq,transport,name,tx,slope=fade)
            modal = row['actualCommands']['modalState']
            assert modal['Printer::feedrate'] == struct.pack('<f', feed10/10).hex()
            if count in (32,34):
                assert row['inputFrameSha256'] == (WIRE32 if count == 32 else WIRE34)
            return row

        if count == 32:
            # Remove the tail. Until the first RX selection its arrival
            # cannot change CPU state in this model. Bound the first read
            # over the entire remaining finite observation, including idle.
            assert at == restart == 0 and probe is None
            assert transport['rx'] and all(x['first_read']==[33] and x['reads']==1 for x in transport['rx'])
            lf.self_test()
            def prefix(tx):
                fade = lf.Fade(40,grants)
                with observe_warmups():
                    row = trial(tx, fade)
                heat = lf.common(row)
                assert heat['rx'] == 32*18 and heat['grants'] == grants
                assert len(row['hostCredit']['acknowledgements']) == 32
                slots = fade.clock.rx_slot
                result = lf.first_read(row,slots)
                if feed10 != 100:
                    assert (result['firstEligible'],result['lastEligible']) == (first,last)
                    assert (result['complete'],result['slack']) == (arrival,reserve)
                    print('MODAL BOUND', board, feed10, result, 'releaseProof=false', flush=True)
                    return result
                local = lf.frontier(slots.gaps,6422282-320,6422282+319)
                expected = ((6422182,21) if board=='RF2000-Single' else (8388554,291))
                assert (result['complete'],result['slack']) == expected
                assert (local['complete'],local['slack']) == (
                    (6422182,21) if board=='RF2000-Single' else (6422528,374))
                if board == 'RF2000-Single':
                    assert (6422181,6423408) in slots.gaps
                    activation, = [e for e in row['actualForeground']['interruptAdmissions']
                                   if e['cycle'] == 6422547]
                    assert activation['vector'] == 17
                    print('SOLO_GAP', slots.longest, activation, flush=True)
                print('FIRST',board,result,'local',local,'releaseProof=false',flush=True)
                return result
            return lf.replay_store_orders(prefix)

        class Late(lf.CreditHost):
            def __init__(self,*args,**kw):
                super().__init__(*args,**kw,tail_release=(32,at-lf.OFFSET) if at else None)

            def _fill(self,now):
                if burst and len(self.scheduled)==32:
                    self.frame_period=18*640
                if len(self.scheduled)==33:
                    self.next_start=max(self.next_start,restart)
                super()._fill(now)

        original=WarmQueue.begin
        def begin(self,slot):
            original(self,slot)
            c=self.c
            state=[self.current_line(), self.clock.now(), c.symget(OUTPUT,2,signed=True),
                   c.symget(OUTPUT,2,2,signed=True), c.symget(OUTPUT,1,13,signed=True),
                   c.symget(OUTPUT,1,14), c.mem[0x6e]&2, self.clock.due]
            observed.append(state)

        joint = runpy.run_path(str(D/'task0032-single-joint.py')) if probe is None and feed10 == 100 else None

        def replay(tx):
            observed.clear()
            with patch.object(stream,'CreditHost',Late),observe_warmups(resume_at=33 if at==8388554 or feed10!=100 else 34),patch.object(WarmQueue,'begin',begin):
                with joint['observe'](fade=True) if joint else nullcontext() as slots:
                    row=trial(tx, lf.TailFade(40,grants))
            heat=lf.common(row)
            stats=lf.analyze(json.loads(json.dumps(row)),board,name)
            h,p,e=(row[k] for k in ('hostCredit','actualPlanner','extrusion'))
            assert len(h['acknowledgements'])==len(row['actualCommands']['executions'])==len(p['publications'])==count
            assert h['limit']==127 and h['peakReservedBytes']==126 and heat['rx']==18*count and heat['grants']==grants
            assert e['finalLead']==e['finalPending']==p['countEvents'][-1]['count']==0
            assert p['signedNominalXYZ']==[432+8*count,0,0]
            assert p['signedPhysicalXYZ']==[432+8*count,0,row['slope']['finalTarget']-row['slope']['initialTarget']]
            assert e['nominalSteps']==7*count//2 and e['signedPhysicalSteps']==e['nominalSteps']+row['slope']['extra']
            assert stats['ovfAck']<16384 and stats['pwmRearm']<4032 and stats['fifoSlack']>0
            if at:
                assert h['commands'][32]['wireStart']==at-lf.OFFSET
            if restart:
                assert h['commands'][33]['wireStart']==restart
            rx = row['actualRx']['byteReads']
            if burst:
                # The parent runs to final ACK and E drain. Only the
                # two already credited frames after the prefix touch.
                starts = [c['wireStart'] for c in h['commands']]
                assert all(y-x >= 18*800 for x, y in zip(starts[:-2], starts[1:-1]))
                assert h['minimumFrameStartPeriodCycles'] == starts[-1]-starts[-2] == 18*640
                assert len(rx) == 612 and all(a['status'] == 0 for a in rx)
                assert all(u['complete'] == at+640*j for j,u in enumerate(rx[-36:]))
                assert e['signedPhysicalSteps'] == 123 and heat['rx'] == 612
                return (stats['fifoSlack'], e['maximumObservedPending'], stats['ovfAck'],
                        stats['pwmRearm'], h['acknowledgements'][-1]['receivedAt'])
            spans = row['actualForeground']['jointSpans']
            def latency(read):
                a, b = read['complete'], read['readComplete']
                overlap = [[s['vector'],s['start'],s['end'],s['nested']] for s in spans
                           if s['start'] < b and s['end'] > a]
                return [read['id'],a,b,overlap]
            window = [latency(r) for r in rx[32*18:33*18]]
            assert window[0][0] == 32*18 and (not at or window[0][1] == at)
            profiles = [(a['generation'], a['deltaSigned'], a['maximumRate'], a['leadGain'])
                        for a in p['activations'] if a['generation'] > 0]
            periods = [(a['generation'], a['period']) for a in row['armedPrimaryPeriods']
                       if a['generation'] > 0]
            if feed10 != 100:
                assert window[0][2] == arrival + 1280 - reserve
                assert [v[1] for v in window] == [arrival + 640*j for j in range(18)]
                assert e['signedPhysicalSteps'] == 123 and heat['rx'] == 612
                edges = [(v['cycle'], v['generation']) for v in p['physicalXYZEdges']
                         if v['value'] and v['axis']=='X' and v['generation']>0]
                debt = runpy.run_path(str(D/'task0032-single-debt.py'))
                print('MODAL DEBT', board, feed10, debt['trace'](board, profiles, periods, edges, e),
                      'releaseProof=false', flush=True)
                print('MODAL READ', board, feed10, 'first', reserve, 'all', stats['fifoSlack'],
                      'net', e['signedPhysicalSteps'], 'releaseProof=false', flush=True)
                return
            result=dict(window=window,board=board,count=count,at=at,restart=restart,wire=row['inputFrameSha256'],heat=heat,stats=stats,
                joint=joint['analyze'](row,slots) if joint else None,
                profiles=profiles,periods=periods,
                nominal=p['signedNominalXYZ'],actual=p['signedPhysicalXYZ'],e=e,queue=p['countEvents'],resume=observed,
                ack=h['acknowledgements'],commands=h['commands'],tx=row['actualTx'].get('emptyCompletionStore'),
                x=[(v['cycle'],v['generation']) for v in p['physicalXYZEdges'] if v['value'] and v['axis']=='X'],
                releaseProof=False)
            print('TRIAL',json.dumps(result,separators=(',',':')),flush=True)
        observed=[]
        if probe is not None:
            return lf.replay_store_orders(lambda tx: probe(Late, tx, replay))
        lf.replay_store_orders(replay)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (7,8):
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], *map(int,sys.argv[4:7]),
        feed10=int(sys.argv[7]) if len(sys.argv)==8 else 100)
