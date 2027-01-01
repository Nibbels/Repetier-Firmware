"""X44 Timer0 windows under the timer_pair and timer_short premises.

2992.zip 1436.zip avr-objdump 3000.zip CHECKOUT
  --pilot X44_DIR
  --pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip

The pilot is a local graph calculation only. See reloc_timer.md.
"""
from contextlib import contextmanager, ExitStack, nullcontext
from functools import cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import reloc_clock
import reloc_ram
import timer_after as prior
from timer_after import carry, hold, pair, short, words, rebind, BOARD, P
from timer_pair import chunks

site=reloc_clock.site
early=hold.early
phase=early.phase
sys.path.insert(0,str(Path(chunks.__file__).resolve().parent/'advance'))
import spacing


def locations(old,img):
    def plain(name):
        return re.sub(r'\.(?:lto_priv|isra|constprop|part)\.\d+','',name)

    @cache
    def pc(n):
        name,=[k for k,v in old.symbols.items() if v<=n<v+old.sizes[k]]
        key,=[k for k in img.symbols if plain(k)==plain(name)]
        assert img.sizes[key]==old.sizes[name]
        new=img.symbols[key]+n-old.symbols[name]
        assert old.code[n][:2]==img.code[new][:2],(name,hex(n),hex(new))
        return new
    return pc


def scan(img,listing,audit):
    ins,_,ranges,_=audit['verified_listing'](BOARD,listing)
    start,end=img.symbols['__ctors_end'],img.symbols['_etext']
    assert start==0x5094 and end==img.symbols['__data_load_start']
    count=sum(start<=p<end for p in ins)
    direct=sum(start<=p<end and (op in ('out','sbi','cbi') or
        op=='sts' and int(raw.split(',')[0],0)<512) for p,(_,op,raw) in ins.items())
    assert len(ranges)==13 and direct==1300
    import advance_service as advance
    paths,_=advance.linked_compare_paths(listing,ranges)
    kept,=(p['retainedTarget'] for p in paths if 'retainedTarget' in p)
    owner,=(k for k in img.symbols if k.startswith('ExtrusionOutput::startTimer('))
    assert img.sizes[owner]==0xcc and int(kept['maskEnable'],16)==img.symbols[owner]+0xc6
    assert kept['readThroughEnableUpperCycles']==9
    assert max(p['readThroughClearUpperCycles'] for p in paths)<64
    print('TEXT',end,'instructions',count,'MMIO',direct,'tables',len(ranges),flush=True)
    return end,count,tuple(sorted(ranges))


def inventory(archive,pc):
    with ZipFile(archive) as z:
        old=json.loads(z.read('overflow-readiness.json'))['boards'][BOARD]
    known={pc(int(r['address'],16)):(r['register'],r['instruction'],r['operand'])
           for r in old['directTimer0Writes']}
    assert len(known)==23
    known.update({pc(n):('OCR0A','out','r24') for n in (0xd996,0x2ee6a)})
    return known


def signature(x):
    return x.to_bytes(2,'little').hex()


