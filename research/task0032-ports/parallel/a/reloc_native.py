"""X44 native start, SRAM, stack and heater evidence. See reloc_native.md.

CHECKOUT ARDUINO NATIVE AVR_BIN [--pair COMMIT SHA_A SHA_N SHA_TOOLS SHA_REPORT]
[--strict REPORT REVIEWED_TASK0034] [--counterlinks]
[--reset CHECKOUT_35798809 ZIP_2992 ZIP_1436 ZIP_3000 [--histories]]
"""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import native_heater as heater
import native_layout
import reloc_coreless as flash
from reloc_coreless import BOARD, ROOT, PREFIX, core, digest, file_digest, provenance


def stack_check(inputs,tools,ref,fg,code,ins,labels,symbols,vectors):
    import linked_stack
    import linked_structure as structure
    listing=inputs.read(PREFIX+'disassembly.txt').decode()
    startup=runpy.run_path(str(tools/'startup-stack.py'))
    crt=startup['verify'](BOARD,code,listing,symbols,fg)
    expected=ref['crt'].copy()
    if int(expected['constructor'],16)>=0x20000:
        # Legacy constructor slots can use distinct, checked trampolines.
        assert int(crt['constructorEntry'],16) in core.STUBS
        expected['constructorEntry']=crt['constructorEntry']
    assert crt==expected and structure.startup(BOARD,ref)
    ref_stack=ref['conservativeStack']
    assert linked_stack.accepted(BOARD,ref,vectors)
    static=linked_stack.allocated(inputs.read(ROOT+'Repetier.ino.elf'),symbols)
    trace={}
    raw=fg.inventory(inputs,BOARD,True,trace=trace)
    assert not raw['errors'] and not raw['weakGuardDiagnostics']
    guards=linked_stack.check_guards(BOARD,ins,labels,symbols,trace,ref,fg.target)
    assert guards==ref_stack['guardSites']==6
    frame=fg.inventory(inputs,BOARD,True,split_lcd_row_tail=True)
    total,states=linked_stack.foreground(frame)
    irq=vectors[17]['stackBytesIncludingPc']+max(
        row['stackBytesIncludingPc'] for v,row in vectors.items() if v!=17)
    assert (total,states)==(ref_stack['foregroundBytes'],ref_stack['contextStates'])
    assert (static,irq)==(ref_stack['staticBytes'],ref_stack['interruptBytes'])
    assert 8192-static-total-irq==ref_stack['remainingBytes']
    print('NATIVE START',crt['constructorEntry'],crt['constructor'],crt['constructorInstructions'],
          'static',static,'states',states,'foreground',total,'irq',irq,
          'free',ref_stack['remainingBytes'],flush=True)


def consistent(archived,report):
    # The earlier archive may contain only diagnostic ownership, not the
    # reviewed result. Compare all shared observations without rewriting it.
    assert report['merge']==archived['merge']
    assert report['archiveFailures']==archived['archiveFailures']==[]
    assert report['reviewedOwners'] is archived['reviewedOwners'] is False
    assert set(report['boards'])==set(archived['boards'])==provenance.BOARDS
    for board,old in archived['boards'].items():
        fresh=report['boards'][board]
        for k,v in old.items():
            if k=='reviewedImageOwnership' and not archived['releaseProof']:
                continue
            if k=='foregroundMask':
                assert all(fresh[k][field]==value for field,value in v.items())
            else:
                assert fresh[k]==v,(board,k)


def review(archive,pins,tools,tool_pin,report_pin,strict):
    rev,canonical,_=pins
    files=list(tools.glob('*.py'))
    assert len(files)==45 and flash.aggregate(files)==tool_pin
    raw=archive.read('a73-linked.json') if strict is None else strict.read_bytes()
    assert digest(raw)==report_pin
    report=json.loads(raw)
    archived=json.loads(archive.read('a73-linked.json'))
    assert report['merge']==rev
    if strict is not None:
        assert report['archiveSha256']==canonical
    consistent(archived,report)
    gate=report['p0SoftwareGate']
    assert report['releaseProof'] is gate['releaseProof'] is True
    assert gate['physicalAcceptance'] is False and gate['task0036StillMandatory'] is True
    assert gate['negativeMutationCases']==(417 if pins==provenance.BASE else 470)
    sys.path.insert(0,str(tools))
    verifier=runpy.run_path(str(tools/'p0-release-gate.py'))
    actual=verifier['qualify'](archive,report)
    assert actual=={k:v for k,v in gate.items() if k!='negativeMutationCases'}
    assert len(actual['sharedChecks'])==4 and all(actual['sharedChecks'].values())
    assert set(actual['boardChecks'])==provenance.BOARDS
    assert all(len(check)==11 and all(v is True for v in check.values())
               for check in actual['boardChecks'].values())
    ref=report['boards'][BOARD]
    import linked_structure
    assert bool(getattr(linked_structure,'CROSSING',{}))==(pins!=provenance.BASE)
    if pins!=provenance.BASE:
        assert linked_structure.crossing(BOARD,ref)
    syms=archive.read(PREFIX+'symbols.txt')
    listing=archive.read(PREFIX+'disassembly.txt').split(b'\n',2)[2]
    assert digest(syms+b'\0'+listing)==linked_structure.listing_digest(BOARD,ref)
    assert all(digest(archive.read(PREFIX+k))==v for k,v in ref['hashes'].items())
    print('REFERENCE',rev,'archivedP0',archived['releaseProof'],'review',
          'external strict' if strict else 'embedded','48 checks',gate['negativeMutationCases'],flush=True)
    return ref


