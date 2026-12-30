"""X44 #2995. Timer3 and Timer5 guard horizons from two checked dispatcher cuts."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisecut as cut, wait_rxcruisegrid as grid, wait_rxlease as lease
from joint import wait_activeclock as clock, wait_activelease as owner

v,fault,stop = cut.v,clock.fault,owner.s.stop
DIV,TOP = lease.DIV,lease.TOP
START = (10331616,10339106)
DATES = (cut.prev.AT,cut.AT)
ENDS = (grid.END,grid.END+391*grid.t.poll.GRID)


def fields(mem):
    if (len(mem)!=8704 or mem[0x71]!=2 or mem[0x73] or mem[0x90:0x93]!=bytes((0,4,0))
            or mem[0x120:0x123]!=bytes((0,4,0)) or mem[0x9a:0x9c]!=bytes(2)
            or mem[0x7ec:0x7ee]!=bytes((250,0)) or mem[0x809] or mem[0x88f]!=1 or mem[0x4d6]!=1):
        raise ValueError('Expected free-running timers and powered channel zero only')
    return [int.from_bytes(mem[a:a+2],'little') for a in (0x98,0x128)]


def samples(*args):
    def observe(meta,mem,regs):
        cut.points()[meta[0]-v.C](meta,mem,regs)
        return fields(mem)
    checks = {at:observe for at in DATES}
    if len(args)==1:
        directory, = args
        records = {}
        for i,row in enumerate(json.loads((directory/'events.json').read_text())):
            at = row[0]-v.C
            if at in checks:
                assert at not in records
                records[at] = observe(row,(directory/f'{i}.mem').read_bytes(),(directory/f'{i}.reg').read_bytes())
    elif len(args)==6:
        records = cut.observe(args,checks)
    else:
        raise ValueError('Expected a snapshot directory or the six replay arguments')
    assert records=={455030:[51077,51067],2245911:[57622,57846]}
    return records


def origin(start):
    """Last BOTTOM preceding C on the shared phase-zero prescaler."""
    return start//DIV*DIV+6*DIV*65536


def prefix(data,t5,at,targets):
    """Use only the mask, compare writes and timer starts before this cut."""
    end = v.C+at
    assert (data['timer3'],t5[0])==START
    grants = [(t,n) for t,n in data['grants'] if t<end]
    masks = [(t,m) for t,m in data['leaseMask'] if t<end]
    writes = [r for r in t5[3] if r[0]<end]
    assert [grants[-1][1],writes[-1][2]]==targets
    assert all(START[0]<t<end and m in (0,2) for t,m in masks)
    assert all(a[0]<b[0] for a,b in zip(masks,masks[1:]))
    assert masks[-1][1]==2 and grants[-1][0]<masks[-1][0]<end
    armed = [t for t,m in masks if m]
    assert len(armed)==2*len(grants) and all(t<armed[2*i]<armed[2*i+1] for i,(t,n) in enumerate(grants))
    assert all(armed[2*i-1]<grants[i][0] for i in range(1,len(grants)))
    for i,(t,n) in enumerate(grants):
        old = (t-origin(START[0]))//DIV
        assert n-old in (TOP,TOP-1)
        if i:
            assert old<grants[i-1][1]-4
    # No event before the cut: check every Timer5 period independently
    # of the list of simulated flags or any later successful renewal.
    lease.periods(t5[0],end,[f for f in t5[2] if t5[0]+f<end],writes)
    return [grants[-1][0]-v.C,writes[-1][0]-v.C]


def horizon(at,end,targets):
    if (type(at) is not int or type(end) is not int or not 0<=at<end or len(targets)!=2
            or any(type(n) is not int or not 0<n<65536 for n in targets)):
        raise ValueError('Expected ordered cuts and two initial compares')
    rows = []
    for start,n in zip(START,targets,strict=True):
        base = origin(start)-v.C
        a,b = (at-base)//DIV,(end-base)//DIV
        first = base+DIV*(n-4)
        if not (1<a<=b<65536 and 5<=n-b<=n-a<=TOP and first>end):
            raise ValueError('Initial guard may expire')
        # A new sample cannot precede this cut. Unwrap new targets,
        # even when the value stored in OCR is below the current TCNT.
        assert n<=a+TOP<=b+TOP<2*65536 and b<a+TOP-4
        rows.append(dict(target=n,left=[n-a,n-b],guard=first,flag=first+5*DIV))
    return rows

def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xd294,'lds r24, 0x0128','lds r25, 0x0129','lds r18, 0x0124','lds r19, 0x0125',
        'sbiw r24, 0x05','sub r24, r18','sbc r25, r19','cpi r24, 0xd0','sbci r25, 0x30',
        'brcc .+12','in r24, 0x1a','lsr r24','andi r24, 0x01','ldi r25, 0x01','eor r24, r25')
    row(0xded8,'in r24, 0x18','lds r25, 0x0071','and r24, r25','andi r24, 0x06',
        'breq .+4','call 0xdb4e')
    row(0xdf26,'lds r24, 0x04d6','and r24, r24','breq .+12','call 0xd294',
        'cpse r24, r1','rjmp .+4','call 0xdb4e','call 0xdbba')
    row(0xe4d2,'ld r9, z','lds r14, 0x0094','lds r15, 0x0095','cpse r9, r1','rjmp .+52',
        'ldi r31, 0x2c','sub r14, r31','ldi r31, 0xcf','sbc r15, r31',
        'and r17, r17','breq .+52','cpi r17, 0x01','brne .+2','rjmp .+134')
    row(0xe514,'movw r22, r14','call 0xd252','cpse r24, r1','rjmp .-62','rjmp .-208',
        'sts 0x0099, r15','sts 0x0098, r14','cpse r9, r1','rjmp .+2','out 0x18, r16',
        'lds r22, 0x0094','lds r23, 0x0095','mov r24, r17','call 0xd252')
    row(0xe578,'sts 0x009b, r15','sts 0x009a, r14','rjmp .-90')
    row(0xd252,'and r24, r24','breq .+16','cpi r24, 0x01','brne .+46',
        'lds r24, 0x009a','lds r25, 0x009b','ldi r18, 0x04','rjmp .+10',
        'lds r24, 0x0098','lds r25, 0x0099','ldi r18, 0x02','sub r24, r22','sbc r25, r23',
        'sbiw r24, 0x05','cpi r24, 0xd0','sbci r25, 0x30','brcc .+8','in r25, 0x18',
        'and r25, r18','ldi r24, 0x01','breq .+2','ldi r24, 0x00')
    row(0xdc5e,'lds r18, 0x0071','com r28','and r28, r18','sts 0x0071, r28')


def linked(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xd2a4:'r24, 0x04',0xdee0:'r24, 0x02',0xe4e4:'r31, 0xce',
        0xe524:'0x009a, r14',0xe52c:'0x18, r1',0xd274:'r24, 0x04'})
    clock.anchors(ins)
    owner.anchors(ins)
    stop.anchors(ins)
    stop.clock(code,ins,g,r,c)
    duty = stop.duty
    duty.anchors(ins)
    duty.passive(ins,code,(None,g,r,c))
    owner.ownership(ins,g,r,c)
    op = partial(fault.dms.axes.op,ins)
    expected = {0x90:{0x35a3e,0x35a50,0x360f6},0x91:{0x70b6,0x35a3a,0x35a54,0x360f2,0x36124},
                0x94:{0x35a4a,0x36102},0x95:{0x35a46,0x360fe},
                0x98:{0xe524,0x3611a},0x99:{0xe520,0x36116},0x9a:{0xe57c,0x36112},
                0x9b:{0xe578,0x3610e},0x71:{0xd914,0xdb64,0xdc66,0xe572,0x35a36,0x360ee},
                0x809:{0xd900,0xdb50},0x88f:{0x3612a},0x4d6:{0x70ae,0x35ab8,0x35b1a,0x36224}}
    for a,owners in expected.items():
        assert clock.marker.writes(op,ins,a)==owners
    assert {p for p in ins if op(p)[0]=='out' and op(p)[1].startswith('0x18,')}=={
        0x35a4e,0x36120,0xd1fa,0xe52c}
    assert r[0xe4e0]=={0xe4dc,0xe51c} and r[0xe528]=={0xe524,0xe580,0xe4fa}
    duty.chain(r,0xe4d2,0xe4d4,0xe4d8,0xe4dc)
    duty.chain(r,*range(0xe4e0,0xe4ec,2),0xe520,0xe524)
    duty.chain(r,0xe4ea,0xe4ec,0xe4ee,0xe4f0,0xe578,0xe57c,0xe580)
    duty.chain(r,0xe528,0xe52c)
    duty.chain(r,0xefa4,0xefa8,0xefac,0xefb0,*range(0xefb4,0xefc4,2),0xefc6,0xefc8,0xefca,0xefce)
    assert not any(set(expected)&s for s in duty.objects.expected().values())
    assert c[0xe516]==c[0xe538]==0xd252 and r[0xe52e]=={0xe52a,0xe52c}
    for vno in (17,21,22,23,25,26):
        seq = set(duty.objects.irq.audit(code,vno)[1])
        assert not seq&{0xe520,0xe578,0xe52c,0xe572,0xefa4,0xefce}
    assert all(stop.fits(d)==(5<=d<=TOP) for d in range(65536))
    assert 65536-0xcf2c==TOP==clock.TOP and DIV==256


def run(root,archive,traces,progress,*images):
    if not __debug__:
        raise ValueError('Enable assertions')
    records = samples(*images)
    assert [origin(s) for s in START]==[110994688,111002368]
    result = []
    for at,end in zip(DATES,ENDS,strict=True):
        targets = records[at]
        rows = []
        for ms,(pin,_) in v.host.actual.PINS.items():
            data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
            t5 = v.host.actual.load(progress/f't5-{ms}.json',lease.PINS[ms])
            rows.append(prefix(data,t5,at,targets))
        assert len(rows)==4 and rows==[rows[0]]*4
        until = end+grid.t.B_MAX
        t3,t5 = horizon(at,until,targets)
        result.append(dict(at=at,through=until,last=rows[0],timer3=t3,timer5=t5))
    linked(root,archive)
    return dict(build=2995,cuts=result,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXCRUISELEASE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
