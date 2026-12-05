#!/usr/bin/env python3
"""Targeted linked UART phase diagnostics, based on the warm host fixture.

First run without RX and record interrupt windows in the actual fit. Then
offer an ordinary ASCII frame timed to complete its first byte in each
longest observed cluster. Re-run the exact image; do not turn an inferred
gap into a claimed overrun. A positive DOR witness ends at the actual RX
ISR's sticky loss publication, not at an invented foreground dispatch.
"""
import argparse,json,pathlib,subprocess,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent

def variant():
    s=(HERE/'host-replay.py').read_text()
    patches=[
      ("    a=p.parse_args()","    p.add_argument('--phase-survey',action='store_true')\n    p.add_argument('--phase-probe',action='store_true')\n    p.add_argument('--rx-after-tie',action='store_true')\n    a=p.parse_args()"),
      ("    wire=(a.host+'\\n').encode('ascii')","    wire=b'' if a.phase_survey else (a.host+'\\n').encode('ascii')"),
      ("    rx,tx=UsartRx(frames),UsartTx()","    rx,tx=UsartRx(frames,peripheral_first=not a.rx_after_tie),UsartTx()"),
      ("    now=0;t1_due=a.first_t1","    now=0;t1_due=a.first_t1\n    windows=[]"),
      ("        if vector is None:break\n        if a.verbose:","        if vector is None:break\n        irq_begin=now\n        if a.verbose:"),
      ("            now=clock.run(vector,now,interrupted=True)\n    assert fg.fit_starts","            now=clock.run(vector,now,interrupted=True)\n        windows.append((vector,irq_begin,now))\n        if a.phase_probe and (c.symget('UsbSerial::lossFlags_') or not rx.unfinished):\n            assert fg.fit_starts and frames[0][0]>fg.fit_starts[0]\n            assert not fg.calls[fg.fit]['completed'], 'probe did not remain inside fit'\n            actual_loss=c.symget('UsbSerial::lossFlags_')\n            report=dict(tested_sha=summary['sha'],sha_elf=digest(elf),board=image.board,wire_start=a.wire_start,host=a.host,fit_start=fg.fit_starts[0],end=now,loss_flags=actual_loss,dropped=rx.dropped,rx_reads=rx.reads,rx_transfers=rx.transfers,rx_status_reads=rx.status_reads,wire_frames=frames,peripheral_first=rx.peripheral_first,irq_windows=[w for w in windows if w[2]>=frames[0][0]],release_proof=False)\n            if not actual_loss:\n                assert not rx.dropped and [r['value'] for r in rx.reads]==list(wire)\n                report['rx_report']=rx.report()\n            else:\n                assert actual_loss and rx.dropped and any(r['status']&8 for r in rx.reads), 'loss was not a modeled USART overrun consumed by actual RX'\n            a.out.write_text(json.dumps(report,indent=2)+'\\n')\n            return\n    if a.phase_survey:\n        fit=fg.calls[fg.fit]['completed'][0]\n        a.out.write_text(json.dumps(dict(tested_sha=summary['sha'],sha_elf=digest(elf),board=image.board,first_fit=fit,irq_windows=windows,masked_intervals=fg.masked_intervals,release_proof=False),indent=2)+'\\n')\n        return\n    assert fg.fit_starts"),
    ]
    for a,b in patches:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    return s

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','image','elf','points','out'):p.add_argument('--'+key,type=pathlib.Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)/'variant.py';path.write_text(variant())
        base=[sys.executable,str(path),'--repo',str(a.repo),'--image',str(a.image),'--elf',str(a.elf),'--points',str(a.points)]
        survey=a.out/'rx-phase-survey.json'
        subprocess.run(base+['--phase-survey','--out',str(survey)],check=True)
        s=json.loads(survey.read_text());f=s['first_fit'];lo,hi=f['start'],f['end']
        # A small ordinary instruction gap after RETI can still be followed
        # immediately by another higher vector. Only use these as candidates.
        clusters=[]
        for vector,start,end in s['irq_windows']:
            if vector not in (17,22,23) or start<lo or end>hi:continue
            if clusters and start-clusters[-1][1]<=5:clusters[-1][1]=end;clusters[-1][2].append(vector)
            else:clusters.append([start,end,[vector]])
        for start,end in s['masked_intervals']:
            if lo<start<end<hi:clusters.append([start,end,['mask']])
        unique={}
        for start,end,vectors in clusters:
            unique.setdefault(start,[start,end,vectors])
            if end>unique[start][1]:unique[start]=[start,end,vectors]
        ordered=sorted(unique.values(),key=lambda x:x[1]-x[0],reverse=True)
        # 21 bytes need 13440 clocks; reserve a margin for the inserted
        # RX work. All candidates must begin and finish within the fit.
        chosen=[]
        for start,end,vectors in ordered:
            wire=max(lo+1,start+1-639)
            if wire+15000>=hi or any(abs(wire-q[0])<640 for q in chosen):continue
            chosen.append((wire,start,end,vectors))
            if len(chosen)==4:break
        assert chosen,(lo,hi,ordered[:10])
        print('SURVEY',lo,hi,'max_gap',max(x[1]-x[0] for x in ordered),'chosen',chosen,flush=True)
        results=[]
        for i,(wire,start,end,vectors) in enumerate(chosen):
            dest=a.out/f'rx-phase-{i}.json'
            subprocess.run(base+['--phase-probe','--wire-start',str(wire),'--out',str(dest)],check=True)
            r=json.loads(dest.read_text());assert r['tested_sha']==s['tested_sha']
            item=dict(file=dest.name,wire_start=wire,baseline_cluster=[start,end,vectors],loss_flags=r['loss_flags'],dropped=r['dropped'])
            results.append(item);print('RX PHASE',json.dumps(item),flush=True)
            if r['loss_flags']:
                dest=a.out/f'rx-phase-{i}-opposite-tie.json'
                subprocess.run(base+['--phase-probe','--rx-after-tie','--wire-start',str(wire),'--out',str(dest)],check=True)
                x=json.loads(dest.read_text());print('OPPOSITE TIE',x['loss_flags'],x['dropped'],flush=True)
                break
        (a.out/'rx-phase-summary.json').write_text(json.dumps(dict(tested_sha=s['tested_sha'],first_fit=f,
          longest_baseline_clusters=ordered[:12],probes=results,release_proof=False,
          scope='Targeted finite phase search, not exhaustive; no analog wire simulation.'),indent=2)+'\n')
if __name__=='__main__':main()
