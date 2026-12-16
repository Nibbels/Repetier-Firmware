#!/usr/bin/env python3
"""Check direct writes to the A73 register set in the *linked* 2929 images.

No assumptions about indirect MMIO are discharged here. The terminal checks
refer to the reset arm only, from its CLI, not fault detection or queue stop.
Register ordering is by address, not a purported execution trace.
"""
from bisect import bisect_right
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from stack_2929 import ARCHIVE, BOARDS, CRT, FG, SHA
from system_register_sites import register_site

# No suffix means STS. Include all reviewed writes, not just mask enables.
EXPECTED = {
    'synchronizeHeaterSamples': 'TIFR3/out',
    '__vector_21': 'TIMSK3 OCR0A/out TIFR0/out TIMSK0 TIMSK0',
    'failHeaterLease': 'TIMSK3',
    'revokeHeaterLocked': 'TIMSK3',
    '__vector_22': 'OCR0B/out ADCSRA',
    'HAL::setHeaterDuty': 'OCR3CH OCR3CL OCR3AH OCR3AL TIFR3/out TIMSK3 OCR3BH OCR3BL',
    '__vector_17': 'TIMSK1 TIMSK1',
    'tryThermalWatchdogFeed': 'OCR5AH OCR5AL',
    '__vector_26': 'UCSR0B',
    'UsbSerial::tryWriteSpan': 'UCSR0B',
    'UsbSerial::write': 'UCSR0B',
    'TwiTransfer::cancel': 'TWCR TWCR',
    'TwiTransfer::service': 'TWCR TWCR TWCR',
    'TwiTransfer::startWire': 'TWCR',
    'ExtrusionOutput::resetClock': 'TIMSK0',
    'Commands::emergencyStop': 'TCCR3B',
    'ExtrusionOutput::startTimer': 'TIFR0/out OCR0A/out TIFR0/out TIMSK0',
    'main': (
        'TIMSK0 TCCR0B/out TCCR0A/out TCNT0/out OCR0B/out TIFR0/out TIMSK1 TIFR1/out '
        'TIMSK2 TIFR2/out TIMSK3 TCCR3B TCCR3A TCCR3C TCNT3H TCNT3L TIFR3/out TCCR3A '
        'TCCR3B TIMSK4 TIFR4/out TIMSK5 TCCR5B TCCR5A TCCR5C TCNT5H TCNT5L TIFR5/out '
        'TCCR5A TCCR5B ADCSRA UCSR0B TCCR0B/out TIMSK0 TWCR ADCSRA ADCSRA TIMSK3 '
        'TCCR3B TCCR3A TCCR3C TCNT3H TCNT3L OCR3CH OCR3CL OCR3BH OCR3BL OCR3AH OCR3AL '
        'TIFR3/out TCCR3B TCCR0A/out TCCR0B/out TIMSK0 TCCR0A/out TIFR0/out TIMSK0 '
        'TIMSK1 TIMSK1 TIMSK5 TCCR5B TCCR5A TCCR5C TCNT5H TCNT5L OCR5AH OCR5AL '
        'TIFR5/out TCCR5B WDTCSR WDTCSR'),
    'cutMachineOutputsForReset': 'TIMSK1 TIMSK0',
    'eeprom_read_byte': 'EECR/sbi',
    'eeprom_update_r18': 'EECR/sbi EECR/out EECR/sbi EECR/sbi',
}
TIMES = dict(zip(BOARDS, [(29,66,79,83),(31,67,82,108),(31,67,82,108),(24,56,69,95)]))


def short(name):
    return name.replace('(anonymous namespace)::', '').split('(')[0]


