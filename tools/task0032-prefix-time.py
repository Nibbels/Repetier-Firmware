"""Measure time behind equal queue counts on the unchanged native RF1000.

ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT [CASE ...]. Each frame is a
complete Binary V2 X move with two E base steps. Last move always 8 steps
at F3600. Sample at its prepare entry and at publication. Distances use
observed X rises, independent of stored counters and any pulse grouping.
No repeats, barrier, physical wire/TX service, heaters, DMS or UI. Observe
real linked plans, never project or change their rates. A nominal time
estimate is descriptive, not a deadline or permission to relax limits.
"""
import argparse
import json
from pathlib import Path
import runpy
from unittest.mock import patch


HZ = 16000000
# Prior lengths, first feed, number of X pulses to consume before offering the probe.
CASES = {
    'short': ((8,),3600,0),
    'medium': ((64,),3600,0),
    'fresh': ((512,),3600,0),
    'before': ((512,),3600,190),
    'crossing': ((512,),3600,211),
    'after': ((512,),3600,215),
    'late': ((512,),3600,496),
    'tailFast': ((512,),3600,502),
    'tailSlow': ((512,),600,503),
    'slow': ((512,),600,0),
    'slowLate': ((512,),600,496),
    'long': ((1536,),3600,0),
    'twoShort': ((8,8),3600,0),
    'front': ((512,8),3600,0),
    'back': ((8,512),3600,0),
    'nearEnd': ((512,8),3600,496),
    'threeShort': ((8,8,8),3600,0),
    'thirdLong': ((8,8,512),3600,0),
    'fourShort': ((8,8,8,8),3600,0),
    'fourthLong': ((8,8,8,512),3600,0),
}


def above_one_32nd(steps, maximum):
    # More than 1/32 s at maximum, ignoring an incomplete first interval.
    return steps > (maximum >> 5) + 1


def replay(timed, img, prefix, feed, consume):
    ad, pl = timed['admission'], timed['pl']
    class CPU(timed['AdmissionCPU']):
        def begin_prepare(self):
            super().begin_prepare()
            self.entry = (self.cy, len(self.timer.x_edges))

    c, origin = ad['warm'](img,20,CPU)
    timer = timed['MotionTimer'](c)
    g1 = timed['G1Input'](img)
    encoder = timed['encode_binary_v2_g1']
    def encode(line, fields):
        assert fields['f']==3600
        return encoder(line,dict(fields,f=feed if line==1 else 3600))

    profiles = []
    position = foreground = 0
    for i, n in enumerate((*prefix,8)):
        if i==len(prefix) and consume:
            while len(timer.x_edges)<consume:
                assert timer.next_due()<HZ and timer.depth==i
                timer.advance_to(max(c.cy,timer.next_due()))
            assert len(timer.x_edges)==consume
        position+=n
        with patch.dict(g1.decode.__globals__, encode_binary_v2_g1=encode):
            start,parsed,_ = g1.decode(c,i+1,origin+position/c.primary_scale,(i+1)/128,True)
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording=False
        costs,_ = c.costs(start,parsed,timer.foreground_cycle)
        foreground += sum(costs.values())
        r=c.estimate
        assert r['depth']==i and r['steps']==n and not r['applied'] and not r['rate'], r
        assert c.get(c.prepared_slot+pl.PRINT_LINE[1]['delta']+12,4)==2
        assert c.get(c.prepared_slot+pl.V_MAX,2)==r['maximum']
        assert timer.depth==i+1
        profiles.append(r['maximum'])

    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy==foreground+timer.irq_cycles+timer.idle_cycles+timer.drain_cycles
    assert len(timer.empty_at)==1 and len(timer.x_edges)==position
    assert c.symget('Printer::cartesianPlanner',4)==1000+position
    assert sum(s for _,s in timer.e_edges)==2*len(profiles)
    for off in (0,8):
        assert c.symget('Printer::xyMotion',4,off,signed=True)==1000+position
    assert len(timer.x_completed_rates)==position
    edges = timer.x_edges
    end = edges[-9]
    entry,done = c.entry
    assert done==sum(t<=entry for t in edges)
    publication = c.publication
    assert entry<publication<end
    def snapshot(at):
        emitted = sum(t<=at for t in edges)
        assert emitted<prefix[0]
        remaining = [prefix[0]-emitted,*prefix[1:]]
        # Ignore the first possibly incomplete interval. Nominal ceiling
        # only. No credit for acceleration, handoff, IRQ or idle delays.
        nominal = sum((length-int(j==0))*HZ//profiles[j] for j,length in enumerate(remaining))
        # Exact strict test for more than 1/32 s at the stored maximum
        # on the first move alone, excluding its first interval.
        above = above_one_32nd(remaining[0],profiles[0])
        assert above == ((remaining[0]-1)*32 > profiles[0])
        prior = timer.x_completed_rates[emitted:-8]
        assert len(prior)==sum(remaining)
        first_zero = prior.index(0) if 0 in prior else None
        return dict(xLeft=len(prior),frontLeft=remaining[0],aboveOne32nd=above,
                    nominal=nominal,toLastPrior=end-at,
                    zeros=prior.count(0),
                    toFirstZero=None if first_zero is None else edges[emitted+first_zero]-at,
                    stepsToZero=None if first_zero is None else first_zero+1)
    return dict(depth=len(prefix),prefix=prefix,feed=feed,consume=consume,
                rates=profiles,entry=snapshot(entry),publication=snapshot(publication),
                joinGap=edges[-8]-end,probeSpan=edges[-1]-edges[-8],
                probeRates=timer.x_completed_rates[-8:],releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('archive',type=Path)
    p.add_argument('sha256')
    p.add_argument('commit')
    p.add_argument('cases',nargs='*')
    args=p.parse_args()
    loader=runpy.run_path(str(Path(__file__).with_name('task0032-refill-trace.py')))
    timed,img,identity=loader['load'](args)
    assert timed['CPU_HZ']==HZ
    print(json.dumps(identity,sort_keys=True),flush=True)
    for maximum in range(1,65536):
        boundary = maximum//32+1
        for n in (0,1,boundary,boundary+1,2**31-1):
            assert above_one_32nd(n,maximum) == ((n-1)*32 > maximum)
    for name in args.cases or CASES:
        row=replay(timed,img,*CASES[name])
        # Characterize the current image. Check these independently when
        # deliberately evaluating a different policy or timing.
        if args.commit == 'eaace79abba59dc0281380fc203ca679cde49797':
            assert row['rates'][-1]=={1:347,2:512,3:670,4:822}[row['depth']]
            for stage in ('entry','publication'):
                snap = row[stage]
                assert snap['zeros']==min(row['depth'],2)
                assert snap['stepsToZero']==snap['frontLeft']
                if name in ('short','tailFast','tailSlow') and stage=='entry':
                    assert snap['frontLeft']==8
                    assert snap['aboveOne32nd']==(name=='short')
                if name in ('before','crossing','after'):
                    assert snap['aboveOne32nd']==(name=='before' or
                        (name=='crossing' and stage=='entry'))
        print(json.dumps(dict(case=name,**row),sort_keys=True),flush=True)
