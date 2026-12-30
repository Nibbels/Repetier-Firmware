"""X44 #2995. Earliest possible continuation after the G1 LF, queue occupancy free."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtimeline as t

w,batch = t.w,t.epoch.batch
FLAG = 17994
SHORT = 2000


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xe8f4,'brcs .+2','rjmp .-246','cli ','lds r24, 0x0084','lds r25, 0x0085',
        'subi r24, 0x60','sbci r25, 0xff','cp r24, r12','cpc r25, r13','brcc .+2',
        'movw r24, r12','sts 0x0089, r25','sts 0x0088, r24')
    row(0xe818,'mov r8, r1','ldi r18, 0x80','mov r9, r18','mov r10, r1','mov r11, r1')
    row(0xe83c,'lds r24, 0x0084','lds r25, 0x0085','subi r24, 0x80','sbci r25, 0xff',
        'cp r24, r18','cpc r25, r19','brcc .+2','movw r24, r18',
        'sts 0x0089, r25','sts 0x0088, r24')


def floor(flag,previous,remaining,age,level):
    if (any(type(x) is not int for x in (flag,previous,remaining,age,level))
            or flag!=FLAG or previous!=3000 or remaining!=0 or not 0<=age<=25174
            or not 12<=level<=15):
        raise ValueError('Outside the first warmup decision')
    due = (level+2)*t.PERIOD-age
    # Until the proposed earliest new event, this correction cannot
    # shorten even an idle TOP. A zero return leaves TOP unchanged.
    top = min(previous,61000,SHORT,min(3000,due),min(32768,due))
    return flag+top+1


def cuts(img,age):
    checked = 0
    for phase in (0,1,1839,1840,1841,1999,2000):
        for delay,start in ((SHORT,0xe8f8),(3000,0xe802),(batch.WARM,0xe802)):
            for limit in (0,2):
                cpu = batch.Piece(img)
                for a,v in ((0x673,4),(0x488,1),(0x100,limit),(0x109,2),(t.epoch.LEVEL,12)):
                    cpu.put(a,v)
                for a,v in ((0x46a,13),(0x46e,3),(0x45e,3),(0x47e,256000),(t.epoch.TICK,age)):
                    cpu.put(a,v,4)
                cpu.put(0x84,phase,2)
                cpu.word(12,delay,4)
                cpu.part(start,0xe93e)
                expected = max(phase+160,SHORT) if delay==SHORT else (
                    3000 if delay==3000 else (42014-age if limit else 32768))
                assert cpu.get(0x88,2)==expected,(phase,limit,delay,cpu.get(0x88,2))
                assert cpu.get(batch.WAIT,4)==max(0,delay-expected)
                checked += 1
    return checked


def backlog(next_flag):
    # For #30 only the old-timer branch needs the new flag threshold.
    # For #33 use the first byte of a two-deep run, not the second.
    first,second = 29*t.STEP,31*t.STEP
    if type(next_flag) is not int or next_flag<=max(first+t.LIMIT-t.READ,second):
        raise ValueError('Fresh or resumed Timer1 not excluded')
    a = t.carry.case(29,1,fresh=False)[0]
    b = t.carry.case(31,2,resume=False)[0]
    assert (a,b)==(1157,1116)
    return [a,b]


def run(root,archive,sources,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    d = t.run(root,archive,sources,traces)
    record = ('WAIT_RXTIMELINE '+json.dumps(d,sort_keys=True)+'\n').encode()
    assert sha256(record).hexdigest()=='ff1ca67a219dacd25cad35aad2b4aaaa3a673988b30a481ce0430f9c01dfd6b7'
    assert t.epoch.LF<d['flags'][6]==FLAG
    age = FLAG+t.epoch.START-t.epoch.RISES[-1]
    assert age==25174 and 42014-age==16840
    with redirect_stdout(sys.stderr),patch.object(w.fault,'check_graph',lambda *args:args):
        ins,*_ = w.fault.prepare(archive,root)
        anchors(ins)
        w.fault.reject_changes(anchors,ins,{0xe902:'r24, 0x61',0xe81a:'r18, 0x08',0xe844:'r24, 0x81'})
        img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
        assert batch.publish(img)==440
        probes = cuts(img,age)
    next_flag = floor(FLAG,3000,0,age,12)
    cases = backlog(next_flag)
    first,second = d['six']
    first.remove(30)
    second.remove(33)
    assert len(first)==15 and second==[57,58,59] and second==d['elevenIfIdle'][1]
    return dict(archive=d['archive'],timer=FLAG,earliest=next_flag,limits=cases,slices=probes,
                open=[first,second],elevenIfIdle=d['elevenIfIdle'],conditional=True,
                earlierRxLossExcluded=False,serverProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXARM',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
