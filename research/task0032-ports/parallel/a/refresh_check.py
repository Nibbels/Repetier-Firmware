"""Read-only checks on an X44 Solo periodic-refresh trace. No timing extrapolation."""
from collections import Counter, namedtuple
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
import zlib

PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
RATIO=419430
UNIT=1<<23
Row=namedtuple('Row','what pc t x y z nominal ratio rest net count pending current previous fade low high')
PC={'tick':0x2b792,'take':0x2b69c,'periodic':0x11390,'publish':0xf0f8,
    'layer':0x29400,'cross':0x294c6,'base':0x36e7e,'extra':0x36f22,'retire':0x31eae}

def external():
    # Build the independent 11x11, zero-reference format-10 input.
    def crc(data):return struct.pack('<I',zlib.crc32(data))
    select=struct.pack('<HBB',10,1,0)
    header=struct.pack('<HBBBBii',10,1,11,11,0,0,0)
    body=struct.pack('<143H',*range(15,216,20),*range(30,231,20),*[0]*22,*[128]*99)
    data=bytearray(b'\xff'*32768)
    data[0x7c00:0x7c08]=select+crc(select)
    data[0x4600:0x4612]=header+crc(body+header)
    data[0x4640:0x4640+len(body)]=body
    return sha256(data).hexdigest()