def registers(pc,job):
    # The order in flash may change. Test exact sets for each register
    # class and exact local sequences, just as in solo_timer_fences.
    def check(root,file):
        with hold.ZipFile(file) as z:
            elf=z.read(P+site.ELF)
            assert sha256(elf).hexdigest()==carry.ELF
            for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','Motion.cpp','ExtrusionOutput.h'):
                head,source=z.read(P+'build/sketch/'+name).split(b'\n',1)
                assert head.startswith(b'#line 1 ') and source==(root/'Repetier'/name).read_bytes()
        code=elf[148:]
        with patch.dict(words.REGISTERS,{n:n for n in (128,129,130,132,133,136,137)}):
            stores=words.writes(code)
        timer1={p for p,(addr,_,_) in stores.items() if isinstance(addr,int)}
        assert timer1==set(map(pc,(
            0xe65a,0xe65e,0xe78e,0xe792,0xe850,0xe854,0xe90e,0xe912,
            0x359f6,0x359fa,0x359fe,0x35a02,0x35a06,0x35a10,0x35a16,
            0x36154,0x36158,0x36162,0x3616a,0x3616e)))
        masks={p for p,(addr,_,_) in stores.items() if addr=='TIMSK0'}
        assert masks==set(map(pc,(
            0xd9de,0xdaf8,0x1ec6e,0x2ee72,0x359e0,0x35aa8,0x3613c,0x3614e,0x36e82)))
        words.signatures(code)
        for start,data in (
            (0x36154,'109280001092820010926f0089e080938100'),
            (0x2edde,'2091a20a211148c0'),
            (0xe632,'8091a20a882309f461c08091a20a893009f457c0'),
            (0x3307c,'88e08093a20a'),
            (0x1169e,'87e08093a20a'),
            (0x32870,'89e08093a20a')):
            expect=bytes.fromhex(data.replace('a20a',job))
            assert code[pc(start):pc(start)+len(expect)]==expect,hex(start)
        print('REGISTERS',len(timer1),len(masks),'arm',hex(carry.ARM),flush=True)
    return check


