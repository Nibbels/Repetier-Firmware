"""Place the first received byte around Timer0 PWM and overflow on the heated 60-G1 input."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('driver','fixture','auditor','artifact','slice','private','report'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--jobs',type=int,default=2)
    args=parser.parse_args()
    # This is the qualified /64, TCNT0=0, OCR0B=64 warm start.
    sys.path.insert(0,str(args.fixture/'tools/task0032'))
    from avr_peripherals import NormalTimer
    timer=NormalTimer(8,64,0,ocr=(0,64))
    # Match/flag chronology is independently exercised in timer0_compare.py.
    pwm=timer.next_flag(4)
    wrap=timer.next_flag(1)
    assert (pwm,wrap)==(4160,16384)
    complete=616
    identity=sha(args.artifact)
    with ZipFile(args.artifact) as archive:
        summary=json.loads(archive.read('summary.json'))
        assert not summary['failures']
        board=summary['targets']['RF2000']
        image=hashlib.sha256(archive.read('RF2000/build/Repetier.ino.elf')).hexdigest()
        assert image==board['elf_sha256']
    args.private.mkdir(parents=True,exist_ok=True)
    def run(case):
        event,target,delta=case
        start=target+delta-complete
        dest=args.private/(event+'-'+str(delta))
        cmd=[sys.executable,'-B',str(args.driver),str(args.fixture),str(args.artifact)]
        flags=['--slice',str(args.slice),'--first','102255','--count','60','--carry','.03870713710784912',
               '--advance','35','--powered','--format','binary-v2','--stride','800','--offset',str(start)]
        def invoke(stem,extra):
            trace=Path(str(stem)+'.json')
            proc=subprocess.run([*cmd,str(trace),*flags,*extra],capture_output=True,text=True)
            Path(str(stem)+'.log').write_text(proc.stdout+proc.stderr)
            if not proc.returncode:
                audit=Path(str(stem)+'-audit.json')
                subprocess.run([sys.executable,'-B',str(args.auditor),str(args.driver),str(args.slice),str(trace),str(audit)],check=True)
                public=json.loads(audit.read_bytes())
                data=json.loads(trace.read_bytes())
                assert data['offsetCycles']==start and data['testedSha']==summary['sha'] and data['elfSha256']==image
                assert len(data['creditReport']['hostReceivedAckCycles'])==60 and data['rxRead']==1320
                assert data['heaterRises'] and data['thermalPasses'] and data['dmsConversions']
                assert public['requestedForwardBase']==57 and data['finalPending']==0
                return dict(event=event,delta=delta,firstByteStart=start,firstFrameComplete=start+complete,
                            rxBytes=data['rxRead'],uartReadMax=data['uartMax'],overflowAckMax=data['ovfAckMax'],
                            pwmRearmMax=data['pwmRearmMax'],signedGPIO=[data['physicalForward'],data['physicalReverse']],
                            targetMinusGpio=data['targetSignedLagRange'],ackBps=public['throughLastAckBps'],
                            thermalPasses=data['thermalPasses'],dmsConversions=data['dmsConversions'],
                            traceSha256=sha(trace),txTieOrder=extra[-1] if extra else None)
            tie=re.search(r"usart_tx\.EmptyCompletionStore: \('TX event overlaps MMIO', (\d+), (\d+)\)\s*$",proc.stderr)
            if extra or not tie:
                raise RuntimeError('see '+str(stem)+'.log: '+proc.stderr[-350:])
            return [*tie.groups()]
        row=invoke(dest,[])
        if isinstance(row,dict):
            return [row]
        cycle,value=row
        return [invoke(str(dest)+'-'+order,['--store-cycle',cycle,'--store-value',value,'--store-order',order])
                for order in ('complete-before-store','store-before-complete')]
    cases=[(event,at,delta) for event,at in [('firstPWM',pwm),('firstOverflow',wrap)] for delta in (-1,0,1)]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows=[row for part in pool.map(run,cases) for row in part]
    args.report.write_text(json.dumps(dict(source=summary['sha'],elfSha256=image,canonicalSha256=identity,
        privateInputSha256=sha(args.slice),wireStartSpacingClocks=800,creditBytes=127,rows=rows,releaseProof=False),indent=2)+'\n')

if __name__=='__main__':
    main()