def check(board, ins, labels, writes, fg):
    keys = sorted(labels)
    def name(pc):
        assert pc >= keys[0]
        return short(labels[keys[bisect_right(keys, pc)-1]])
    def args(pc):
        return ins[pc][2].split(';')[0].strip()
    def reg(pc):
        return args(pc).split(', ')[1]
    direct = set()
    for pc, (_,op,raw) in ins.items():
        if op in ('out','sts','sbi','cbi'):
            site = register_site(pc,op,raw)
            if site and site[1] != 'SREG':
                direct.add(site)
    assert len(writes)==115 and writes < direct and len(direct)==117
    early = sorted(int(a,16) for a,r,op in direct-writes if r=='WDTCSR' and op=='sts')
    w, x = early
    assert x==w+4 and ins[w-4][1]=='wdr' and ins[w-2][1]=='ldi'
    assert args(w-2)=='r24, 0x18' and reg(w)=='r24' and reg(x)=='r1'
    main = next(pc for pc,nm in labels.items() if nm=='main')
    assert x<main
    cli=main if board=='RF1000' else main+18
    if main!=cli:
        assert [ins[i][1] for i in range(main,cli,2)]=='push push rcall rcall rcall push push in in'.split()
        assert all(args(i)=='.+0' for i in range(main+4,main+10,2))
    assert ins[cli][1]=='cli'
    grouped = defaultdict(list)
    masks = {}
    for a,r,op in sorted(writes, key=lambda a:int(a[0],16)):
        pc = int(a,16)
        n = name(pc)
        grouped[n].append(r if op=='sts' else r+'/'+op)
        if r.startswith('TIMSK') and n=='main' and r not in masks:
            masks[r]=pc
        if r in ('TIMSK2','TIMSK4','TIMSK5') or (r=='TIMSK3' and n in
                ('main','failHeaterLease','__vector_21')) or n=='Commands::emergencyStop':
            assert reg(pc)=='r1'
    assert {k:' '.join(v) for k,v in grouped.items()}==EXPECTED
    assert list(masks)==['TIMSK'+str(i) for i in range(6)]
    assert all(reg(i)=='r1' for i in masks.values())
    # Straight-line prefix. r1 is the ABI zero register.
    assert all(ins[p][1] in ('sts','ldi','sbi','cbi','out') for p in ins if cli<p<=max(masks.values()))
    proof=fg['terminalHeaterOffProof']
    head=proof['requiredPrefix']
    assert [ins[i][1] for i in head]=='cli lds subi cpi brcs sts call sts call lds cpse'.split()
    assert name(head[0])=='Commands::emergencyStop'
    assert head[6]==proof['cutCall'] and head[8]==proof['machineCutCall']
    assert int(args(head[6]),16)==proof['leaf'] and name(proof['leaf'])=='failHeaterLease'
    assert int(args(head[8]),16)==proof['machineLeaf'] and name(proof['machineLeaf'])=='cutMachineOutputsForReset'
    assert args(head[7])=='0x0091, r1' and head[6]+4==head[7]==head[8]-4
    loop,restart=proof['loop'],proof['restart']
    assert ins[loop][1]=='rjmp' and args(loop)=='.-2' and ins[restart][1]=='eicall'
    ctx=fg['terminalHeaterOffContexts']
    assert sorted((short(y['function']),y['entryI']) for y in ctx)==[
        ('Commands::emergencyStop',0),('Commands::emergencyStop',1),('UIDisplay::executeAction',1)]
    assert all(y['sites']==[hex(loop),hex(restart)] for y in ctx)
    costs=tuple(proof['entryToAll'+suffix+'Cycles'] for suffix in
                ('Low','StepsLow','EnablesLow','OutputsSet'))
    assert costs==TIMES[board], costs
    return costs


def run(path):
    assert sha256(path.read_bytes()).hexdigest()==ARCHIVE
    with ZipFile(path) as z:
        a=json.loads(z.read('a73-linked.json'))
        assert a['merge']==SHA and not a['archiveFailures']
        for board in BOARDS:
            r=a['boards'][board]
            fg=r['foregroundMask']
            writes={tuple(site) for entry in [fg,*r['interrupts'].values()]
                    for site in entry['explicitSystemRegisterSites']
                    if site[2] in ('sts','out','sbi','cbi') and site[1]!='SREG'}
            code=CRT['elf_text'](z.read(board+'/build/Repetier.ino.elf'))
            ins,_,labels=FG.decode_linked(z.read(board+'/disassembly.txt').decode(),board,code)
            costs=check(board,ins,labels,writes,fg)
            broken=deepcopy(fg)
            broken['terminalHeaterOffContexts'].pop()
            q=next(x for x in writes if x[1]=='TIMSK4')
            pc=int(q[0],16)
            size,op,raw=ins[pc]
            bad={**ins,pc:(size,op,raw.replace(', r1',', r2'))}
            for data,sites,report in ((ins,writes,broken),(bad,writes,fg),(ins,writes-{q},fg)):
                try:
                    check(board,data,labels,sites,report)
                except AssertionError:
                    continue
                raise RuntimeError('negative control accepted')
            print(board,'115 direct + 2 early, 3 terminal contexts, CLI/reset arm',costs,'3 controls rejected')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    run(Path(sys.argv[1]))
