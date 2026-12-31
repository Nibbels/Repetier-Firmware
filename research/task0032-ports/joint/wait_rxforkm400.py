"""X44 #2995. Allow M400 inside the last three receive windows while the ring stays occupied."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
from struct import unpack_from
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_booking as book
from joint import heatwait, wait_rxforkfgquiet as q, wait_rxforklater as later

PINS={k:later.PINS[k] for k in ('FORKFGSPAN','FORKMOREMOVE','FORKIDLEFLAT')}
PINS['FORKMOVEZERO']=later.flat.PINS['FORKMOVEZERO']
WAIT=0x9f90
GATES={0x9fac:0x9fae,0x9fb4:0x9fb8,0x9fd0:0x9fd4,0x9fda:0x9fde,
       0x9fea:0x9fec,0xa090:0xa094,0xa00e:0xa018,0xa018:0xa01c,
       0xa02a:0xa02c,0xa030:0xa034}


def anchors(ins):
    op=partial(q.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc+=ins[pc][0]
    row(0xb346,'ldi r23, 0x00','ldi r22, 0x00','ldi r24, 0x01','ldi r25, 0x00','call 0x9f90')
    row(0x9fa8,'cpi r24, 0x01','cpc r25, r1','brne .+16','lds r18, 0x04b8',
        'ldi r17, 0x00','cpse r18, r1','rjmp .+182','ldi r18, 0x01','sts 0x04b8, r18',
        'movw r12, r22','movw r14, r24')
    row(0x9fcc,'lds r24, 0x0aa2','cpse r24, r1','rjmp .+122','call 0x1e684',
        'mov r17, r24','cpse r24, r1','rjmp .+112','in r11, 0x3f','cli ',
        'lds r16, 0x0a6a','lds r24, 0x168f','cpse r24, r1','rjmp .+156')
    row(0xa08a,'ldi r24, 0x01','cp r14, r24','cpc r15, r1','breq .+2',
        'rjmp .-138','rjmp .-144')
    row(0xa006,'sts 0x0a43, r1','out 0x3f, r11','and r16, r16','breq .+8')
    row(0xa018,'cpse r17, r1','rjmp .+52','movw r24, r28','adiw r24, 0x01','call 0x8fb4',
        'ldi r24, 0x01','cp r14, r24','cpc r15, r1','brne .+8','ldi r24, 0x02',
        'ldi r25, 0x00','cpse r16, r1','rjmp .+4','ldi r24, 0x01','ldi r25, 0x00',
        'call 0x9df2','rjmp .-114')


def routes(ins,irq,g,r,c,code):
    graph=(ins,g,r,c)
    anchors(ins)
    q.fault.reject_changes(anchors,ins,{0xb34a:'r24, 0x00',0x9fe6:'r24, 0x168b',
                                       0x9fec:'.+154',0xa006:'0x0a43, r24',0xa03c:'.-112'})
    heatwait.anchors(ins)
    heatwait.occupied(ins,code)
    heatwait.wait(ins,code,graph)
    q.front.routes(*graph)
    _,queued=q.rev.nxt.wake.routes(*graph)
    assert q.d.ENTRY[400]==0xb346 and c[0xb34e]==WAIT and q.front.WAIT==0x9fe0
    active=heatwait.local(g,[WAIT],GATES)
    assert GATES.keys()<=active<=queued
    assert {pc:c[pc] for pc in active&c.keys()}=={0x9fd4:0x1e684,0xa020:0x8fb4,0xa038:0x9df2}
    assert all(g[p] for p in active) and not active&{0x9fee,0xa046,0xa088}
    assert g[0x9fec]=={0xa08a} and g[0xa094]=={0xa006} and g[0xa03c]=={0x9fcc}
    # Without occupancy the machine really has a route to drain and return.
    free=heatwait.local(g,[WAIT],{k:v for k,v in GATES.items() if k not in (0x9fea,0xa018)})
    assert {0xa046,0xa088}<=free-active
    prices=q.rev.nxt.former.QUEUE
    assert prices==(19,21,23,24,26,31,33)
    assert all(a<=b for a,b in zip(prices,q.rev.CURVE,strict=True))
    return dict(wait=prices,narrow=q.rev.CURVE,local=len(active),profile=len(queued))


def linked(root,archive):
    with redirect_stdout(sys.stderr),patch.object(q.fault,'check_graph',lambda *args:args):
        graph=q.fault.prepare(archive,root)
        img=q.fault.builds.inspect(archive)
        return routes(*graph,img.flash[:img.text_size])


def cover(n,row,path):
    """Debit even non-final, incomplete and repeated Timer1 steps as retirements."""
    if (n not in (271,272,273) or n!=row['packet'] or row['commands']>263 or
            row['curve']!='narrow' or row['posts'] or row['ticks'] or row['irq']
            or row['reads']!=row['received'] or row['reads']!=later.offset(n)
            or any(row[k]!=path[k] for k in ('at','nextT','through','firstByte'))
            or not row['at']<row['nextT'] or row['at']>=row['firstByte']
            or row['through']!=row['firstByte']+640*(later.flat.size(n)-1)+1919):
        raise ValueError('Different entrance, foreground or packet')
    active,head,tail,count=row['queue']
    if (not active or head!=(row['n']+5)%40 or tail!=(head+count)%40 or not 1<=count<=40
            or path['first']!=row['step']+1):
        raise ValueError('Different ring or X position')
    xs=[s['x'] for s in path['steps']]
    if not xs or xs!=list(range(path['first'],path['stop'])) or set(map(str,xs))!=path['times'].keys():
        raise ValueError('Missing Timer1 step')
    flag=row['nextT']
    for x in xs:
        slot=path['times'][str(x)]
        if slot['flag']!=flag or slot['low']<=0:
            raise ValueError('Different Timer1 date')
        flag+=slot['low']
    if flag!=path['excluded'] or flag<=row['through'] or count<=len(xs):
        raise ValueError('Unpriced step or ring may become empty')
    return dict(count=count,charged=len(xs),remaining=count-len(xs),margin=flag-row['through'])


def resident(row,raw,until):
    """Prove occupancy even in both gaps. Ignore the head and the last resident slot."""
    active,head,tail,count=row['queue']
    n=row['n']
    slot=later.more.m.slot
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory'] or row['packet']!=271
            or row['commands']>=264 or row['reads']!=row['received'] or row['reads']!=5700
            or row['irq'] or not row['at']<row['firstByte']<until
            or raw[0x4b8] or raw[0xaa2] or raw[0xa9d]>=7 or raw[0xa6a] or raw[0xa43]
            or active!=slot(n) or head!=(n+5)%40 or tail!=(head+count)%40 or not 3<=count<=40
            or list(unpack_from('<HBBB',raw,0x168b))!=row['queue']):
        raise ValueError('Unbound ring, command state or motion owner')
    assert book.V_MAX==14939 and book.GAP==1+31999999//(2*book.V_MAX)==1072
    elapsed=until-row['at']
    minimum=0
    retired=1
    for i in range(1,count-1):
        p=raw[slot(n+i):slot(n+i)+65]
        dx,dy,dz,de=unpack_from('<IIII',p,4)
        limit,_,_,vmax,entry,exit_rate,_,left,task=unpack_from('<IIIHHHHIB',p,40)
        if (p[:4]!=bytes((207,0,0,159)) or task or dy or dz or dx not in (30,31)
                or de not in (3,4) or dx!=left or not 0<vmax<=book.V_MAX
                or max(entry,exit_rate)>book.V_MAX or limit>book.V_MAX**2):
            raise ValueError('Expected a complete productive X line')
        minimum+=(dx-1)*book.GAP
        retired+=int(minimum<=elapsed)
    if minimum<=elapsed:
        raise ValueError('Insufficient queued motion to cover the gaps')
    return dict(elapsed=elapsed,minimum=minimum,retirements=retired,remaining=count-retired)


def run(root,archive,directory,snapshots):
    if not __debug__:
        raise ValueError('Enable assertions')
    fg,more,idle,zero=later.rank.prior.load(PINS,[directory/(k+'.out') for k in PINS])
    assert fg['narrow']==list(q.rev.CURVE) and fg['arbitraryExtra']==6
    branches={}
    spans={}
    for ms,s in ((0,zero),(200,more),(275,more),(500,idle)):
        rows=fg['branches'][str(ms)]['cuts']
        row=rows['271']
        raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
        spans[ms]=resident(row,raw,rows['273']['through'])
        paths=s['motion'+(str(ms) if ms else '')]
        branches[ms]={n:cover(n,rows[str(n)],paths[str(n)]) for n in (271,272,273)}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=branches,continuous=spans,graph=linked(root,archive))


if __name__=='__main__':
    print('WAIT_RXFORKM400',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