def review(trace):
    assert trace['elf']==PILOT and trace['external']==external() and trace['releaseProof'] is False
    rows=[Row(*row) for row in trace['samples']]
    assert all(a.t<=b.t for a,b in zip(rows,rows[1:]))
    for r in rows:
        if r.what in PC:
            assert r.pc==PC[r.what],(r.what,hex(r.pc))
    def select(what):
        return [r for r in rows if r.what==what]
    start,=select('begin')
    assert (start.x,start.y,start.z,start.nominal)==(9905,6095,2880,2880),start
    assert (start.pending,start.current,start.previous,start.fade,start.low,start.high)==(2880,2560,2240,320,0,0)
    assert (start.count,start.ratio,start.rest,start.net)==(0,0,0,105),start
    # Check every batch's timing relative to the real command loop. In the
    # early variant, only the batch after homing is shifted by one byte.
    bed='x10' in trace
    heater='M104 S210\n'+('M140 S60\n' if bed else '')
    prep=['G28\n',heater+'G1 Z0.25 F300\nG1 X1 E0.125 F1200\nG1 Z1.75 F300\nG1 X2 E0.25 F1200\nM400\n',
          'G1 Z2 F300\nG1 X3 E0.375 F1200\nG92 E0\nG1 X65 Y40 F5880\nG1 Z2.25 F300\nM400\n']
    first='G1 X85 E1 F150\nG1 Z2.5 E1 F300\n'
    follow='G1 X105 E2 F150\n'
    batches=prep+([first,follow] if bed else [first+follow+'M400\n'])
    waits=[10000,10000 if bed else 10640,10000,10000]+([48010000] if bed else [])
    states=trace['states']
    assert len(states)==2*len(batches)-1
    assert [s['commands'] for s in states[::2]]==[sum(b.count('\n') for b in batches[:i])
                                                   for i in range(len(batches))]
    assert trace['host']==[[s['at']+wait,b] for s,b,wait in zip(states[::2],batches,waits,strict=True)]
    ready=states[6]
    assert ready['at']==start.t and ready['xyz']==[9905,6095,2880]
    assert ready['xy']==[9905,6095,9905,6095] and ready['z']==[2880,2880,0,0,0]
    assert (ready['xyref'],ready['zref'],ready['cmp'],ready['active'])==(3,1,1,1)
    assert (ready['e'],ready['lines'],ready['queued'])==(0,0,0)
    assert all(trace['vectors'][str(v)]>0 for v in (17,21,22,23,25,26))
    assert trace['vectors']['25']==sum(len(b) for b in batches)
    assert all(not s['loss'] and not s['terminal'] for s in states)
    assert not any(term in trace['output'] for term in ('Error:', 'Resend:', 'Skip'))
    assert len(trace['commands'])==sum(data.count('\n') for _,data in trace['host'])
    assert all(a<b for a,b in zip(trace['commands'],trace['commands'][1:]))
    assert len(trace['commands'])==17 and start.t<trace['commands'][states[6]['commands']]
    confirmed,next_layer=select('layer')
    cross,=select('cross')
    assert (confirmed.current,confirmed.previous,confirmed.fade)==(2880,2560,320)
    assert (cross.low,cross.high)==(2560,2880)
    assert (next_layer.current,next_layer.previous,next_layer.fade)==(3200,2880,320)
    assert confirmed.t<cross.t<next_layer.t
    assert all((r.low,r.high)==(2560,2880) for r in rows if r.t>=cross.t)
    edges=trace['edges']
    assert all(a[0]<b[0] for a,b in zip(edges,edges[1:]))
    assert [r[1:] for r in edges[:3047]]==[[1,x,6095,2880] for x in range(9906,12953)]
    assert [r[1:] for r in edges[3047:3367]]==[[8,12952,6095,z] for z in range(2881,3201)]
    tail=edges[3367:]
    assert tail and [r[1:] for r in tail]==[[1,12953+j,6095,3200] for j in range(len(tail))]
    x1,xend,z1,zend,x2=(edges[j][0] for j in (0,3046,3047,3366,3367))
    assert next_layer.t<xend and xend<z1<zend<x2
    bases=select('base')
    extras=select('extra')
    assert len(bases)==286 and len(extras)==13
    assert all((r.nominal,r.ratio,r.rest)==(2880,RATIO,(i*RATIO)%UNIT)
               for i,r in enumerate(bases[:280]))
    assert all((r.nominal,r.ratio,r.rest)==(3200,0,UNIT-112) for r in bases[280:])
    expected=[i for i in range(1,281) if i*RATIO//UNIT>(i-1)*RATIO//UNIT]
    assert all(bases[i-1].t<r.t<bases[i].t and (r.nominal,r.ratio,r.rest)==(2880,RATIO,(i*RATIO)%UNIT)
               for i,r in zip(expected,extras,strict=True))
    assert bases[279].t<z1 and bases[280].t>=zend
    net=sum(sign for t,sign,high,_ in trace['extruder'] if start.t<t<z1 and high)
    assert net==293 and not any(z1<=t<=zend for t,_,_,_ in trace['extruder'])
    assert select('z1')[0].net-start.net==net
    # A periodic publication is a real COMPB store, a take by the
    # foreground, the call from checkForPeriodicalActions, and the final
    # 32-bit ratio store. None of these is an M400 endpoint call.
    schedule=[r for r in rows if r.what in ('tick','take','periodic','publish')]
    assert all(a.t<b.t for a,b in zip(schedule,schedule[1:]))
    assert [r.what for r in schedule]==['tick','take','periodic','publish']*len(select('publish'))
    clear=next(r for r in schedule if r.what=='publish' and r.t>z1 and r.ratio==0)
    i=schedule.index(clear)
    chain=schedule[i-3:i+1]
    assert [r.what for r in chain]==['tick','take','periodic','publish'],chain
    assert all(a.t<b.t for a,b in zip(chain,chain[1:]))
    assert z1<clear.t<zend and 2880<clear.nominal<3200
    assert all(r.ratio==RATIO for r in chain[:3]) and all(r.rest==UNIT-112 for r in chain)
    assert all(r.ratio==0 for r in rows if r.t>=clear.t)
    assert all(r.ratio==RATIO for r in rows if bases[0].t<=r.t<clear.t)
    assert any(next_layer.t<r.t<xend and r.ratio==RATIO for r in select('publish'))
    assert all(2880<r.nominal<3200 and r.count==2 for r in chain)
    assert (clear.current,clear.previous,clear.low,clear.high)==(3200,2880,2560,2880)
    if bed:
        assert trace['x10'] and trace['x4'] and trace['controllers'] and rows[-1].t<trace['deadline']
        assert x1<trace['host'][-1][0]<trace['commands'][-1]<next_layer.t<xend
    else:
        assert trace['commands'][-2]<next_layer.t<trace['commands'][-1]<x1
    return dict(case="delayed" if bed else "early",elf=PILOT,firstX=x1,lastX=xend,nextLayer=next_layer.t,
        earlyBy=round((xend-next_layer.t)/16000000,6),firstZ=z1,lastZ=zend,
        periodic={r.what:r.t for r in chain},nominalAtClear=clear.nominal,
        clearAfterZ=clear.nominal-2880,clearBeforeNextBase=bases[280].t-clear.t,
        nextX=x2,nextBase=bases[280].t,net=net,rest=clear.rest,checkedNextBase=6,
        periodicInZ=sum(1 for r in schedule if r.what=='publish' and z1<r.t<zend),
        counts=dict(Counter(r.what for r in rows)),releaseProof=False)


def controls(trace,proof):
    # Scope the adverse edits to copies of the observations, after execution.
    # Forbid an invented periodic call, an omitted terminal store, and a
    # surviving ratio on the second line. Retain the original trace.
    from copy import deepcopy
    rows=[Row(*row) for row in trace['samples']]
    times=proof['periodic']
    def index(what,when):
        i,=[j for j,r in enumerate(rows) if r.what==what and r.t==when]
        return i
    edits=[]
    for what,t in times.items():
        i=index(what,t)
        edits.extend([('samples',i,'pc',0),('samples',i,'remove',0)])
    edits.extend([('samples',index('base',proof['nextBase']),'ratio',RATIO),
                  ('samples',index('layer',proof['nextLayer']),'low',0),
                  ('edges',3047,1,1),('host',1,0,trace['host'][1][0]-640)])
    for key,i,field,value in edits:
        bad=deepcopy(trace)
        target=bad[key]
        if field=='remove':
            del target[i]
        elif key=='samples':
            target[i][Row._fields.index(field)]=value
        else:
            target[i][field]=value
        try:
            review(bad)
        except (AssertionError,ValueError,StopIteration):
            continue
        raise AssertionError(('accepted damaged trace',key,i,field))
    return len(edits)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]
    for path in sys.argv[1:]:
        data=Path(path).read_bytes()
        trace=json.loads(data)
        proof=review(trace)
        proof['rejectedMutations']=controls(trace,proof)
        print(path,sha256(data).hexdigest(),json.dumps(proof,sort_keys=True))
