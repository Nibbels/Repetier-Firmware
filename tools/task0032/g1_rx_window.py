#!/usr/bin/env python3
"""Measure foreground availability in the last busy interval before RX loss.

Use the same archive and verified --work directory as g1_combined_matrix.py.
All times are 16 MHz CPU clocks. No writes to the model or the firmware.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import zlib

from g1_rx_cost import intervals
from g1_combined_check import verify
from g1_combined_matrix import cases, name
from g1_combined_sweep import Sweep, RxStop
from g1_ratio_matrix import SHA, DIGEST
from unittest.mock import patch
import g1_energy_witness as energy
from g1_stream_linked import trial, load_inputs
from usart_tx import replay_store_orders

BOARD='RF2000'
MS=16000


class Observer(Sweep):
    def setup(self,fg,spans,pulses,publications):
        super().setup(fg,spans,pulses,publications)
        self.fg=fg
        self.spans=spans

    def snapshot(self,stop):
        fg=self.fg
        # A loss is observed in the USART interrupt. The foreground
        # slices are closed, the final interrupt has no return yet.
        active=[(fg.calls[v['function']]['name'],v['depth'],v['start'],stop)
                for v in fg.active]
        calls=[(x['name'],v['depth'],v['start'],v['end'])
               for x in fg.calls.values() for v in x['completed']]
        return dict(stop=stop,foreground=fg.slices,spans=self.spans,
                    last=fg.interruptions[-1],functions=calls+active)


def capture(archive,evidence,job,source,doc):
    b,k,mode,feed,t,d=job
    assert b==BOARD and k=='sweep'
    mod,image,summary,irq,link,_=load_inputs(evidence,archive,b)
    assert summary['sha']==SHA
    assert doc['elf']==summary['targets'][b]['elf_sha256']
    assert doc['rows'][0]['status']=='rx-loss'

    def run(tx):
        probe=Observer(argparse.Namespace(advance=mode,feed=feed,offset=d))
        witnesses=[]
        class Retained(energy.QueueEnergyBoundaries):
            def __init__(self,*args,**kwargs):
                super().__init__(*args,**kwargs)
                witnesses.append(self)
        try:
            # Keep simulator progress separate from the machine-readable result.
            with redirect_stdout(sys.stderr), patch.object(energy,'QueueEnergyBoundaries',Retained):
                trial(mod,image,irq,link,k,tx,workload=probe)
        except RxStop as stop:
            point=stop.args[0]
            assert json.loads(json.dumps(probe.case))==doc['work']
            assert json.loads(json.dumps(point))==doc['rows'][0]['loss']
            result=probe.snapshot(point['cycle'])
            owner,=witnesses
            result['arms']=list(completed_arms(owner.records))
            return result
        raise AssertionError('Expected observed RX loss')
    snap,=replay_store_orders(run)
    snap.update(sha=SHA,digest=DIGEST,raw=source)
    return snap


def busy_start(wire,drain,depth):
    # Count the byte read from UDR up to publication of the tail by
    # foreground code. ISR-to-ring handoff time is included.
    ins=[r['readComplete'] for r in wire]
    outs=[r['cycle'] for r in drain]
    assert all(x<y for x,y in zip(ins,ins[1:]))
    assert all(x<y for x,y in zip(outs,outs[1:]))
    assert 0<depth<=128 and len(ins)==len(outs)+depth and ins[-1]>outs[-1]
    assert set(ins).isdisjoint(outs)
    before=[i-bisect_right(outs,d) for i,d in enumerate(ins)]
    # The target is the first peak in the comment train, after the
    # command preamble. Loss still requires an intact prefix everywhere.
    assert min(before)==0 and max(before[:108])<127
    assert max(before[108:-1])<depth-1 and before[-1]==depth-1
    empty=max(i for i,v in enumerate(before) if v==0)
    assert empty>=108 and outs[empty-1]<ins[empty]
    assert all(v>0 for v in before[empty+1:])
    return empty


def costs(s,a,b):
    # Times from the closed foreground slices, not inclusive function costs.
    # An interrupted command cannot be billed for its preemption.
    assert 0<a<b<=s['stop']
    def clip(x,y):
        return max(0,min(y,b)-max(x,a))
    last=s['last']
    # The RX ISR can also preempt Timer1. Charge nested cycles to the
    # outer vector, including the unfinished interval at the cut.
    if last:
        assert last['vector'] in (17,25) and last['cycle']==s['foreground'][-1][1]
    else:
        assert s['foreground'][-1][1]==s['stop']
    outer=[p for p in s['spans'] if not p['nested']]
    assert len(outer)+1==len(s['foreground'])
    occupied=Counter()
    for (x,y),p,(z,_) in zip(s['foreground'],outer,s['foreground'][1:]):
        assert y==p['start']<p['end']==z and x<=y
        occupied[str(p['vector'])]+=clip(y,z)
    if last:
        occupied[str(last['vector'])]+=clip(last['cycle'],s['stop'])
    fg=[(max(x,a),min(y,b)) for x,y in s['foreground'] if clip(x,y)]
    ticks=sum(y-x for x,y in fg)
    assert sum(occupied.values())+ticks==b-a
    # Classify nested foreground calls by their outer service. The sensor,
    # UI, thermal and readFromSerial scopes are mutually exclusive here.
    labels={'GCodeInput::readFromSerial(':'read','Extruder::manageTemperatures(':'thermal',
            'UIDisplay::slowAction(':'panel','UIDisplay::serviceDisplay(':'display',
            'Commands::serviceStrainGauge(':'gauge','Commands::executeGCode(':'gcode'}
    calls=sorted((x,y,v) for f,d,x,y in s['functions'] for k,v in labels.items()
                 if f.startswith(k) and clip(x,y))
    assert all(l[1]<=r[0] for l,r in zip(calls,calls[1:]))
    own=Counter()
    i=0
    for x,y,v in calls:
        while i<len(fg) and fg[i][1]<=x:
            i+=1
        j=i
        while j<len(fg) and fg[j][0]<y:
            own[v]+=max(0,min(fg[j][1],y)-max(fg[j][0],x))
            j+=1
    assert sum(own.values())<=ticks and not own['gcode']
    own['other']=ticks-sum(own.values())
    return dict(ticks=b-a,foreground=ticks,owner=dict(own),irq=dict(occupied))


def report(s,wire,drain,end,depth):
    if s['last']:
        assert s['stop']==end and s['last']['cycle']<=wire[-1]['readAccess']
        assert wire[-1]['readComplete']<end and depth==128
    else:
        assert end==wire[-1]['readComplete'] and depth<128
    empty=busy_start(wire,drain,depth)
    t0=wire[empty]['readComplete']
    accumulated=costs(s,t0,end)
    reads=[(x,y) for f,d,x,y in s['functions'] if f.startswith('GCodeInput::readFromSerial(')]
    visits=sorted((max(t0,x),min(end,y)) for x,y in reads if y>t0 and x<end)
    tail=drain[-1]['cycle']
    assert tail<end
    def balance(t):
        return (sum(v['readComplete']<=t for v in wire)-sum(v['cycle']<=t for v in drain))
    # Include partial service visits at both edges of the interval.
    times=[x['cycle'] for x in drain]
    spans=[(x,y,bisect_right(times,y)-bisect_right(times,x)) for x,y in visits]
    assert sum(n for x,y,n in spans)==len(drain)-empty
    points=[t0]+[v for x,y,n in spans for v in (max(t0,x),min(end,y))]+[end]
    assert sorted(points)==points
    periods=[(y-x,x,y) for x,y in zip(points[::2],points[1::2])]
    _,start,finish=max(periods)
    gap=costs(s,start,finish) if finish>start else None
    if gap:
        gap.update(initial=balance(start),final=balance(finish),
                   commits=sum(start<=x<finish for x in times))
        assert not gap['commits'] and not gap['owner'].get('read')
    return dict(start=t0,end=end,window=accumulated,depth=depth,arrivals=len(wire)-empty,
                consumed=len(drain)-empty,visits=len(visits),
                gap=gap,afterLastRead=end-tail,backlogAfterLastRead=balance(tail))


def successful(row,expected):
    # First peak after start of the comment train. It may fall within
    # the USART ISR, before its write to the software ring.
    fg=row['actualForeground']
    calls=[(k,v['depth'],v['start'],v['end'])
           for k,events in fg['completedCalls'].items() for v in events]
    s=dict(foreground=fg['foregroundSlices'],spans=row['irqSpans'],
           last=None,functions=calls,stop=row['elapsedCycles'])
    wire=row['actualRx']['byteReads']
    drain=fg['rxCommittedReads']
    outs=[r['cycle'] for r in drain]
    assert len(wire)==len(drain)==10108
    peaks=[i+1-bisect_right(outs,d['readComplete']) for i,d in enumerate(wire)]
    # A faster comment path may put the global high-water mark back
    # in the six-command preamble. Keep checking the whole run separately.
    assert max(peaks)==expected['transport']['udrToCommitBacklog']
    assert max(peaks[:108])==72
    depth=max(peaks[108:])
    count=peaks.index(depth,108)+1
    end=wire[count-1]['readComplete']
    return report(s,wire[:count],drain[:count-depth],end,depth)


def damaged(s,loss):
    # Reject gaps in time coverage, invalid UDR times and duplicate tail times.
    count=0
    for target,key,invalid in ((s['foreground'][-1],1,s['last']['cycle']+1),
                               (loss['reads'][-1],'readComplete',loss['cycle']),
                               (loss['consumed'][-1],'cycle',loss['consumed'][-2]['cycle'])):
        old=target[key]
        target[key]=invalid
        try:
            report(s,loss['reads'],loss['consumed'],loss['cycle'],128)
        except AssertionError:
            count+=1
        finally:
            target[key]=old
    assert count==3
    return count


def completed_arms(records):
    # Only complete interior Timer1 entries qualify. Do not extrapolate
    # their cost across a partial interval at either end of the window.
    for step in records:
        if not step['consumedSlots'] or step['before']['generation']!=step['after']['generation']:
            continue
        if step['before']['profile']['remaining']<=1:
            continue
        assert step['consumedSlots']==1
        owner,*other=step['timerCommit']['calls']
        assert owner['symbol']=='StepExecutor::performQueueMove()'
        assert [x['symbol'] for x in other]==(
            ['StepExecutor::correctionDeadline()'] if owner['returnValue']>=3000 else [])
        assert all(x['returnValue']==0 for x in other)
        yield step['start'],step['end'],owner['returnValue'],len(other)


def arm_window(arms,result):
    selected=[(a,b,nominal,check) for a,b,nominal,check in arms
              if a>=result['start'] and b<=result['end']]
    assert all(x[1]<=y[0] for x,y in zip(selected,selected[1:]))
    values=[v[2] for v in selected]
    return dict(count=len(selected),correction=sum(v[3] for v in selected),
                low=min(values,default=None),high=max(values,default=None))


def analyze(archive,evidence,work,job,reference,elf):
    path=work/name(job)
    actual=verify(path,job,elf)
    assert all(v==reference[k] for k,v in actual.items())
    data=path.read_bytes()
    source=hashlib.sha256(data).hexdigest()
    assert source==actual['captureSha256']
    doc=json.loads(zlib.decompress(data))
    row,=doc['rows']
    count=0
    if row['status']=='completed':
        result=successful(row,actual)
        arms=completed_arms(row['newGenerationEnergyBoundaries']['records'])
    else:
        snap=capture(archive,evidence,job,source,doc)
        assert snap['raw']==source and snap['digest']==DIGEST and snap['sha']==SHA
        # The same representation as the original JSON captures.
        snap=json.loads(json.dumps(snap))
        arms=snap['arms']
        loss=row['loss']
        count=damaged(snap,loss)
        result=report(snap,loss['reads'],loss['consumed'],loss['cycle'],128)
        visits=[(x,y) for f,d,x,y in snap['functions'] if f.startswith('GCodeInput::readFromSerial(')]
        result['reads']=intervals(snap['foreground'],visits,loss['consumed'])
        assert result['reads']['intervals']>0
    result['armed']=arm_window(arms,result)
    assert result['arrivals']-result['consumed']==result['depth']
    assert result['gap'] and result['gap']['ticks']<=result['window']['ticks']
    return dict(advance=job[2],feed=job[3],source=source,rejected=count,**result)


def summarize(rows):
    by_key={(r['advance'],r['feed']):r for r in rows}
    assert len(rows)==len(by_key)==18 and sum(v['rejected'] for v in rows)==9
    losses={k for k,r in by_key.items() if r['depth']==128}
    assert losses=={('on',60),('on',75),('off',75)}
    # Pin depths and fresh arms in the actual busy window, including
    # periods which cross the 3000-tick correction threshold.
    for mode,feeds,depth,arms,calls in (
        ('off',(39,40,41,42,44,50,60,75),
         (75,80,82,85,91,69,123,128),(17,19,18,19,22,19,75,122),(17,19,18,19,22,6,2,8)),
        ('on',(37,38,39,40,41,42,44,50,60,75),
         (77,78,83,83,92,92,98,78,128,128),
         (16,17,19,19,22,21,23,22,78,115),(16,17,19,19,22,21,22,6,2,10))):
        for feed,target,total,paid in zip(feeds,depth,arms,calls,strict=True):
            r=by_key[mode,feed]
            armed=r['armed']
            assert (r['depth'],armed['count'],armed['correction'])==(target,total,paid)
            assert (armed['low']>=3000)==(total==paid)
    for k,r in by_key.items():
        assert r['rejected']==3*(k in losses)
        if k not in losses:
            assert r['window']['owner']['thermal'] in (18234,18307,18319,18323)
            assert not any(r['gap']['owner'].get(owner) for owner in ('panel','display','gauge'))
        if k in losses:
            # Compare two *measurements* in this finite prefix. The
            # observed minimum interval is not a general lower bound.
            interval=min(t for phase in r['reads']['cyclesByPhase'] for t in phase)
            assert interval==62
            available=r['window']['foreground']/r['arrivals']
            assert available>interval
            assert r['consumed']==(127 if k[1]==60 else 254)
            r['observedCyclesPerArrival']=available
            r['shortestObservedCommentInterval']=interval
        if k[1]==60:
            expected=(250,127,18323,3,116) if k[0]=='off' else (255,127,15849,5,128)
            assert (r['arrivals'],r['consumed'],r['window']['owner']['thermal'],
                    r['gap']['initial'],r['gap']['final'])==expected
        elif k in losses:
            assert not r['window']['owner'].get('thermal')
            assert r['gap']['owner'].get('gauge',0)==(2110 if k[0]=='on' else 0)
    return dict(testedMerge=SHA,archiveSha256=DIGEST,rows=rows,releaseProof=False)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    args=p.parse_args()
    work=args.work.resolve()
    archive=args.archive.resolve()
    assert not work.is_relative_to(Path(__file__).resolve().parents[2])
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    meta=json.loads((work/'joint.json').read_bytes())
    assert meta['testedMerge']==SHA and meta['archiveSha256']==DIGEST and not meta['releaseProof']
    assert len(meta['rows'])==len(cases())==108
    jobs=[(job,r) for job,r in zip(cases(),meta['rows']) if job[:2]==(BOARD,'sweep') and
          (job[3]>=39 or job[2]=='on' and job[3] in (37,38))]
    assert len(jobs)==18 and args.jobs>0
    with TemporaryDirectory(dir=work) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            summary=json.loads(z.read('summary.json'))
            assert summary['sha']==SHA
            elf=summary['targets'][BOARD]['elf_sha256']
            z.extractall(evidence)
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            tasks=[pool.submit(analyze,archive,Path(evidence),work,j,r,elf) for j,r in jobs]
            rows=[f.result() for f in tasks]
    print(json.dumps(summarize(rows),indent=2))


if __name__=='__main__':
    main()