@contextmanager
def relocation(ref,img,decoded,q,mask):
    pc=locations(ref,img)
    end,count,tables=decoded
    sram=reloc_ram.locations(img)
    owners=site.ram(img)
    def byte(name):
        raw,size=owners[name]
        assert size==1
        return raw-0x800000
    ready=byte('_ZN12_GLOBAL__N_116heaterLeaseReadyE')
    failed=byte('_ZN12_GLOBAL__N_117heaterLeaseFailedE')
    fraction=img.addr('(anonymous namespace)::remainder')
    job=signature(sram[0xaa2])
    blocks={pc(n):s.replace('8f08',signature(ready)) for n,s in words.BLOCKS.items()}
    v21=img.symbols['__vector_21']
    v23=img.symbols['__vector_23']
    states=q['17']['states']
    assert mask['closedMaskedCallees']==60 and states>247
    print('GRAPH',states,'gate',hex(pc(0xe7a0)),'foreground',mask['states'],mask['contexts'],flush=True)
    with ExitStack() as stack:
        def update(fn,*sites,extra=None):
            rebind(stack,fn,{n:pc(n) for n in sites}|(extra or {}))
        def modify(module,**values):
            stack.enter_context(patch.multiple(module,**values))

        # Observe the newly computed foreground mask (including EEPROM)
        # and the linked IRQ rows consumed by solo_timer_carry.linked.
        import advance_service as advance
        pending=advance.pending_admission_upper
        observed=set()
        def application(rows,fg):
            report=pending(rows,fg)
            select=report['pendingToSelectionUpperCycles']
            blocked=report['byInterruptedContextUpperCycles']
            assert len(blocked)==8 and max(blocked.values())==blocked['afterLowerThenReturn']==select
            own=rows['21']['ownCpuBodyCycles']+10
            arm=rows['17']['acyclicAdmissionMaskedBodyCycles']
            drain,=(r['fullyMaskedAcyclicCalleeCycles'] for r in fg['rows']
                    if r['function'].startswith('ExtrusionOutput::drain('))
            assert (select,own,arm,drain)==(3963,262,1378,323)
            rate=select+own+9
            period=42*64+rate
            extra=2*64+rate+2*period+1
            observed.add((select,rate,period,arm+extra,drain+extra))
            return report
        modify(advance,pending_admission_upper=application)
        modify(words,TABLES=tables,BLOCKS=blocks)
        rebind(stack,words.writes,{247316:end,97848:count})
        modify(hold,SWITCH=set(map(pc,hold.SWITCH)),registers=registers(pc,job))
        modify(carry,ARM=pc(carry.ARM))
        update(carry.foreground,0x359cc,0x35aa6,0x35aa8,0x36146,0x3614e,
               extra={680:mask['contexts'],107545:mask['states']})
        update(carry.timer1,0xe7a0,0xe7a4,0xe7a6,0xe7a8,
               extra={'0xe7a0':hex(pc(0xe7a0)),38254:states,38007:states-247})
        update(carry.anchors,0xd9de,0xdaf8,0x1ec6e,0x359e0,0x359f2,0x35aa6,0x35aa8,0x36122,
               0x36134,0x3613c,0x36144,0x36146,0x3614c,0x3614e,0x36152,0x36e82)
        adc={s:re.sub('0x04c[d-f]',lambda m:f'0x{sram[int(m[0],16)]:04x}',s)
             for s in ('0x04cd,','0x04cd, r1','r24, 0x04cd','0x04cf, r15','0x04ce, r14','0x04cd, r24')}
        update(carry.adc,0xe036,0xe03a,0xe03c,0xe03e,0xe040,0xe042,0xe102,0xe342,0xe346,
               0xe34a,0x35ece,extra=adc)
        update(hold.owners,0x116a0,0x116a8,0x1ec1e,0x1ec6e,0x1ec84,0x1eca0,0x246ba,
               0x2edde,0x2ede2,0x2ee76,0x3307e,0x3308c)
        update(hold.linked,0x32872)
        update(hold.run,0x32872)
        check='8091a20a8150863030f480916f008d7f80936f0024c0'
        update(early.inspect_paths,0xe608,0xe612,0xe616,0xe618,0xe61c,0xe61e,0xe656,0xe658,
               0xe65a,0xe65e,0xe662,0xe666,0xe786,0xe7a0,0x359f2,0x3615c,0x36178,0x36e7e,
               extra={check:check.replace('a20a',job)})
        modify(phase.m,SHIFT=v21-0x8688,OVERFLOW=v23)
        update(phase.lease_bound,0xd8cc,0xd8d4,0xd8fc,0xd8fe,0xd900,0xd92c,0xd92e,0xd930,
               0xd934,0xd936,0xd99e,extra={0x809:failed,'0x0809':f'0x{failed:04x}'})
        rebind(stack,phase.m.solo_pair.linked,{0xa3a:sram[0xa3a],'0x04a8':f'0x{fraction:04x}'})
        modify(spacing.irq,VECTORS={**spacing.irq.VECTORS,21:v21})
        modify(spacing,WAIT=pc(spacing.WAIT),STEP=pc(spacing.STEP),DIR=pc(spacing.DIR))
        update(spacing.prefixes,0xd96e,0xd978,0xd996,0xd99a,0xd99e,0xd9f2,0xda16,0xda4a,
               0xda4c,0xda4e,0xda50,0xda6c,0xda7e,0xda86,0xda92,0xda9c,0xdab6)
        yield pc
        assert observed=={(3963,4234,6922,19585,18530)}
        print('regular COMPA selection, response, I40, booking, drain',*observed,flush=True)


def words_and_spacing(pc,args,images):
    known=inventory(args.original,pc)
    for _,img,_ in images:
        prior.words_check(img.flash,known)
        minima,tails=spacing.prefixes(img.flash)
        assert minima==(101,175,119) and tails==(47,48,48)
        print('COMPA',minima,tails,flush=True)
    return known


