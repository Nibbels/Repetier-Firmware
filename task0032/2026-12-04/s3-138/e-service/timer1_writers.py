"""Inventory explicit Timer1 clock/phase writers and check the run-time main loop."""
import argparse
import bisect
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

REGS = {0x36:'TIFR1', 0x43:'GTCCR', 0x61:'CLKPR', 0x64:'PRR0', 0x65:'PRR1', 0x6f:'TIMSK1',
        0x80:'TCCR1A', 0x81:'TCCR1B', 0x82:'TCCR1C', 0x84:'TCNT1L', 0x85:'TCNT1H',
        0x88:'OCR1AL', 0x89:'OCR1AH'}


def audit(root,archive):
    sys.path[:0]=[str(root/'tools/avr-motion-diagnostics'),str(root/'tools/task0032')]
    from foreground_fixture import main_successors
    from linked_motion import Image
    with ZipFile(archive) as z:
        meta=json.loads(z.read('summary.json'))
        a73=json.loads(z.read('a73-linked.json'))
        assert a73['merge']==meta['sha'] and not a73['archiveFailures']
        for board, row in a73['boards'].items():
            assert hashlib.sha256(z.read(board+'/disassembly.txt')).hexdigest()==row['hashes']['disassembly.txt']
    result={}
    for board in meta['targets']:
        img=Image(archive,board)
        main=img.symbols['main']
        end=main+img.sizes['main']
        starts=[pc for pc,(size,op,args,comment) in img.code.items()
                if main<=pc<end and op=='call' and '<serviceTransportFailure()' in comment]
        head=min(starts)
        work=[head];reached=set()
        while work:
            pc=work.pop()
            if pc in reached: continue
            assert main<=pc<end, 'ordinary main control left its loop'
            reached.add(pc)
            work.extend(main_successors(img.code,pc))
        owners=sorted(img.labels)
        visible=[]
        tables=a73['boards'][board]['verifiedSwitchTableRanges']
        table_words=0
        for pc,(_,op,args,_) in img.code.items():
            if op not in ('sts','out','sbi','cbi'): continue
            addr=int(args[0],0)+(0 if op=='sts' else 32)
            if addr not in REGS: continue
            if any(a<=pc<b for a,b in tables):
                table_words+=1
                continue
            owner=img.labels[owners[bisect.bisect_right(owners,pc)-1]]
            assert owner in ('main','__vector_17'),(board,hex(pc),owner)
            if owner=='main':
                assert pc not in reached
            else:
                assert REGS[addr] in ('TIMSK1','OCR1AL','OCR1AH')
            visible.append([hex(pc), REGS[addr], op, owner])
        timer=[r for r in visible if r[3]=='__vector_17']
        assert sum(r[1]=='OCR1AL' for r in timer)==sum(r[1]=='OCR1AH' for r in timer)==4
        assert any(r[1]=='TIMSK1' for r in timer)
        cold=[r[1] for r in visible if r[3]=='main']
        assert {'TCNT1L','TCNT1H','TIFR1','TCCR1A','TCCR1B','TCCR1C'}<=set(cold)
        result[board]=dict(mainLoopHead=hex(head),mainLoopInstructions=len(reached),verifiedTableWordsExcluded=table_words,explicitStores=visible)
    return dict(sha=meta['sha'],registers=list(REGS.values()),boards=result,indirectAddressOwnershipClosed=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','archive','output'):parser.add_argument(name,type=Path)
    a=parser.parse_args()
    a.output.write_text(json.dumps(audit(a.root,a.archive),indent=2)+'\n')
