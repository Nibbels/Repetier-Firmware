"""State at retirement of N57, RX vacancy and signed time to the next data."""
from bisect import bisect_right as count

from . import current_capture as cap
from .current_samples import decoded
from .current_reg import wire


def vacancy(rx,u):
    """First completed RX with no other completed character waiting, if busy."""
    k=count(rx['udr'],u)
    if k==count(rx['ends'],u):
        return None
    assert k==count([r[-1] for r in rx['irq'] if len(r)==3],u)
    for i in range(k,len(rx['udr'])):
        end,s,back=rx['irq'][i]
        assert s+33==rx['udr'][i] and rx['head'][i]==s+55 and back==s+82
        if back<rx['ends'][i+1]:
            return dict(reti=back,byte=rx['loc'][i],read=rx['udr'][i],
                        services=i-k+1,gap=rx['ends'][i+1]-back)
    raise AssertionError('No RX gap observed before cut')


def at_end(d,rx,tx,at,plan,win):
    u=plan['retire57']
    t,=[r for r in d['samples'] if r['event']=='motion' and r['t']==u]
    old=at(u)
    e=decoded(t)
    a,b=u-4096,u+4096
    last=count(rx['ends'],u)
    surrounding={k:[r for r in v if r[1]<=b and r[-1]>=a] for k,v in d['rows'].items()}
    assert len([r for r in surrounding['17'] if r[1]<u<r[-1]])==1
    old.update(net=t['net'],e=e,z=t['z'],mask=t['timsk0'],nextA=t['nextA'],
               b=t['b'],o=t['o'],adc=t['adc'],ctrl=t['ctrl'],depth=t['motion'])
    tail=dict(t=u,old=old,prior=rx['ends'][last-1]-u,next=rx['ends'][last]-u,
              ends=wire(rx,a,b),vacant=vacancy(rx,u),
              tx=[v for v in tx['services'] if v[0]<=b and v[3]>=a],
              vectors=surrounding,steps=[r for r in d['extruder'] if a<=r[0]<=b])
    if d['start']==cap.LATE:
        late(tail,win,plan)
    return tail


def late(tail,win,plan):
    """Pinned counterexample to testing continuation at drain time."""
    t=tail['t']
    assert t==145990375 and plan['selected']<cap.LATE
    assert plan['depth57']==0 and win['head59']==t-7639<t<win['tail59']
    o=tail['old']
    assert o['rx']=='cd013b00010ad708420000183f00c0b7454c67cd013c000185eb0a420000'
    assert bytes.fromhex(o['tx'])==b'23.0 /60 B@:255' and o['lines']==1
    assert o['fifo']==[(t-15,0x1c)] and o['pending']==15
    assert (o['net'],o['e']['pending'],o['e']['lead'])==(164,-1,0)
    assert tail['vectors']['21']==[[t+89,t+237,t+468],[t+2841,t+2841,t+2986]]
    assert [r[:3] for r in tail['steps'] if r[2]]==[[t+352,-1,True]]
    assert [r for r in tail['vectors']['17'] if r[1]<t<r[-1]]==[[t-1801,t-1777,t+235]]
    assert [r[:8] for r in tail['ends'] if r[:2] in ([60,12],[60,13])]==[
        [60,12,28,t-15,t+634,t+667,t+689,t+716],
        [60,13,63,t+625,t+717,t+750,t+772,t+799]]
    assert tail['vacant']==dict(reti=t+799,byte=(60,13),read=t+750,services=2,gap=466)
    assert min(r[0] for r in tail['tx'] if r[0]>t)==t+800
