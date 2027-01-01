"""X44 #3006 and #1442. ADC warm-up, valid heater stamps and first regular tick."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from parallel.d import heat_age as age, heat_age_linked as linked, solo6, x_memory, x_pair


def inspect(image):
    ins=image.ins
    def seq(start,words):
        pc=start
        for word in words:
            op,arg=ins[pc]
            assert ' '.join((op,arg)).strip()==word,(hex(pc),op,arg,word)
            pc+=4 if op in ('lds','sts','jmp','call') else 2
        return pc

    assert list(image.code[0x1db6:0x1db9])==[13,15,12]
    seq(0x5094,['eor r1, r1','out 0x3f, r1'])
    seq(0x50be,['ldi r18, 0x17','ldi r26, 0xb0','ldi r27, 0x04','rjmp .+2',
                'st x+, r1','cpi r26, 0xdd','cpc r27, r18','brne .-8'])
    seq(0x5a04,['cli','sts 0x006e, r1','out 0x25, r1','out 0x24, r1','out 0x26, r1',
                'ldi r24, 0x40','out 0x28, r24','ldi r19, 0x07','out 0x15, r19','sts 0x006f, r1'])
    seq(0x5a34,['ldi r24, 0x01','sts 0x0080, r24','ldi r25, 0x03'])
    seq(0x5a5c,['sts 0x0071, r1'])
    assert {op for pc,(op,_) in ins.items() if 0x5a3c<=pc<0x5acc}=={'ldi','sts','out'}
    assert not any(arg.startswith(('r24,','r25,')) for pc,(op,arg) in ins.items()
                   if 0x5a3c<=pc<0x5acc and op=='ldi')
    seq(0x5acc,['out 0x25, r25','sts 0x006e, r24'])
    for addr,sites in {0x6e:{0x5a06,0x5ace,0x6162,0x6174,0x77f0,0x18308,
                           0x1d380,0x2b256,0x2b370},
                       0x6f:{0x5a18,0x6182,0x619e,0x77ec,0x2be90,0x2bffe},
                       0x7a:{0x5ac4,0x5f4a,0x5f8c,0x2b9b6},
                       0x4df:{0x5f40,0x2aac4,0x2b93c}}.items():
        assert {pc for pc,(op,arg) in ins.items() if op=='sts' and
                int(arg.split(',')[0],0)==addr}==sites
    seq(0x5ef0,['sts 0x04d4, r1','sts 0x04d5, r1','sts 0x04d7, r1','sts 0x04d6, r1'])
    seq(0x5f40,['sts 0x04df, r1','sts 0x04e0, r1','ldi r24, 0xd7',
                'sts 0x007a, r24','lds r24, 0x007a','sbrc r24, 6','rjmp .-8',
                'lds r24, 0x0078','lds r25, 0x0079','lds r30, 0x04d4'])
    seq(0x5f86,['lds r24, 0x007a','ori r24, 0x50','sts 0x007a, r24'])
    wait=['ldi r24, 0x88','ldi r25, 0x13','call 0xff46']
    seq(0x603a,wait+['cbi 0x0e, 7']+wait)
    seq(0xff46,['add r24, r24','adc r25, r25']*2+
               ['sbiw r24, 0x01','brne .-4','ret'])
    assert not any(op.startswith('br') or op in ('ret','reti','jmp','rjmp','call',
                       'cpse','sbrs','sbrc','sbis','sbic') for pc,(op,_) in ins.items()
                   if 0x5f90<=pc<0x603a)
    seq(0x6110,['in r24, 0x3f','cli','sts 0x0071, r1','sts 0x0091, r1',
                'sts 0x0090, r1','sts 0x0092, r1','sts 0x0095, r1','sts 0x0094, r1'])
    seq(0x6144,['ldi r25, 0x0f','out 0x18, r25'])
    assert seq(0x6148,['ldi r25, 0x04','sts 0x0091, r25','ldi r18, 0x01',
                       'sts 0x0897, r18','out 0x3f, r24','out 0x24, r1',
                       'ldi r24, 0x03','out 0x25, r24','lds r24, 0x006e',
                       'andi r24, 0xfd','sts 0x006e, r24','out 0x24, r1',
                       'in r18, 0x3f','cli','out 0x15, r25'])==0x616e
    own=sum(1+int(op in ('lds','sts')) for pc,(op,_) in ins.items() if 0x6148<=pc<0x616e)
    slots=sum(0x6154<pc<=0x616a for pc in ins)
    seq(0x616e,['lds r24, 0x006e','ori r24, 0x04','sts 0x006e, r24','out 0x3f, r18'])
    seq(0x6198,['lds r24, 0x006f','ori r24, 0x02','sts 0x006f, r24'])
    seq(0x6216,['sts 0x0073, r1','sts 0x0121, r1','sts 0x0120, r1','sts 0x0122, r1',
                'sts 0x0125, r1','sts 0x0124, r1','ldi r24, 0xd4','ldi r25, 0x30',
                'sts 0x0129, r25','sts 0x0128, r24','ldi r24, 0x02','out 0x1a, r24',
                'ldi r24, 0x04','sts 0x0121, r24'])
    seq(0x2b908,['lds r25, 0x04df','and r25, r25','breq .+26'])
    seq(0x2b938,['lds r24, 0x0897','sts 0x04df, r24','sts 0x04e0, r1'])
    assert {pc for pc,(op,arg) in ins.items() if op in ('call','jmp')
            and arg=='0x3516a'}=={0xe834}
    return own,slots,2*(4*(4*0x1388)-1)


def bound(own,slots,delay,carry,coarse,selection,wide,posting):
    """Time zero is the end of the TOV3 clear. Count the first effective B as 1."""
    inputs=own,slots,delay,carry,coarse,selection,wide,posting
    if (any(type(x) is not int or x<0 for x in inputs) or delay<=age.CONVERSION
            or not 0<wide<=coarse or age.GRID-64+coarse+age.CONVERSION>=2*age.GRID
            or selection>=age.GRID-64):
        raise ValueError('bad warm-up, service or B selection')
    clear=own+slots*carry
    first=clear+age.WRAP
    first64=first+63*age.GRID+age.GRID-64+coarse
    tick=first+(age.TICK-1)*age.GRID
    last=2*4*32-1
    end=first+(last-1)*age.GRID+selection+wide
    if first64>=65536*age.PHASE or tick+posting>=age.PERMIT:
        raise ValueError('initial window too long')
    return dict(conversionLead=delay,clear=clear,first=first,first64=first64,
                publishedBy=[2*(32*n)-1 for n in range(1,5)],
                allStampedBy=end,leadToTick=tick-end,tick=tick,tickPosted=tick+posting,
                firstRenewBy=age.PERMIT-tick)


def run(arduino,native,timer,prefix):
    data=solo6.load(timer)
    result=age.run(timer,prefix)['cycles']
    pairs=[]
    for path,pin in zip((arduino,native),linked.PINS,strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong X44 archive')
        with ZipFile(path) as z:
            x_pair.verify(z,linked.SHA)
            pairs.append(inspect(x_memory.Image(z)))
            if path==arduino:
                q=json.loads(z.read('task0032/irq-cpu.json'))['boards'][linked.BOARD]
                assert all(not q[i]['interruptOpenSites'] for i in ('23','25','26'))
                carry=max(q[i]['ownCpuBodyCycles']+10 for i in ('23','25','26'))
                coarse=q['22']['ownCpuBodyCycles']+10
    assert pairs[0]==pairs[1]==(19,9,159998) and (carry,coarse)==(90,1567)
    return dict(sha=data['sha'],conditional=True,releaseProof=False,runHistory=False,
                cycles=bound(*pairs[0],carry,coarse,result['selection'],data['coarse'],result['posting']))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('3006.zip 1442.zip solo6.json heat_age_linked.json')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
