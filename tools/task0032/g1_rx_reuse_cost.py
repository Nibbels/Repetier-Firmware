"""Static count from updateAdvanceSteps return through the instruction
before queuedRate is stored. One healthy XY-plateau path in each image.
With different prior and current rates, count only up to the target brake
check. With a scale change after a matching plateau, count only up to the
scale store. Endpoints are exclusive. No interrupts or elided calls.
"""
import hashlib
import re
from pathlib import Path
COST={'call':5,'ret':5,'push':2,'pop':2,'rjmp':2,'lds':2,'ldd':2,'mul':2}
if not __debug__:
    raise RuntimeError("Assertions required")

# Bind the static paths to the exact reviewed instruction listings.
LISTINGS = {
    "build-txtrial": {
        "RF1000": "252516c7cc3b11fcba07576e3be89013ece73f87cdff6424ad94c304b9f0fd7a",
        "RF2000": "aad298cbd545c486a7e76269cf1ce92e026962caaea20d41e76c7dda5afc4b29",
        "RF2000-X44": "66fe5707609dc6e3781ce8297c16023bf0b74a51cfbcf2b8ea8a236fea957126",
        "RF2000v2": "8871df998bcab17a4a7f37f9b1850d63f0193633042ec4191ce366c510a4444a"
    },
    "build-reuse": {
        "RF1000": "91a27d839e6b64aedd9c2ac7a4ad668fba85f8471b3c616b7849d2be0f2a237e",
        "RF2000": "38907d156ccf9e73f0e6c4dd8a0892471323e435fbbf679b575655404703d124",
        "RF2000-X44": "e1cc90984da451d7b17da191212f68d81c76c27a3812cedcab2870949ce6f940",
        "RF2000v2": "38b601e5635fa12ad30a61724811db33de223c0087bff2f541050f607a8b4d16"
    }
}

for build, boards in LISTINGS.items():
 for board, digest in boards.items():
    f = Path(build)/board/"disassembly.txt"
    assert hashlib.sha256(f.read_bytes()).hexdigest() == digest
    dump=f.read_text()
    table={m[2]:int(m[1],16) for m in re.finditer(r'^([0-9a-f]+) <(.*)>:$',dump,re.M)}
    def symbol(label):
        pc,=[v for n,v in table.items() if n.startswith(label)]
        return pc
    code={int(m[1],16):(len(bytes.fromhex(m[2])),m[3],m[4]) for m in re.finditer(
          r'^ *([0-9a-f]+):\t((?:[0-9a-f]{2} )+) *\t([.a-z][a-z0-9.]*)\b(.*)$',dump,re.M)}
    def measure(inside,miss=None):
        old=build=='build-txtrial'
        p=symbol('long StepExecutor::performMove<(unsigned char)1>')
        a=symbol('StepExecutor::armQueuedEnergy(')
        stop=symbol('PrintJob::stopBraking() const')
        decisions={stop+12:False,stop+20:False}
        q=p+(0x32 if f.parent.name=='RF1000' else 0)
        if f.parent.name=='RF1000':p+=8
        if old:
            start=p+0x7b2;end=p+0x7c0
            decisions.update({p+0x7b6:True,a+0x2e:True,a+0x5c:False,a+0x72:False,
                a+0x11c:False,a+0x132:True,a+0x13a:True,a+0x156:not inside,a+0x1b2:True})
            if inside:decisions[a+0x180]=True
        else:
            start=p+0x7b2;end=p+0x7c8
            decisions.update({p+0x7b6:False,q+0xaf2:True,q+0xb02:True,q+0xb26:not inside,
                q+0xb58:True,q+0xb70:True,q+0xb9c:True})
            if inside:decisions[q+0xb50]=True
        assert 'updateAdvanceSteps' in code[start-4][2] and 'queuedRate' in code[end][2]
        if miss=='scale':
            end=a+(0x76 if old else 0x74)
            decisions={p+0x7b6:old,a+0x2e:True,a+0x5c:False,a+0x72:old}
            if not old:
                decisions.update({q+0xaf2:True,q+0xb02:True,q+0xb26:not inside,q+0xb58:True,q+0xb70:False})
                if inside:decisions[q+0xb50]=True
            assert 'queuedCadenceScale' in code[end][2]
        if miss=='rate':
            end=a+(0xae if old else 0xac)
            decisions={p+0x7b6:old,a+0x2e:True,a+0x5c:False,a+0x72:not old}
            if old: decisions.update({a+0x11c:False,a+0x132:False})
            else: decisions[q+0xaf2]=False
            assert 'queuedBrakeRequested' in code[end][2]
        pc=start;cycles=0;returns=[];reads=0;calls=[]
        while pc!=end:
            assert cycles<500
            width,op,arg=code[pc];n=pc+width
            if 'stepIntervalTicks' in arg: reads+=1
            if op in ('rjmp','call') or op.startswith('br'):
                dst=int(re.search(r';\s*0x([0-9a-f]+)',arg)[1],16)
                if op=='call':
                    returns.append(n);calls.append(arg.split('<')[1].split('(')[0].split('>')[0])
                if op.startswith('br'):
                    taken=decisions.pop(pc)
                    cycles+=1+int(taken);pc=dst if taken else n;continue
                n=dst
            elif op=='ret':n=returns.pop()
            elif op=='cpse':
                assert code[n][1]=='rjmp'
                cycles+=1;n+=2
            else:
                assert op in COST or op in ('movw','cp','cpc','subi','ldi','cpi','add','adc','eor'),(hex(pc),op)
            cycles+=COST.get(op,1);pc=n
        if miss:
            assert len(returns)==1 and not reads and not decisions and calls==['StepExecutor::armQueuedEnergy']
            return cycles
        assert not returns and reads==4 and not decisions
        assert calls==(['StepExecutor::armQueuedEnergy'] if old else [])+['queuedBrakeRequested','PrintJob::stopBraking','__umulhisi3']
        return cycles
    measured = (measure(False), measure(True), measure(True,'rate'),
                measure(False,'scale'), measure(True,'scale'))
    assert measured == ((245,266,92,71,71) if build == 'build-txtrial' else (160,181,81,127,148))
    print(build, board, 'outside inside missRate missScaleOutside missScaleInside', *measured)
