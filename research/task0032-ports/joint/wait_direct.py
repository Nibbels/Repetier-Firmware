"""X44 #2995, actual Z wait at a direct terminal CLI and all five faults.

Requires the same linked wait_stop_gap, wait_settings and wait_terminal
checks and the checked waiting reports. Only compare within each row.
"""
from functools import partial

from joint import wait_settings as s

term,cut = s.term,s.term.cut
CLI,IN = term.CLI,term.IN
OTHER,HEAT = 'nonHeatWait','heatWait'
ROUTES = ({0x27816:0x27818,0x2781e:0x27820,0x27822:0x27824,0x2782c:0x2782e},
          {0x27816:0x27818,0x2781e:0x27870,0x27878:0x2787a},
          {0x27816:0x27850,0x27854:0x27858,0x2785c:0x27860,0x27866:0x27818,
           0x2781e:0x27820,0x27822:0x2787e})


def fees():
    return {k:[v+6,v+7,v+83] for k,v in s.fees().items()}


def foreground(code,ins,irq):
    graph = s.fault.fg.graph(code)
    _,g,r,c = graph
    op = partial(s.fault.dms.axes.op,ins)
    charge,calls = s.charges(ins,irq,g,r,c)
    assert c[cut.END]==0x2b4ca and g[0x27836]=={0x27838,cut.REJECT}
    assert [c[p] for p in (0x27838,0x2783c,0x27840)]==[0x2b444,0x246ba,0x27732]
    assert not {IN,CLI}&s.stop.faults.revoke.live(graph)
    assert [op(p) for p in (0x27814,0x2781c,0x27820,0x27830)]==[
        ('cpi','r24, 0x02'),('cpi','r29, 0x01'),('cpi','r29, 0x02'),('sts','0x0aa2, r24')]
    assert all(v in g[p] for route in ROUTES for p,v in route.items())
    # No extra delay is taken for the passing M116 tests. Recheck
    # every path to the common three calls and the actual SREG restore.
    def measure(gates,methods):
        return charge(CLI,gates|{0x27836:0x27838},methods|{cut.REJECT:0},cut.END)
    actual = {k:[measure(route,calls(k)) for route in ROUTES] for k in s.MODES}
    assert actual==fees() and actual['any']==[718,719,795]
    assert all(max(v)==measure({},calls(k)) for k,v in actual.items())
    # Longest prefix including the entry to the paired revoke.
    prefix = measure({},{0x1ebce:25,0xdc98:0,0x2783c:0})
    assert prefix+84+625+296<=1269
    watched = {0x38,0x90,0x91,0x94,0x95,0x98,0x99,0x9a,0x9b}
    assert not any(watched&v for v in s.stop.duty.objects.expected().values())
    def writes(seq):
        return {p for p in seq if ins[p][1] in ('sts','out','sbi','cbi')
                and int(op(p)[1].split(',')[0],16)+(0 if ins[p][1]=='sts' else 32) in watched}
    assert not writes(s.fault.ticket.reachable(graph,CLI,{cut.END,cut.REJECT}))
    for v in (17,25,26):
        assert not writes(s.stop.duty.objects.irq.audit(code,v)[1])
    latest = prefix+84+625+296
    assert latest==1240 and max((latest+p)//256 for p in range(256))==5
    later = latest+1+term.R
    assert later==1323 and max((later+p)//256 for p in range(256))==6
    return dict(prefix=prefix,latest=latest,minimum=10,withIN=later,minimumIN=11,
                maximum=12500,fees=actual)


def linked(g,start,ins,irq,*_,archive):
    build = s.fault.builds.inspect(archive)
    assert __debug__ and build.info['archiveSha256']==s.fault.m.ARCHIVE
    return foreground(build.flash[:build.text_size],ins,irq)


def row(case,mode,old,reason=OTHER):
    tx = case[1]
    assert old in (618,605,584) and reason in (HEAT,OTHER)
    price = fees()[mode][2 if reason==HEAT else 1]
    result = s.check(CLI,tx+old+price)
    # Compare against the eight-slot search, independently including
    # a fifth RX and the exact terminal path after the full shutdown.
    full = term.costs(case,CLI,795)
    adjusted = tuple(x-(795-price)-(618-old) for x in full)
    bad,worst = term.compare(adjusted,result['timer'],result['shift'])
    assert not bad and worst==result['selections']+[0]
    if result['shift']:
        assert term.compare(adjusted,result['timer'],result['shift']-1)[0]==term.COMMON
    return dict(tx=tx,mode=mode,reason=reason,old=old,f1=price,**result)


def unrestricted(case):
    """No additional price qualifications on the four CLI or the IN."""
    tx = case[1]
    floor,third = 1415+tx,1786+tx
    result = {}
    for p in (s.SET,*s.stop.STOPS):
        full = term.wire.costs(case,p)
        assert tuple(x-full[0] for x in full)==s.offsets(p)
        d = s.check(p,full[0])
        assert d['third']<=third and d['timer']<=floor
        result[hex(p)] = d
    for p in (IN,CLI):
        full = term.costs(case,p,795)
        delay = third-int(p==IN)-1280
        bad,worst = term.compare(full,floor,delay)
        assert not bad
        assert term.compare(full,floor,delay-1)[0].bit_count()==tx+115
        result[hex(p)] = dict(timer=floor,third=1280+delay,selections=worst)
    assert len(result)==5
    assert term.compare(term.costs(case,CLI,795),floor-2,third-1280)[0].bit_count()==4*tx+128
    return dict(timer=floor,third=third,tcnt1=2996-floor,agePlusCounter=5998-floor,bySite=result)


def audit(case):
    tx = case[1]
    regular = [row(case,mode,old) for mode,old in (
        ('any',618),('valid',618),('validNoDirIdle',618),('validNoDirIdle',605),
        ('validNoDirIdle',584),('bedZeroValidNoDirIdle',618),
        ('bothZeroNoDirIdle',618),('bothZeroNoDirIdle',584))]
    assert regular[4]['shift']==tx-11 and regular[6]['shift']==tx-15
    long = [row(case,'validLongIdle',605),row(case,'bothZeroLongIdle',618)]
    heat = [row(case,'bothZero',618,HEAT),row(case,'bothZeroNoDirIdle',584,HEAT)]
    if tx==74:
        heat.extend(row(case,k,618,HEAT) for k in ('hotendZeroValid','bedZero'))
    return dict(tx=tx,regular=regular,intervalAtLeast40=long,heatWait=heat,
                allFive=unrestricted(case),conditional=True,releaseProof=False)


def continuous(case):
    """I=36. No HeatWait at the two shared stops, no lengthened wire byte."""
    tx = case[1]
    old = s.TAILS['offHomed16']
    assert old==584
    mode = 'validNoDirIdle'
    cli = row(case,mode,old)
    settings = s.check(s.SET,tx+old+s.fees()[mode])
    motion,pressure = [s.check(p,tx+old+n) for p,n in zip(s.stop.STOPS,s.stop.FEES['valid'][1:],strict=True)]
    original = term.costs(case,IN,795)
    # First selection follows the IN, all subsequent ones include the cut.
    front = original[0]-(618-old)
    values = (front,)+tuple(x-(618-old)-(795-cli['f1']) for x in original[1:])
    assert values[1]+term.R+1==cli['timer']
    bad,worst = term.compare(values,cli['timer'],0)
    assert not bad
    assert max(v['timer'] for v in (settings,motion,pressure))<cli['timer']
    assert max(v['third'] for v in (settings,motion,pressure))<=cli['third']
    assert cli['timer']==1319+tx and cli['shift']==tx-11
    return dict(tx=tx,timer=cli['timer'],shift=cli['shift'],third=cli['third'],
                settings=settings,motion=motion,pressure=pressure,cli=cli,pre=worst,
                excludesHeatWait=True)
