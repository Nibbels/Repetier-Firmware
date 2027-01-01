"""Cross-check live samples with independent RX/TX, ISR and motion records."""
from bisect import bisect_right as count
from collections import Counter
import struct

from . import current_capture as capture
from .current_ledger import transport, uart

EXTRUDER=struct.Struct('<hhBIIbBBB')


def decoded(sample):
    pending,lead,relax,interval,wait,direction,draining,enabled,inhibit=EXTRUDER.unpack(
        bytes.fromhex(sample['e']))
    return dict(pending=pending,lead=lead,relax=relax,interval=interval,wait=wait,
                direction=direction,draining=draining,enabled=enabled,inhibit=inhibit,
                pin=1 if sample['port']&64 else -1,correction=sample['z'][3]-sample['z'][4])


def match(d,placed,bookings,depth,tx,at):
    ram,stores,depths,guards,pcs,observer=placed
    base,extra=bookings(d['book'],observer[0x2d454],observer[0x2d4f4],False)
    pulses=d['extruder']
    assert all(a[0]<b[0] for a,b in zip(pulses,pulses[1:]))
    rises=pulses[::2]
    for up,down in zip(rises,pulses[1::2]):
        t,k,hi,n=up
        assert hi and abs(k)==1 and down==[t+31,k,False,n]
        assert n==count(d['commands'],t)
    if len(pulses)%2:
        assert pulses[-1][2] and d['stop']<=pulses[-1][0]+31
    samples=d['samples']
    retired={r[0]:r[1:] for r in d['retired']}
    adc=[r[1] for r in d['published']]
    cut=capture.CUT
    expected={
        'motion':[(t,pc) for t,q,pc,n in d['depths'] if t>=cut],
        'command':[(t,pc) for t,a,old,new,pc,q in d['storage'] if t>=cut and a==ram[transport.CMD]],
        'tx':[(t,pc) for t,pc,v in d['txSelections'] if t>=cut],
        'regulator':[(t,observer[uart.REGULATE]) for t,q in d['controllers'] if t>=cut],
        'heater':[(t,observer[uart.GRANT]) for t,*_ in d['temperatures'] if t>=cut],
        'guard':[(t,pc) for t,n,pc,*_ in d['guards'] if t>=cut]}
    observed={k:[] for k in expected}
    counts=Counter()
    for r in samples:
        t,tag=r['t'],r['event']
        observed[tag].append((t,r['pc']))
        state=at(t)
        assert not r['loss'] and r['lines']==state['lines'] and r['motion']==depth(t)
        assert r['n']==7+count(d['commands'],t) and r['adc']==count(adc,t)
        assert r['rx']==state['rx'] and r['timsk0'] in (5,7)
        assert len(r['tx'])==2*state['pending'] and r['tx'].startswith(state['tx'])
        # At a final cut, a published suffix might not yet have reached UDR.
        counts['pendingSuffix']+=int(r['tx']!=state['tx'])
        assert r['udrEnd']==tx['ends'][count(tx['writes'],t)-1]
        fifo=[tuple(x) for x in r['fifo']]
        if fifo!=state['fifo']:
            # STS samples are taken after writing, before the next boundary
            # propagates a completion during the two-cycle instruction.
            assert tag in ('command','motion') and fifo==state['fifo'][:-1]
            assert t-2<state['fifo'][-1][0]<=t
            counts['boundary']+=1
        e=decoded(r)
        assert r['net']==sum(k for a,k,hi,n in rises if a<=t)
        if tag!='tx':
            assert r['net']+e['pending']-e['lead']==count(base,t)+count(extra,t)
        else:
            assert r['irq'] in ([26],[17,26]) and r['ctrl']==0xb8 and not fifo
        if tag=='motion' and t in retired:
            assert retired[t]==[r['motion'],*r['xyz'],r['net'],e['pending'],e['lead'],*r['z']]
        counts[tag]+=1
    assert expected==observed
    return dict(counts)