def pilot(args,ref,images,audit):
    import pilot_timer
    import advance_service as advance
    root=args.checkout
    (folder,img,pins),=images
    lookup=scan(img,(folder/site.DIS).read_text(),audit)
    z,irq,q=pilot_timer.prepare(root,folder,lookup[2],args.objdump)
    # Structural counts are gates checked by foreground(), not prices.
    mask=dict(states=107656,contexts=681,closedMaskedCallees=60)
    def tool(name):
        return runpy.run_path(str(root/'tools/task0034'/(name+'.py')))
    def local_run(checkout,directory):
        assert checkout==root and directory==folder
        m,fg=carry.foreground(z,tool('contextual-stack-diagnostic'),tool('foreground-irq-masks'),irq)
        assert all(m[key]==mask[key] for key in mask)
        curves=carry.linked(z,irq,q,advance,m)
        carry.cover(fg,*curves)
    def both(*curves):
        chunks.compare(*curves)
        short.short(*curves)
    def view(path):
        assert path==folder
        return nullcontext(z)
    with relocation(ref,img,lookup,q,mask) as pc, patch.object(hold,'ZipFile',view), \
         patch.object(chunks,'ZipFile',view), patch.multiple(carry,ELF=pins['ELF'],run=local_run), \
         patch.object(hold,'compare',both):
        words_and_spacing(pc,args,images)
        audit['audit_timer0_source'](z,BOARD)
        chunks.structure(root,folder)
        hold.run(root,folder)
    print('Local pilot only, no CI validation or releaseProof')


def official(args,ref,images,audit,digest):
    rev,sa,sn=args.pair[:3]
    (arduino,img,_),(native,second,_)=images
    with ZipFile(arduino) as a,ZipFile(native) as n:
        q=json.loads(a.read('task0032/irq-cpu.json'))['boards'][BOARD]
        ready=json.loads(n.read('overflow-readiness.json'))['boards'][BOARD]
        linked=json.loads(a.read('a73-linked.json'))
        assert linked['merge']==rev and not linked['archiveFailures']
        board=linked['boards'][BOARD]
        assert board['hashes'][site.ELF]==images[0][2]['ELF']==ready['elfSha256']
        lookups=[scan(x,z.read(P+site.DIS).decode(),audit) for x,z in ((img,a),(second,n))]
        assert lookups[0]==lookups[1]
        assert board['verifiedSwitchTableRanges']==[list(t) for t in lookups[0][2]]
        end=img.symbols['__data_load_end']
        assert end==second.symbols['__data_load_end']==img.symbols['_etext']+img.addr('__data_end')-img.addr('__data_start')
        raw=[z.read(P+site.ELF)[148:148+end] for z in (a,n)]
        assert all(len(code)==end for code in raw)
        changed=sum(x!=y for x,y in zip(*raw,strict=True))
    print('PINNED PAIR',rev,'changed',changed,flush=True)
    with ExitStack() as stack:
        pc=stack.enter_context(relocation(ref,img,lookups[0],q,board['foregroundMask']))
        known=words_and_spacing(pc,args,images)
        assert {k:v for k,v in known.items() if v[0]!='OCR0A'}=={
            int(r['address'],16):(r['register'],r['instruction'],r['operand'])
            for r in ready['directTimer0Writes']}
        rebind(stack,pair.check,{prior.BEFORE:digest,530:changed,
            'NATIVE #1436':'NATIVE','ARDUINO #3000':'ARDUINO'})
        stack.enter_context(patch.multiple(pair,BUILD=rev,ARDUINO=sa,NATIVE=sn,
                                           IMAGES=[r[2] for r in images]))
        short.check(args.checkout,arduino,native)


def main():
    os.environ['GIT_OPTIONAL_LOCKS']='0'
    args,ref,images=reloc_clock.inputs(timer=True)
    tools=args.checkout/'tools'
    sys.path[:0]=[str(tools/'task0034'),str(tools/'task0032')]
    # Accept only the reviewed, pinned tool for the respective generation.
    old=args.pair and args.pair[:3]==[pair.BUILD,pair.ARDUINO,pair.NATIVE]
    digest=prior.BEFORE if old else prior.AFTER
    site.VERIFY(tools/'task0039-compare-builds.py',pair.TOOL_SHA)
    site.VERIFY(tools/'task0039-overflow-readiness.py',digest)
    audit=runpy.run_path(str(tools/'task0039-overflow-readiness.py'))
    if args.pilot:
        pilot(args,ref,images,audit)
    else:
        official(args,ref,images,audit,digest)


if __name__=='__main__':
    main()