def resets(args,pins):
    old,base,original,reference=args.reset
    assert file_digest(reference)==provenance.BASE[1]
    helper='reset_pair.py' if pins==provenance.BASE else 'reloc_reset.py'
    command=[sys.executable,'-B',Path(flash.__file__).with_name(helper),old,base,original,args.tools/'avr-objdump']
    if pins!=provenance.BASE:
        command.append(reference)
    command+=['--pair',*pins,args.arduino,args.native]
    if not args.histories:
        command.append('--reset-only')
    subprocess.run(command,check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    def path(arg):
        return Path(arg).resolve()
    for name in ('tree','arduino','native','tools'):
        parser.add_argument(name,type=path)
    parser.add_argument('--pair',nargs=5,metavar=('COMMIT','SHA_A','SHA_N','SHA_TOOLS','SHA_REPORT'))
    parser.add_argument('--strict',nargs=2,type=path,metavar=('REPORT','REVIEWED_TASK0034'))
    parser.add_argument('--counterlinks',action='store_true')
    parser.add_argument('--reset',nargs=4,type=path,metavar=('BASE','ZIP2992','ZIP1436','ZIP3000'))
    parser.add_argument('--histories',action='store_true')
    args=parser.parse_args()
    if not __debug__ or args.histories and not args.reset or args.strict and not args.pair:
        parser.error('Require active assertions and the matching evidence inputs')
    if args.pair:
        pins=tuple(args.pair[:3])
        tool_pin,report_pin=args.pair[3:]
        assert pins!=provenance.BASE and pins!=flash.ADS
        q=flash.LAYERS
    else:
        pins=provenance.BASE
        tool_pin,report_pin=heater.TOOLS,heater.REPORT
        q=flash.BASE
    rev,sa,sn=pins
    assert sa!=sn and (file_digest(args.arduino),file_digest(args.native))==(sa,sn)
    provenance.checkout(args.tree,rev)
    strict,tools=args.strict or (None,args.tree/'tools/task0034')
    # A separately reviewed tool tree must never change the archive's
    # source/tool requirements. For an embedded review both pins coincide.
    expected=tool_pin if args.pair and not strict else flash.CURRENT
    with patch.object(flash,'CURRENT',expected):
        _,scripts,decode=flash.source(args.tree,q)
    with ZipFile(args.arduino) as a,ZipFile(args.native) as n,flash.bind(q), \
         patch.dict(core.PAIRS,{(sa,sn):(rev,scripts)}):
        canonical,native,members=core.audit(args.tree,args.tools,a,n,pair=(sa,sn))
        flash.members_check(members)
        accepted=flash.reports(a,n,pins,q)
        assert accepted or strict is not None
        assert a.read(PREFIX+'symbols.txt')==n.read(PREFIX+'symbols.txt')
        ref=review(a,pins,tools,tool_pin,report_pin,strict)
        flash.layout_check(a,args.arduino,args.tools,q,decode,canonical,(rev,sa))
        flash.layout_check(n,args.native,args.tools,q,decode,native,(rev,sn))
        assert tuple(core.compare(canonical,native))==q.common
        native_layout.verify_pair(a,n,rev,sa,ref['conservativeStack'],q is flash.LAYERS)
        if args.counterlinks:
            flash.links(a,n,q,args.tools,members,canonical,native)
        heater.compare(heater.Native(args.tree,a,n),tools,ref,rev=rev,stack_check=stack_check)
    if args.reset:
        resets(args,pins)
    print('X44_NATIVE',rev,'archivedP0',accepted,'strictReplay',bool(strict),
          'reset',bool(args.reset),'histories',args.histories,'releaseProof=False')


if __name__=='__main__':
    main()
