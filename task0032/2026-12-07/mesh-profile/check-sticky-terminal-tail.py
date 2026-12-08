#!/usr/bin/env python3
"""Compose the exact #2561 sticky terminal suffix from existing A73 bounds.

This is not a new global timing proof or a live loss-to-admission replay.
Pin ELF/disassembly identity and verify straight-line masked continuation.
The bound is to callee return, not an electrical cutoff measurement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile

ARCHIVE = 'c18b13440d22e22fafc09db43d4d2360cc12d196bebb57e0fbfeb7e42cbc0d74'
MERGE = 'ae79157c48bb8ccd73135821539289d34e896c81'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
CALLEES = ('Printer::revokeHeaterOutputsLocked()', 'Printer::stopTerminalMotionLocked()',
           'Printer::discardTerminalMotionLocked()')


def text_section(elf):
    assert elf[:6] == b'\x7fELF\x01\x01'
    offset = struct.unpack_from('<I',elf,32)[0]
    size,count,strings = struct.unpack_from('<HHH',elf,46)
    sections = [struct.unpack_from('<10I',elf,offset+i*size) for i in range(count)]
    sh = sections[strings]
    names = elf[sh[4]:sh[4]+sh[5]]
    sh, = [s for s in sections if names[s[0]:names.index(b'\0',s[0])] == b'.text']
    assert sh[3] == 0
    return elf[sh[4]:sh[4]+sh[5]]


def analyze(z, board, summary, a73):
    report=a73['boards'][board]
    elf=z.read(board+'/build/Repetier.ino.elf')
    digest=hashlib.sha256(elf).hexdigest()
    assert digest==summary['targets'][board]['elf_sha256']==report['hashes']['build/Repetier.ino.elf']
    dis=z.read(board+'/disassembly.txt')
    assert hashlib.sha256(dis).hexdigest()==report['hashes']['disassembly.txt']
    flash=text_section(elf)
    symbols={}
    for line in z.read(board+'/symbols.txt').decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]+) ([0-9a-f]+) [tTbB] (.+)',line)
        if m:symbols[m[3]]=(int(m[1],16),int(m[2],16))
    fn,=[n for n in symbols if n.startswith('serviceTransportFailure()')]
    start,size=symbols[fn]
    assert size==0x7e
    job,jobsize=symbols['Printer::printJob']
    assert jobsize==6
    terminal=job-0x800000+5
    ins={}
    for line in dis.decode().splitlines():
        m=re.match(r'\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)([a-z]+)\s*(.*)',line)
        if m:
            pc=int(m[1],16)
            if start<=pc<start+size:
                raw=bytes.fromhex(m[2]);assert flash[pc:pc+len(raw)]==raw
                ins[pc-start]=(m[3],tuple(v.strip() for v in m[4].split(';')[0].strip().split(',')))
    assert ins[0x2e]==('cli',('',))
    assert ins[0x30][0]=='lds' and int(ins[0x30][1][1],0)==terminal
    assert ins[0x34]==('and',('r24','r24'))
    assert ins[0x36]==('breq',('.+40',))
    assert 0x36+2+40==0x60
    assert ins[0x60]==('ldi',('r24','0x03'))
    assert ins[0x62][0]=='sts' and int(ins[0x62][1][0],0)==terminal and ins[0x62][1][1]=='r24'
    rows=report['foregroundMask']['rows']
    mask=report['foregroundMask']
    assert mask['maskedCalleesAllClosed'] and mask['unresolvedContexts']==0
    outer,=[r for r in rows if r['function']==fn+'+0x0' and r['entryI']==1]
    assert not outer['unclosedMaskedCalls'] and not outer['unknownRestores']
    counts={};endpoints={};cycles=2 # conservatively include full STS of terminal byte
    for off,name in zip((0x66,0x6a,0x6e),CALLEES):
        assert ins[off][0]=='call' and int(ins[off][1][0],0)==symbols[name][0]
        assert dict(site=fn+'+0x%x'%off,function=name+'+0x0',entryI=0) in outer['maskedCalls']
        row,=[r for r in rows if r['function']==name+'+0x0' and r['entryI']==0]
        assert row['returnI']==[0] and not row['unknownRestores'] and not row['unclosedMaskedCalls']
        bound=row['fullyMaskedAcyclicCalleeCycles']
        assert bound==row['localPlusClosedCalleeCycles'] and row['states']==row['maskedStates'] and bound>0
        counts[name]=bound
        cycles+=5+bound # 22-bit PC CALL plus callee including RET
        endpoints[name]=cycles
    assert ins[0x72]==('out',('0x3f','r28'))
    assert cycles<=outer['localPlusClosedCalleeCycles']
    return dict(elfSha256=digest, terminalStorePc=hex(start+0x62),
        maskedCalleeUpperCycles=counts, conditionalTerminalStoreToReturnUpperCycles=endpoints,
        at16MHzUpperUs={k:v/16 for k,v in endpoints.items()}, releaseProof=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);a=p.parse_args()
    with a.archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ARCHIVE
    with zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read('summary.json'));a73=json.loads(z.read('a73-linked.json'))
        assert summary['sha']==a73['merge']==MERGE and not summary['failures'] and not a73['archiveFailures']
        out={b:analyze(z,b,summary,a73) for b in BOARDS}
    print(json.dumps(dict(testedMerge=MERGE,archiveSha256=ARCHIVE,boards=out,
        scope=__doc__,limitations=['conditional on actual admitted sticky terminal store with interrupts masked',
        'A73 callee upper bounds reused; no independent recomputation of the full callee CFG',
        'loss-to-terminal admission, powered lease service, physical hardware and arbitrary-arrival timing remain open'],releaseProof=False),indent=2))

if __name__=='__main__':main()
