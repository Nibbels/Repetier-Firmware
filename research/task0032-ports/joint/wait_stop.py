"""X44 #2995, masked motion and pressure stops after an actual Z wait.

All foreground conditions apply at their linked reads. The lease condition
excludes only 0xdc16 in this one revoke pair, never faults in the old T1.
"""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_duty as duty, wait_deadline as due, wait_fault as base, zmove_wait

faults,w = base.faults,base.g
fault,f = faults.fault,w.f
Z,MOTION,PRESSURE = w.Z,faults.MOTION,faults.PRESSURE
STOPS = MOTION,PRESSURE
FULL = {MOTION:(589,594,596,598,601,603,605),PRESSURE:(597,598,599,600,601,602,607)}
SHORT = {MOTION:(16,21,23,25,28,30,32),PRESSURE:(9,11,12,14,16,18,20)}
TAILS = dict(full=625,due=618,due15=611,due15Positive=610,dueOff=596,dueOffNegative=592)
# Paired revoke, motion F1, pressure F1. The linked walk verifies each row.
FEES = dict(any=(296,589,597),valid=(269,562,570),hotendZero=(284,577,585),
            hotendZeroValid=(257,550,558),bedZero=(255,548,556),bedZeroValid=(243,536,544),
            bothZero=(231,524,532),failed=(207,500,508),validNoDir=(269,527,554),
            validNoDirIdle=(269,523,552),bedZeroIdle=(255,544,554),
            bedZeroNoDir=(255,513,540),hotendZeroValidNoDir=(257,515,542))


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x36122,0x36124,0xdbca,0xdbce,0xdbda,0xdbde,0xdbfc,0xdc00)]==[
        ('ldi','r25, 0x04'),('sts','0x0091, r25'),('lds','r20, 0x0094'),('lds','r21, 0x0095'),
        ('lds','r18, 0x0098'),('lds','r19, 0x0099'),('lds','r18, 0x009a'),('lds','r19, 0x009b')]
    for start in (0xdbe2,0xdc04):
        assert [op(start+i) for i in range(0,12,2)]==[
            ('subi','r18, 0x05'),('sbc','r19, r1'),('sub','r18, r20'),
            ('sbc','r19, r21'),('cpi','r18, 0xd0'),('sbci','r19, 0x30')]
    assert [op(p) for p in (0xdbee,0xdbf0,0xdbf2,0xdc10,0xdc12,0xdc14,0xdc16)]==[
        ('brcc','.+38'),('sbic','0x18, 1'),('rjmp','.+34'),('brcc','.+4'),('sbis','0x18, 2'),
        ('rjmp','.+6'),('call','0xdb4e')]
    assert [op(p) for p in (0x1ebce,0x1ebd2,0x1ebec,0x1ebf0,0x1ec38,0x1ec3c,0x1ec3e)]==[
        ('lds','r24, 0x0438'),('and','r24, r24'),('lds','r24, 0x043c'),('cpi','r24, 0x03'),
        ('lds','r18, 0x0a42'),('and','r18, r18'),('breq','.+40')]
    assert [op(p) for p in (0x246f6,0x246fa,0x33090,0x332ba,0x332bc)]==[
        ('call','0x2b444'),('call','0x246ba'),('call','0x1ebfc'),('out','0x3f, r17'),
        ('rjmp','.-1514')]


def clock(code,ins,g,r,c):
    op = partial(fault.dms.axes.op,ins)
    watched = {0x38,0x90,0x91,0x94,0x95,0x98,0x99,0x9a,0x9b}
    writers = {p for p,(_,name,_) in ins.items() if name in ('out','sbi','cbi','sts')
               and int(op(p)[1].split(',')[0],16)+(0 if name=='sts' else 32) in watched}
    assert not any(watched & s for s in duty.objects.expected().values())
    for p,end in ((MOTION,0x246ec),(PRESSURE,0x33122)):
        assert not writers & fault.ticket.reachable((None,g,r,c),p,{end,0x332bc})
    for v in (17,26):
        assert not writers & set(duty.objects.irq.audit(code,v)[1])
    assert 0x36124 in writers
    duty.chain(r,0xdbd8,0xdbda,0xdbde,*range(0xdbe2,0xdbf4,2))
    duty.chain(r,0xdbfa,0xdbfc,0xdc00,*range(0xdc04,0xdc16,2))
    assert g[0xdbee]=={0xdbf0,0xdc16} and g[0xdbf0]=={0xdbf2,0xdbf4} and g[0xdbf2]=={0xdc16}
    assert g[0xdc10]=={0xdc12,0xdc16} and g[0xdc12]=={0xdc14,0xdc16} and g[0xdc14]=={0xdc1c}
    assert g[0x1ec3e]=={0x1ec40,0x1ec68} and g[0xdbc6]=={0xdbc8,0xdbca}


def fits(delta):
    return ((delta-5)&65535)<0x30d0


