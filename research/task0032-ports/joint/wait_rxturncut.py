"""X44 #2995. Verified entries following temperature tick B29325."""
from hashlib import sha256
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmorecut as prior, wait_rxturnx as motion, wait_rxturngrid as grid

h,p = prior.prior,prior.p
BEGIN = prior.STOP
STOP = 13371219


def slot(n):
    if type(n) is not int or not 73<=n<=130:
        raise ValueError('Expected the later grid')
    return p.r.grid.slot(35)+65*((n+5)%40)


def observe(args,save=None,times=None,stop=STOP):
    watch = p.r.j.cut.wake.state.x.win.watch
    stamps = {}
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-p.C
            if t==motion.AT and save is not None:
                save(t,bytes(self.mem)+bytes(self.r))
            if (t>BEGIN and (times is None or t in times) and not self.irq and self.flag(7) and not self.skip
                    and (pc==0x36304 or 0<t+p.C-self.rows[17][-1][-1]<=5)):
                n = (self.mem[0x168d]-5-73)%40+73
                with patch.object(h,'slot',slot):
                    stamps[t] = h.sample(self,pc,n)
                if save is not None:
                    save(t,bytes(self.mem)+bytes(self.r))
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture),patch.object(h,'STOP',stop):
        history,earlier,old = h.observe(args,save)
    return history,earlier,old,stamps


