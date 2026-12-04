"""Check the actual linked post-OCR flag sampling paths on the workload image."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile


def check(path):
    with ZipFile(path) as z:
        meta=json.loads(z.read('summary.json'))
        report=json.loads(z.read('task0032/compare-tail.json'))
        assert report['candidate_sha']==meta['sha']
        rows={}
        for board,b in report['boards'].items():
            dis=z.read(board+'/disassembly.txt')
            meta_a73=json.loads(z.read('a73-linked.json'))['boards'][board]
            assert hashlib.sha256(dis).hexdigest()==meta_a73['hashes']['disassembly.txt']
            instructions={}
            for line in dis.decode().splitlines():
                match=re.match(r'^\s*([a-f0-9]+):\s+((?:[a-f0-9]{2} )+)\s*\t(\w+)\s*(.*?)\s*(?:;\s*(.*))?$',line)
                if match:
                    pc,bs,op,operands,note=match.groups()
                    instructions[int(pc,16)]=(len(bs.split()),op,operands,note or '')
            output=[]
            for row in b['paths']:
                commit=int(row['commit'],16)
                width,op,args,_=instructions[commit]
                assert (width,op)==(4,'sts') and args.startswith('0x0088,')
                pc=commit+width
                # The phase-clock observer tests OCF1A, branches or sets its
                # own one-byte SRAM latch, then both arms reach the *distinct*
                # wait-accounting test. No intervening I/O write can clear OCF.
                assert instructions[pc][1:3]==('sbis','0x16, 1')
                jump=pc+instructions[pc][0]
                assert instructions[jump][1]=='rjmp'
                target=int(re.search(r'0x([0-9a-f]+)',instructions[jump][3])[1],16)
                true_pc=jump+instructions[jump][0]
                assert instructions[true_pc][1]=='ldi'
                store=true_pc+instructions[true_pc][0]
                assert instructions[store][1]=='sts'
                assert int(instructions[store][2].split(',')[0],16)>=0x200
                assert store+instructions[store][0]==target
                assert instructions[target][1:3] in (('sbis','0x16, 1'),('sbic','0x16, 1'))
                # Shortest route is a one-cycle non-skipping SBIS + two-cycle RJMP.
                output.append(dict(ocr1aLowCommit=hex(commit),phaseObserver=hex(pc),waitFlagRead=hex(target),
                                   minimumCompletedInterveningCycles=3))
            assert len(output)==2 and [t for _,t in b['fixed']]==[3000,61000]
            rows[board]=output
        return dict(testedSha=meta['sha'],linkedSamples=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(check(a.archive),indent=2)+'\n')