def horizon(before,hot,pair):
    """Timer3 only. Both TX and the old suffix return directly to CLI."""
    assert (before,hot,pair)==((153,13),61,296)
    assert all(fits(d)==(5<=d<=12500) for d in range(65536))
    def minimum(end):
        count = max((end+phase)//256 for phase in range(256))
        assert not fits(4) and all(fits(d-k) for d in range(5+count,12501)
                                   for k in range(count+1))
        return 5+count
    ends = [[84+625+intro+n for n in (hot,pair)] for intro in before]
    lower = [list(map(minimum,row)) for row in ends]
    assert ends==[[923,1158],[783,1018]] and lower==[[9,10],[9,9]]
    return dict(lastTest=ends,minimum=lower,maximum=12500)


def prices(code,ins,irq,g,r,c):
    from pwm_sample_state import edge_cycles
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x36122:'r25, 0x03',0xdbca:'r20, 0x0095',0xdbda:'r18, 0x009a',
        0xdbe2:'r18, 0x04',0xdbf0:'0x18, 2',0xdc0c:'r18, 0xd1',0xdc10:'.+2',0xdc12:'0x18, 1',
        0x1ebce:'r24, 0x0439',0x1ebf0:'r24, 0x02',0x1ec38:'r18, 0x0a43',0x1ec3e:'.+38',
        0x246fa:'0x2b444',0x33090:'0x1ebce'})
    clock(code,ins,g,r,c)
    fault.check_graph(ins,irq,g,r,c)
    assert faults.revoke.prepare(ins,irq,g,c)['broad'][0xdc9c]==288
    original = faults.prices(ins,irq,g,r,c)
    assert not set(STOPS)&faults.revoke.live((None,g,r,c))
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def charge(start,gates=None,sub=None,end=None):
        gates,sub = gates or {},sub or {}
        @cache
        def walk(p):
            if p==end:
                return irq['cost'](ins[p][1])
            if p in sub:
                return sub[p]
            if not g[p]:
                assert end is None and ins[p][1]=='ret'
                return irq['cost']('ret')
            body = charge(c[p],gates,sub) if p in c else 0
            return body+max(edge((p,),(q,))+walk(q) for q in g[p] if q==gates.get(p,q))
        return walk(start)

    motion = {0x246da:0x246dc,0x246e2:0x246f0}
    pressure = {0x33078:0x3307c}
    assert charge(MOTION,{0x246e2:0x246e4},end=0x246ec)==SHORT[MOTION][0]
    assert charge(PRESSURE,{0x33078:0x3307a},end=0x332bc)==SHORT[PRESSURE][0]
    idle,stale = {0x1ebd4:0x1ebdc},{0x1ebf2:0x1ebfa}
    dms = max(charge(0x1ebce,idle),charge(0x1ebce,stale))
    short = charge(0x1ebce,idle|stale)
    first,off,unknown = [charge(0x1ec1e,a) for a in ({},{0x1ec5c:0x1ec5e},{0x1ec3e:0x1ec68})]
    assert (dms,short,first,off,unknown)==(25,23,55,52,36)
    def stop(h,noDir=False,quiet=False):
        sub = {0xdc98:h,0x1ebce:short if quiet else dms}
        one = charge(0x2b444,sub=sub|{0x1ec1e:unknown if noDir else first})
        common = sub|{0x1ec1e:unknown if noDir else off}
        two = charge(0x246ba,sub=common)
        return (h,charge(MOTION,motion,{0x2b444:one,0x246ba:two},0x246ec),
                charge(PRESSURE,pressure,common,0x33122))
    def heater(gates,valid):
        body = faults.revoke.solve(ins,irq,g|gates,c,0xdc9c,tight=True,recent=valid)
        return charge(0xdc98,sub={0xdc9c:body+irq['cost']('ret')})
    hot,bed = {0xdbd8:{0xdbf4}},{0xdbfa:{0xdc1c}}
    rows = {}
    for key,gates in [('any',{}),('hotendZero',hot),('bedZero',bed),('bothZero',hot|bed)]:
        rows[key] = stop(heater(gates,False))
        assert rows[key][1:]==tuple(faults.ceiling(p,original[key],'all') for p in STOPS)
        if key!='bothZero':
            rows['valid' if key=='any' else key+'Valid'] = stop(heater(gates,True))
    rows['failed'] = stop(heater({0xdbc6:{0xdbc8}},False))
    for k in ('valid','bedZero','hotendZeroValid'):
        rows[k+'NoDir'] = stop(rows[k][0],True)
    rows['validNoDirIdle'] = stop(rows['valid'][0],True,True)
    rows['bedZeroIdle'] = stop(rows['bedZero'][0],False,True)
    assert rows==FEES
    # The first call clears the hotend. Only the bed comparison may
    # repeat. End the hotend prefix at either successor of the flag test.
    assert g[0x2b44e]=={0xdc98} and c[0x33082]==0xdc98
    before = (charge(MOTION,motion,{0x1ebce:dms,0xdc98:0,0x246fa:0}),
              charge(PRESSURE,pressure,{0xdc98:0,0x33086:0}))
    prefix = charge(0xdc98,{0xdc2c:0xdc36},{0xdbf2:0,0xdbf4:0,0xdc16:0,0xdc42:0,0xdca4:0})
    return dict(fees=rows,clock=horizon(before,prefix,rows['any'][0]))