INPUTS = {
    'HIGHCUT':prior.INPUTS['HIGHCUT'],
    'MORECUT':'30feb73c0b6f4f21148558a731208a1d96cfa8638d12355d8bdea1bfb14923cd',
    'MORESPAN':'5a7e221d24ebf442453dc0d08a8a4271f8dd922aaabac8fbbe1e822a815b84d3',
    'TURNGRID':'df332c223fb8521a5e2b7b0625996b6897c2fb2aabe0c631b4918296eced4f21',
}
TAIL = prior.TAIL
TICKS = (29325,29521)
DATE = prior.fg.date
TARGETS = (23123,23131)
EXTRA,INSIDE = 11121453,10060164
FIRST = (10053470, 10192125, 10287633, 10375488, 10492250, 10586514, 10678416, 10769698, 10862428, 10944265, 11037124, 11121465, 11234208, 11327543, 11412623, 11499020)
STEPS = (3200, 3245, 3276, 3304, 3341, 3369, 3396, 3422, 3450, 3474, 3501, 3525, 3558, 3585, 3608, 3633)
CUTS = (10051358, 10189342, 10286561, 10374734, 10492059, 10585938, 10677307, 10766452, 10861384, 10943148, 11036524, 11118265, 11230427, 11327143, 11409341, 11497708)
HEADS = (10037538, 10845612)
PINS = {
    10037538:(0x36304,8687,'c9aceebecc07b12aa84eedb2c72ac5675ddf4e93b539cb89678931cb5347a66f'),
    10845612:(0x36304,8687,'0638584b0c7a5d86775362666dd7fa0273a3c7a006e99c394fa24c6e3c3bbc04'),
    10051358:(0x34418,8612,'420b53e0eceab800a21c88c474f16be05b748075b16cecb096e1f6840b050674'),
    10189342:(0x3bafe,8589,'e923f86f8157bf1954674a714664b827672dafe0f8a1f62e6974f1647c8134bf'),
    10286561:(0x3bbb6,8586,'d1a2f7585ec6836202272ca131d1fce53c49588d8f1b1a75a2516c7a19b90c90'),
    10374734:(0x27904,8595,'14107952eb8fd81c03721f0fd1c90dc18c33b701ea843b8eb08f2351a6f43954'),
    10492059:(0x34438,8612,'f46c37ce60129ffef443c6fdf22342d4d1e433295fad9565052321e261a78ecf'),
    10585938:(0x66bc,8604,'389c36abecb9e0fba69293cde9fb19b4a79b3e3af4fe96f4f394ea52f3f3f969'),
    10677307:(0x27922,8599,'01c94c904bc5342aa541d7b393ffe889a309a45717697d20ed4646e8ee3f4985'),
    10766452:(0x341f4,8678,'5a7e75d16ee07ff6de1e0340b807ff2dfc984353e005417cc639a40c7b05e452'),
    10861384:(0x66aa,8607,'ad154e4ac3aeef596309002ee52d5108c06d97b529e96a790174fadce87f9164'),
    10943148:(0x2b436,8609,'557a76a3dd39941f7066be0697c346813cb9f165a9f726c688b2198afa36ae64'),
    11036524:(0x6684,8604,'fd1f1b49a4c975e82e69703cae370e60147707d9b91d2428c7c5403933e4e50f'),
    11118265:(0x3b9b4,8592,'22cf4589152b1da881c558869e85966b44b46bbc34e5293a879e7a7d326f25c8'),
    11230427:(0xf258,8680,'306a28e00e890b6f308219143ad87bee00f9d67a0136e590343948a2ef226aaf'),
    11327143:(0x34516,8612,'30a8dad50104472e56afecd389772cda602946e62031cca6899eebc47170a6f6'),
    11409341:(0xf06c,8607,'b740ce10f7f5f6d0c539ae99881fe93579305fe65f2aafe3ca372b593a741332'),
    11497708:(0x3bb20,8589,'03731b8b34f30a92b3bc1bb8c0dbbb70193448607e22249c664d023033c50131'),
    10060164:(0x34560,8612,'a46c63a3882be35b23d4546a9c3d1e01d83f006c1ec8c6356199876b150aa67f'),
    11121453:(0x3456c,8612,'532a000079e62c33a8d4d369e1403d8e27e04588cabf0eef4878c29f229d7652'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    10051358:(107,3200,10052737,10052314,10060442,95,0xb8,28),
    10189342:(108,3245,10190853,10191578,10191514,96,0xb8,27),
    10286561:(109,3276,10287752,10289882,10289818,97,0x98,27),
    10374734:(110,3304,10376319,10375898,10388122,98,0x98,27),
    10492059:(111,3341,10493373,10494682,10502810,99,0x98,27),
    10585938:(112,3369,10587170,10588890,10601114,100,0x98,27),
    10677307:(113,3396,10679098,10679002,10683034,101,0x98,27),
    10766452:(114,3422,10768238,10769114,10781338,102,0xb8,27),
    10861384:(115,3450,10863237,10863322,10863258,103,0x98,27),
    10943148:(116,3474,10944940,10945242,10945178,104,0x98,28),
    11036524:(117,3501,11038384,11039450,11043482,105,0x98,28),
    11118265:(118,3525,11119710,11121370,11125402,106,0xb8,28),
    11230427:(119,3558,11231856,11231962,11240090,106,0xb8,28),
    11327143:(120,3585,11328889,11330266,11338394,108,0x98,28),
    11409341:(121,3608,11411286,11412186,11420314,109,0xb8,28),
    11497708:(122,3633,11499658,11498202,11502234,110,0x98,28),
    10060164:(107,3202,10060550,10060506,10060442,95,0x98,27),
    11121453:(118,3526,11123074,11121370,11125402,106,0x98,28),
}


def table(image):
    if len(image)!=8736 or sha256(image).hexdigest()!=prior.PINS[motion.AT][-1]:
        raise ValueError('Expected the checked X3154 memory and register image')
    rows = {n:motion.descriptor(image,n) for n in motion.RING}
    if sha256(b''.join(rows.values())).hexdigest()!=motion.TABLE:
        raise ValueError('Different ordered N73..96 table')
    for n,raw in rows.items():
        plan = motion.plan(n)
        motion.validate_slot(raw,n,plan['dx'])
        assert slot(n)==motion.slot(n)
        if n<=75:
            assert plan==prior.motion.plan(n)
    return rows


def timer(row):
    """Distinguish a live A recheck from a disabled channel with a stale flag."""
    at,b,o = row['at'],row['nextB'],row['nextO']
    start,end = row['compa']
    if row['mask']==0x207:
        compare = row['nextA']
        if not (type(compare) is int and start[0]<=start[1] and start[2]-start[1]==145
                and start[2]<end[0]<=end[1] and end[1]+231==end[2]<at<compare
                and compare-end[1]>=2470):
            raise ValueError('Missing post-pulse A compare')
    elif row['mask']==0x205 and row['nextA'] is None:
        compare = end[0]
        if not (start[0]<=start[1] and start[1]+231==start[2]<end[0]<=end[1]
                and end[2]-end[1] in (145,168) and end[2]<at and end[1]-start[1]>=2470):
            raise ValueError('Missing A disable')
    else:
        raise ValueError('Different Timer0 mask or compare state')
    flags = 2*int(at>=compare+16384)+4*int(b<=at)+int(o<=at)
    if ((compare-o)%64 or row['ocrA']!=((compare-o)//64-1)%256
            or row['counter0']!=((at-o)//64)%256 or row['flags']!=flags):
        raise ValueError('Different Timer0 phase or pending flags')


def same(row,expected):
    for k,value in expected.items():
        if type(row[k]) is not type(value) or row[k]!=value:
            raise ValueError(f"{row['at']} field {k}",row[k],value)


def fixed(row,pin,samples,targets,ticks=0):
    if type(ticks) is not int or ticks not in (0,0x100):
        raise ValueError('Expected idle foreground or a feature-only tick')
    at = row['at']
    pc,sp,digest = pin
    i = 29325+(at-DATE(29325))//4096-int(row['nextB']<=at)
    same(row,dict(pc=pc,sp=sp,memory=digest,irq=0,enabled=1,skip=False,sticky=False,
         ticks=ticks,samples=samples,high=128,unused=0,counter=i%391,nextB=DATE(i+1),
         tool=0x2a1,temperature=[190.,210.],bed=dict(channel=1,target=0,request=0),
         wrap=h.prior.WRAP,cleared=7308325,mask3=2,mask5=0,targets=list(targets)))
    if row['flags3']&3 or not row['cleared']<at<row['wrap']+h.prior.TURN:
        raise ValueError('Pending Timer3 compare or overflow')


def dispatcher(row,pin,samples,targets,reads):
    fixed(row,pin,samples,targets)
    same(row,dict(pc=0x36304,sp=8687,received=reads,reads=reads,fifo=0))
    if row['queue'][-1]<=0 or not row['drive'].endswith('00'):
        raise ValueError('Different dispatcher state')
    return row


def settled(step,correction,previous=0):
    if (type(previous) is not int or type(correction) is not int
            or correction-previous not in (0,-1) or not -256<=correction<=previous<=0):
        raise ValueError('Expected an unchanged or single-step negative Z correction')
    z = 256+correction
    return dict(xyz=[step-1372,0,z],z=[z,256,0,correction,correction])


def opening(row,pin,clock,first,samples,targets,descriptors,model,carry=0,consumed=0,
            correction=0,origin=0,ticks=0):
    """First unmasked foreground boundary after a completed Timer1 service."""
    at = row['at']
    packet,step,t,b,o,commands,tx,size = clock
    last,selected,ret = row['last17']
    if not (last<=selected<ret<at<=ret+5 and at<min(t,first+consumed*640)):
        raise ValueError('Expected opening after Timer1 before next match and byte')
    if consumed and first+(consumed-1)*640>at:
        raise ValueError('Expected opening after Timer1 before next match and byte')
    for v,previous in ((22,b-4096),(23,o-16384)):
        event,start,mark = row['last'+str(v)]
        if not previous==event<=start<mark<at:
            raise ValueError('Different Timer0 history')
    fixed(row,pin,samples,targets,ticks)
    timer(row)
    if row['flags']&row['mask']!=carry:
        raise ValueError('Unexpected interrupt carry-in')
    x = step-1372
    reads = 68+22*(packet-15)+consumed
    state = model.initial(packet,step,size)
    n = state['n']
    raw = bytearray(descriptors[n])
    raw[60:64] = state['remaining'].to_bytes(4,'little')
    result = dict(packet=packet,step=step,firstByte=first,repeat=0,**row)
    same(result,dict(commands=commands,txenabled=tx,received=reads,reads=reads,fifo=0,
        last=last,nextT=t,nextB=b,nextO=o,top=t-last-1,neutral=True,
        xy=[x,0,x,0],**settled(step,correction,origin),
        descriptorNow=raw.hex(),successor=descriptors[n+1].hex(),following=descriptors[n+2].hex(),
        **state))
    return result


def queue(events,windows,base,depth,sizes):
    low = depth
    counts = [0,0]
    last = base
    start_depth = depth
    if not windows or len(windows)!=len(sizes) or base>=windows[0][1] or any(
            x[0]+1!=y[0] or x[2]>=y[1] for x,y in zip(windows,windows[1:])):
        raise ValueError('Missing or unordered packet windows')
    for date,old,new,pc in events:
        if not last<date<=windows[-1][-1]:
            raise ValueError('Disordered or out-of-range queue change')
        last = date
        if old!=depth or (new-old,pc) not in ((-1,0x28484),(1,0x1707a)) or not 3<=new<=40:
            raise ValueError('Different queue writer or depth')
        depth = new
        low = min(low,new)
        counts[new>old] += 1
    minima = []
    for (_,at,stop),size in zip(windows,sizes,strict=True):
        start = ([start_depth]+[new for date,_,new,_ in events if date<at])[-1]
        if start!=size:
            raise ValueError('Unexpected packet occupancy')
        minima.append(min([start]+[new for date,_,new,_ in events if at<=date<=stop]))
    return dict(minimum=low,last=depth,removed=counts[0],published=counts[1],windows=minima)


def observed(directory,rows,ticks,base,depth):
    actual = p.r.j.v.host.actual
    checks = []
    windows = [[r['packet'],r['at'],r['firstByte']+TAIL] for r in rows]
    sizes = [r['queue'][-1] for r in rows]
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(directory/f'pause-{ms}.json',pin)
        times = [[t-p.C for t in data['rows']['22'][k-1]] for k in ticks]
        for k,(date,start,mark,end) in zip(ticks,times,strict=True):
            assert DATE(k)==date<=start<mark<end<=date+grid.t.B_MAX
        events = [(t-p.C,a,b,pc) for t,a,b,pc in data['depths']
                  if base<t-p.C<=windows[-1][-1]]
        for row in rows:
            i = row['reads']
            assert [t-p.C for t,*_ in data['received'][i:i+22]]==[
                    row['firstByte']+640*k for k in range(22)]
            assert row['last17']==[t-p.C for t in next(r for r in data['rows']['17']
                    if r[0]-p.C==row['last'])]
            assert row['compa']==[[t-p.C for t in r] for r in data['rows']['21']
                    if r[-1]-p.C<row['at']][-2:]
        grants = [(t-p.C,w) for t,w in data['grants'] if base<t-p.C<=windows[-1][-1]]
        checks.append((events,queue(events,windows,base,depth,sizes),times,grants))
    assert len(checks)==4 and checks==[checks[0]]*4
    _,depths,service,grants = checks[0]
    return windows,depths,service,grants


def verify(row,descriptors):
    at = row['at']
    if at not in CUTS and at!=EXTRA:
        raise ValueError('Unknown entry')
    clock = CLOCKS[at]
    packet = clock[0]
    return opening(row,PINS[at],clock,FIRST[packet-107],2 if packet<=114 else 0,
                   TARGETS,descriptors,motion,4 if at==EXTRA else 0)


def inside(row,descriptors):
    return opening(row,PINS[INSIDE],CLOCKS[INSIDE],FIRST[0],2,TARGETS,descriptors,motion,consumed=11)


def finish(history,earlier,old,stamps,images,postfg,morecut,morespan,turngrid,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    result = h.finish(history,earlier,old,images[h.BASE],images[h.START],postfg)
    if sha256(('WAIT_RXHIGHCUT '+p.line(result)+'\n').encode()).hexdigest()!=INPUTS['HIGHCUT']:
        raise ValueError('Different HIGHCUT history')
    previous,span,calendar = [p.fg.s.load(k,f.read_bytes(),INPUTS[k]) for k,f in
             zip(('MORECUT','MORESPAN','TURNGRID'),(morecut,morespan,turngrid),strict=True)]
    assert previous['prior']['HIGHCUT']==INPUTS['HIGHCUT']
    assert previous['cuts'][-1]['at']==motion.AT==prior.CUTS[-1]
    assert previous['cuts'][-1]['queue'][-1]==previous['depths']['last']==28
    assert span['observed']==[2024,9934012,FIRST[0]] and span['nextB']==DATE(TICKS[0])
    assert span['observed'][1]+1919<span['nextB']<HEADS[0]<CUTS[0]
    assert calendar['first']==list(FIRST)==list(grid.TIMES)
    assert calendar['through']==grid.END and calendar['ticks']==[[k,DATE(k),c]
                    for k,c in zip(TICKS,(280,267),strict=True)]
    assert set(CLOCKS)==set(CUTS)|{EXTRA,INSIDE} and set(PINS)==set(CLOCKS)|set(HEADS)
    assert set(PINS)<=stamps.keys() and all(stamps[at]['at']==at for at in PINS)
    raw = table(images[motion.AT])
    rows = [verify(stamps[at],raw) for at in CUTS]
    assert [r['packet'] for r in rows]==list(range(107,123))
    assert tuple(r['step'] for r in rows)==STEPS
    assert [motion.bind(r) for r in rows]==[motion.trajectory(n) for n in range(107,123)]
    heads = [dispatcher(stamps[at],PINS[at],2-2*i,TARGETS,rows[8*i]['reads'])
             for i,at in enumerate(HEADS)]
    windows,depths,service,grants = observed(directory,rows,TICKS,motion.AT,28)
    assert depths==dict(minimum=26,last=28,removed=16,published=16,windows=[27]*11+[28]*5)
    assert grants==[(10017216,TARGETS[0])] and grants[0][0]<HEADS[0]
    assert all(r[-1]-r[1]<=a[-1] for r,a in zip(service,calendar['ticks'],strict=True))
    assert windows[7][-1]<DATE(TICKS[1])<service[1][-1]<HEADS[1]<CUTS[8]
    assert windows[-1][-1]<grid.END
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=INPUTS,table=motion.TABLE,source=motion.AT,dispatchers=heads,
                cuts=rows,windows=windows,depths=depths,ticks=service,grants=grants,
                extra=[verify(stamps[EXTRA],raw)],inside=[inside(stamps[INSIDE],raw)])


def run(postfg,morecut,morespan,turngrid,directory,*args):
    images = {}
    def capture(at,raw):
        if at in (motion.AT,h.BASE,h.START):
            images[at] = raw
    values = observe(args,capture,PINS,11582889)
    return finish(*values,images,postfg,morecut,morespan,turngrid,directory)


if __name__=='__main__':
    print('WAIT_RXTURNCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
