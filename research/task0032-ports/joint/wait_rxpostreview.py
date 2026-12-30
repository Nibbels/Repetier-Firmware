"""X44 #2995. Bind the independent N66..80 windows to the same input states and byte stream."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlevelspan as level, wait_rxnextjoint as after, wait_rxnextcut as cut

prev,z = level.prev,level.x.z
PINS = {
    'RASTERSPAN':prev.PINS['RASTERSPAN'],
    'POSTSPAN':'a066690cf47f0ff94b4bbc418e985134df2d16640cd76278fdfc585ae7ecceaa',
    'FASTSPAN':level.PINS['FASTSPAN'],
    'LEVELSPAN':'881bc893e9c1751112829159dcba3e70205821ae0003444e2c95ac808f4b357b',
    'NEXTJOINT':'22562330bf95415c842334b2a0374714650a3b0cc9ef8c9a8b7368df5690f139',
    'POSTCUT':prev.PINS['POSTCUT'],
    'LATECUT':level.PINS['LATECUT'],
    'NEXTCUT':after.PINS['NEXTCUT'],
}


def capture(args,rows):
    wanted = {row['at'] for row in rows}
    if len(args)==1:
        return {t:(args[0]/str(t)).read_bytes() for t in wanted}
    if len(args)!=6:
        raise ValueError('Expected the six replay inputs or the snapshot directory')
    result = {}
    read = cut.sample
    def save(cpu,pc,n):
        row = read(cpu,pc,n)
        t = row['at']
        if t in wanted:
            result[t] = bytes(cpu.mem)+bytes(cpu.r)
        return row
    with patch.object(cut,'sample',save):
        cut.observe(args)
    if set(result)!=wanted:
        raise ValueError('Missing projected state')
    return result


def projection(row,data):
    if len(data)!=8736 or sha256(data).hexdigest()!=row['memory']:
        raise ValueError('Different simulator memory or registers')
    a = z.plan(row['n'])
    def read(b,w):
        return int.from_bytes(data[b:b+w],'little')
    if not a['stable'] or read(0x796,2)!=a['vmax'] or read(0x798,4)!=a['dx']:
        raise ValueError('Different active maximum or segment length')
    if list(struct.unpack_from('<HBBB',data,0x168b))!=row['queue']:
        raise ValueError('Different queue')
    addr = z.slot(row['n'])
    if addr!=row['queue'][0] or read(0x688,4)!=a['dx']//2:
        raise ValueError('Wrong active slot or error accumulator')
    for b,w,key in ((0x88,2,'top'),(0x221,4,'delay'),(0x694,4,'phase'),(0x6a3,4,'energy'),
                    (0x6a7,4,'horizon'),(0x6ab,2,'rate'),(0x78c,2,'completed'),(0x78f,1,'braking'),
                    (0x792,4,'reserve'),(0xa35,2,'pending'),(0xa37,2,'lead'),(0x6e,2,'mask'),
                    (addr+60,4,'remaining')):
        if row[key]!=read(b,w):
            raise ValueError('Different field',key)
    if not read(0xa46,4)==read(0xa4e,4)==row['step']-1372:
        raise ValueError('Different physical or nominal X position')
    return [row['packet'],row['step'],a['vmax'],row['lead']]


def check(n,prior,row,record):
    count,end,first = prior
    if (row['packet']!=n or row['firstByte']!=record['first'] or first!=row['firstByte']
            or row['received']!=row['reads'] or row['reads']!=count+68 or row['fifo']
            or count!=22*(n-15) or not end+prev.rx.p.TAIL<row['at']<first
            or record['last']!=prev.hot.last(first)):
        raise ValueError('Different or unseparated packet')
    limits = record['byRun']
    if len(limits)!=3 or any(type(t) is not int or not 0<t<=prev.rank(k) for k,t in enumerate(limits)):
        raise ValueError('Missing read bound')
    return count+22,record['last']


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,post,fast,mid,late,head,body,tail = [prev.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:len(PINS)],strict=True)]
    assert body['prior']==PINS['POSTCUT'] and tail['prior']==PINS['LATECUT']
    assert mid['nextB']==head['nextTemperature']==body['through']+1==6779610
    assert mid['observed'][1]+prev.rx.p.TAIL<mid['nextB']<tail['dispatchers'][1]['at']<tail['cuts'][0]['at']
    rows = head['cuts']+body['cuts']+tail['cuts'][:4]
    refs = [post,fast,mid,late]
    records = [r for q in refs for r in q['packets']]
    assert len(records)==len(rows)==15
    prior = pre['observed']
    assert prior==[1122,5046748,5178333]
    memory = capture(inputs[len(PINS):],rows)
    states = []
    i = 0
    for report in refs:
        for record in report['packets']:
            row = rows[i]
            states.append(projection(row,memory[row['at']]))
            count,end = check(66+i,prior,row,record)
            i += 1
            first = (rows[i] if i<len(rows) else tail['cuts'][4])['firstByte']
            prior = [count,end,first]
        assert prior==report['observed']
    observed,checks = prev.replay(traces,66,records)
    assert observed==prior==[1452,7217547,7387396]
    assert checks==[r for q in refs for r in q['checks']]
    assert [66+i for i,(_,joined) in enumerate(checks) if joined]==[70]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                states=states,checks=checks,byRun=[r['byRun'] for r in records],
                added=observed[0]-pre['observed'][0],observed=observed)


if __name__=='__main__':
    print('WAIT_RXPOSTREVIEW',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