def linked(g,start,ins,irq,*_,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = fault.builds.inspect(archive)
    assert build.info['archiveSha256']==fault.m.ARCHIVE and build.parts['elf']==fault.m.ELF
    code = build.flash[:build.text_size]
    out = prices(code,ins,irq,*fault.fg.graph(code)[1:])
    assert zmove_wait.linked(ins,irq)['paths']==[61,74,78,84]
    assert due.linked(g,start,ins,irq,archive=archive)['withoutFallback']==TAILS['due']
    assert due.bound(1179)['tx']==1817 and due.age_limit(1817,1179)==3002
    table = due.slots.bounds(g,start,ins,irq,unrestricted=True)
    def observe(ins,irq,price,pos,homed):
        assert due.uart.z_prices(ins,irq,price,pos,homed)
        a,b,c,d = [price(direction|enabled|{0x31090:-1})
                   for enabled in ({0xec8a:0xecc4},{0xec8a:0xec8c,0x2842e:0x28440})
                   for direction in (pos,homed)]
        assert (a,b,c,d)==(596,591,610,611)
        assert [max(409,522,592,*row) for row in ((a,b,c,d),(a,c),(a,b),(b,))]==list(TAILS.values())[2:]
    assert due.wait.bounds(g,start,ins,irq,table,archive,observe=observe)[Z]=={0:TAILS['full']}
    return dict(**out,tails=TAILS,conditional=True,releaseProof=False)


def trial(case,split,p,price,old=618,*,selected=None):
    key = Z,p
    assert case[:3] in (('broad',74,1),('broad',84,1))
    assert p in STOPS and p not in case[5]
    assert case[3][key]==f.chain.COMMON and case[10][Z]=={0:625} and old in TAILS.values()
    full = tuple(case[4][p])
    assert full==FULL[p] and 0<price<=full[0]==base.LIMITS[p]
    row = tuple(x-full[0]+price for x in full)
    assert all(x<=y for x,y in zip(SHORT[p],row,strict=True))
    alt = (*case[:4],{p:row},*case[5:10],{Z:{0:old}},*case[11:])
    (plain,n),(cut,k) = faults.heat.variants(alt,key)
    assert tuple(plain[4][p])==SHORT[p] and n is None and plain[9]==case[9]
    assert tuple(cut[4][p])==row and k==0 and cut[9]==faults.heat.PROOF['off'][1]
    # Both original motion profiles exceed the new bounds column by
    # column. Reject any split that suppresses a branch or lowers a cap.
    for cap in (SHORT[p],row):
        assert tuple(f.paths.profiles_for(split,p,cap))==(cap,)
    proof = w.timer.Proof({})
    def evaluate(model,key,split,*,verify):
        if selected is not None:
            assert model[1]==84 and selected in (61,78)
            shorter = (model[0],selected,*model[2:])
            assert list(proof.timelines(model,key,split))==list(proof.timelines(shorter,key,split))
            model = shorter
        return proof.rectangles(model,key,split,verify=verify)
    return faults.independent(evaluate,alt,key,split,verify=True)


def audit(case,split):
    """Reprice both sides of every F1 boundary without a shared T1 credit."""
    tx = case[1]
    limits = {}
    for kind,old in TAILS.items():
        limit = limits[kind] = 1279-33-tx-old
        for p in STOPS:
            assert f.covered(trial(case,split,p,limit,old),1,1)
            assert trial(case,split,p,limit+1,old)[f.LIMIT,f.LIMIT].bit_count()==10196
    for p in STOPS:
        assert base.trial(case,split,(Z,p),618)[f.LIMIT,f.LIMIT].bit_count()==10196
    closed = {mode:[name for name,(_,m,p) in FEES.items() if max(m,p)<=limit]
              for mode,limit in limits.items()}
    assert 'valid' not in closed['due'] and 'bedZeroValid' in closed['due']
    assert ('validNoDir' in closed['due'])==(tx==74)
    assert 'validNoDirIdle' in closed['due15Positive'] and 'valid' in closed['dueOffNegative']
    extra = []
    if tx==84:
        # A non-clearing marker and an empty-ring TX have their own
        # durations. Preserve all supporting 84-clock timelines.
        for selected,old in ((78,618),(78,611),(78,596),(61,618),(61,611)):
            limit = 1246-selected-old
            for p in STOPS:
                check = partial(trial,case,split,p,old=old,selected=selected)
                assert f.covered(check(limit),1,1)
                assert check(limit+1)[f.LIMIT,f.LIMIT].bit_count()==10196
            extra.append([selected,old,limit])
    return dict(tx=tx,limits=limits,both=closed,oneMore=10196,selected=extra)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('wait_stop.py SOURCE 2995.zip')
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(*args):
        print('WAIT_STOP',linked(*args,archive=archive),flush=True)
    due.solo_tx_phase.run(root,archive,follow=inspect)
