"""Linked resume after a fixed pause with hot E0, bed compensation and Advance.

Arguments: pinned harness, pair directory, board, count, first byte completion of command 33
(or 0 for normal credit), earliest restart of command 34 in CPU clocks.
"""
from pathlib import Path
import json
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

D = Path(__file__).parent.resolve()
loader = runpy.run_path(str(D/'task0032-single-replay.py'))
pair = loader['PAIR']


def run(harness, evidence, board, count, at, restart):
    archive = evidence.with_suffix('.zip')
    assert board in pair['BOARDS'] and count in (34,38)
    assert restart in (0,8000000,12800000)
    assert at in (0,6422282)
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

        class Late(lf.CreditHost):
            def __init__(self,*args,**kw):
                super().__init__(*args,**kw,tail_release=(32,at-lf.OFFSET) if at else None)

            def _fill(self,now):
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

        def replay(tx):
            observed.clear()
            with patch.object(stream,'CreditHost',Late),observe_warmups(resume_at=34),patch.object(WarmQueue,'begin',begin):
                row=stream.trial(mod,img,irq,transport,name,tx,slope=lf.TailFade(40,grants))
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
            result=dict(board=board,count=count,at=at,restart=restart,wire=row['inputFrameSha256'],heat=heat,stats=stats,
                nominal=p['signedNominalXYZ'],actual=p['signedPhysicalXYZ'],e=e,queue=p['countEvents'],resume=observed,
                ack=h['acknowledgements'],commands=h['commands'],tx=row['actualTx'].get('emptyCompletionStore'),
                x=[(v['cycle'],v['generation']) for v in p['physicalXYZEdges'] if v['value'] and v['axis']=='X'],
                releaseProof=False)
            print('TRIAL',json.dumps(result,separators=(',',':')),flush=True)
        observed=[]
        lf.replay_store_orders(replay)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], *map(int,sys.argv[4:]))
