"""X44 E timing on the Native link. CHECKOUT_22defc36 ARDUINO_2997_ZIP NATIVE_1433_ZIP."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from subprocess import check_output
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_irq_preserve as raw
import solo_native_stack as stack
import solo_e_age as age

BOARD = raw.BOARD
PREFIX = BOARD+'/'
SKETCH = PREFIX+'build/sketch/'


def plain(obj):
    return json.loads(json.dumps(obj))


class Native:
    """The native archive contains build products, no copied sketch sources."""
    def __init__(self,root,arduino,native):
        self.z = native
        self.src = {}
        for file in (root/'Repetier').iterdir():
            if file.suffix not in ('.h','.cpp','.ino'):
                continue
            name = SKETCH+file.name
            data = file.read_bytes()
            # Arduino's .ino.cpp is just a generated header and comments.
            ino = file.name=='Repetier.ino'
            wrapper = arduino.read(name+('.cpp' if ino else ''))
            if ino:
                head,wrapper = wrapper.split(b'\n',1)
                assert head==b'#include <Arduino.h>'
            marker,body = wrapper.split(b'\n',1)
            assert marker.startswith(b'#line 1 ') and body==data+(b'\n' if ino else b'') and name not in native.namelist()
            self.src[name] = data
        assert len(self.src)==200
        assert all(name in self.src or name==SKETCH+'Repetier.ino.cpp'
                   for name in arduino.namelist() if name.startswith(SKETCH)
                   and name.endswith(('.cpp','.h','.ino')))

    def read(self,name):
        return self.src[name] if name in self.src else self.z.read(name)

    def namelist(self):
        return self.z.namelist()+list(self.src)


def linked(a,n):
    assert stack.flash.compare(a,n)==[421,1,108]
    # Normalize only the dispatch/trampoline edges. Compare every reachable
    # foreground transfer and every IRQ transfer with its return context.
    assert stack.normalized(a,*stack.graph(a))==stack.normalized(n,*stack.graph(n))
    pcs = set()
    for v in raw.VECTORS:
        x,y = {},{}
        assert raw.audit(a,v,edges=x)==raw.audit(n,v,edges=y)
        assert x==y
        pcs.update(p for p,_ in x)
        print('NATIVE_IRQ',v,len(x),sum(map(len,x.values())))
    assert len(pcs)==8670
    for p in pcs:
        size=raw.width(raw.word(a,p))
        assert a[p:p+size]==n[p:p+size]
    print('NATIVE_LINK',len(pcs),'identical IRQ instructions')


def inspect(root,a,z,code,tools):
    import advance_service as service
    import linked_response
    import linked_ownership as owner_check
    def tool(name):
        return runpy.run_path(str(root/'tools/task0034'/(name+'.py')))
    irq,masks=tool('irq-mask-cfg'),tool('foreground-irq-masks')
    fg,_,switches,_=tools
    def ref(name):
        return json.loads(a.read(name+'.json'))['boards'][BOARD]
    canonical=ref('a73-linked')
    gate=ref('task0032/irq-cpu')['17']['pendingAdvanceGate']
    comp=ref('task0032/advance-service')
    dump = z.read(PREFIX+'disassembly.txt').decode()
    symbols = z.read(PREFIX+'symbols.txt').decode()
    ins,tables,labels=fg.decode_linked(dump,BOARD,flash=code)
    guards=switches.prove_tables(ins,tables,labels,fg.target)
    assert len(guards['tables'])==13
    assert plain(stack.flash.TABLES)==canonical['verifiedSwitchTableRanges']
    owner=plain(service.review_elapsed_arrival_source(z,SKETCH))
    for report in (owner,comp['elapsedArrivalSourceReview']):
        report['directSourceAssignments'].sort()
    assert owner==comp['elapsedArrivalSourceReview']
    paths,lower=service.linked_compare_paths(dump,stack.flash.TABLES)
    assert plain(paths)==comp['linkedComparePaths'] and lower==comp['minimumOwnBodyCycles']==97
    assert max(r['readThroughClearUpperCycles'] for r in paths)==47
    kept,=[r['retainedTarget'] for r in paths if 'retainedTarget' in r]
    assert kept['oldDistanceTicks']==[0,1] and kept['readThroughEnableUpperCycles']==9

    # Observe the real Native Timer1 graph without changing any edge.
    found=[]
    def track(g,entry,listing):
        result=irq['timer1_exclusion'](g,entry,listing)
        pending=irq['pending_advance_gate'](z,PREFIX,g,entry,listing)
        assert len(g)==38254 and plain(pending)==gate
        cuts=[]
        original=age.density.minimum
        def collect(*args):
            cuts.append(age.split(*args))
            return original(*args)
        with patch.object(age.density,'minimum',collect):
            age.density.linked(g,entry,listing,irq)
        assert cuts==[(986,[(0x2d450,437,595),(0x2d4f0,506,606)]),
                      (1040,[(0x2d450,437,649),(0x2d4f0,506,660)])]
        print('NATIVE_SLOTS',len(g),cuts)
        found.append(pending)
        return result
    with patch.dict(irq['inventory'].__globals__,timer1_exclusion=track):
        vectors=irq['inventory'](z,BOARD,constant_pwm=True)
    assert plain(vectors)==canonical['interrupts']
    pending,=found
    mask=masks['inventory'](z,BOARD,fg,irq,price_eeprom=True)
    assert plain(mask)==canonical['foregroundMask']
    assert (mask['contexts'],mask['states'])==(680,107545)
    linked_response.timers(code,symbols,ins,tables,fg.target,mask,vectors)
    writes=linked_response.direct_writes(mask,vectors)
    entries=linked_response.transfer_entries(ins,tables,fg.target)
    mmio=owner_check.direct(BOARD,code,ins,dict(foregroundMask=mask),vectors)
    ptr=owner_check.indirect(BOARD,code,ins,labels)
    owner_check.pending_steps(code,ins,symbols,entries,ptr)
    assert (len(writes),len(mmio),len(ptr))==(115,1300,4778)
    print('NATIVE_FOREGROUND',mask['contexts'],mask['states'],len(writes),linked_response.digest(writes))
    vectors[17]['pendingAdvanceGate']=pending
    rows=plain(vectors)
    assert service.pending_admission_upper(rows,mask)==comp['pendingAdmission']
    assert mask['continuousForegroundHeaterResponseCycles']==999
    allowance=dict(mask,continuousForegroundHeaterResponseCycles=1002)
    admission=service.pending_admission_upper(rows,allowance)
    select=admission['pendingToSelectionUpperCycles']
    arm=rows['17']['acyclicAdmissionMaskedBodyCycles']
    own=rows['21']['ownCpuBodyCycles']+10
    drain,=[r['fullyMaskedAcyclicCalleeCycles'] for r in mask['rows']
            if r['function'].startswith('ExtrusionOutput::drain(')]
    assert (select,own,arm,drain)==(3963,262,1378,323)
    R=select+own+kept['readThroughEnableUpperCycles']
    B=38*64+R
    F=arm+2*64+R+2*(42*64+R)+1
    assert (R,B,F,F-arm+drain)==(4234,6666,19585,18530)
    # Only private copies of the admitted inputs are changed here.
    def reject(check):
        try:
            check()
        except AssertionError:
            return
        raise AssertionError('timing control unexpectedly accepted')
    def modified(pc):
        return code[:pc]+bytes([code[pc]^1])+code[pc+1:]
    high,low=[pc for pc,role in ptr.items() if role=='pendingSteps']
    assert low==high+2
    reject(lambda:owner_check.pending_steps(modified(high),ins,symbols,entries,ptr))
    reject(lambda:owner_check.pending_steps(modified(low),ins,symbols,entries,ptr))
    start,_=linked_response.symbol(symbols,r'ExtrusionOutput::startTimer\(.*')
    reject(lambda:linked_response.timers(modified(start+196),symbols,ins,tables,fg.target,mask,vectors))
    reject(lambda:service.pending_admission_upper(rows,dict(mask,changedReturnIContexts=1)))
    print('NATIVE_CONTROLS',4)
    for n,m in ((7,0),(7,11),(13,1)):
        age.service(n,m,649+986+(n-2)*1040+437,B,F)
    print('NATIVE_RESPONSE',R,B,F,F-(42*64+R),F+B,F+2*B,'releaseProof=False')


def run(root,arduino,native):
    assert check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==raw.REV
    assert not check_output(['git','status','--porcelain','--','tools','Repetier'],cwd=root)
    sys.path[:0]=[str(root/'tools/task0032'),str(root/'research/task0044-lookahead')]
    tools=stack.models(root)
    assert sha256(Path(age.edge_floor.__file__).read_bytes()).hexdigest()==(
        '84ff31260477fa4d7951bf80dd65b72523a6e7adb8960dc76fbe83266e01e828')
    a,n=[raw.image(p,pins) for p,pins in zip((arduino,native),raw.PINS,strict=True)]
    linked(a,n)
    with ZipFile(arduino) as left, ZipFile(native) as right:
        inspect(root,left,Native(root,left,right),n,tools)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
