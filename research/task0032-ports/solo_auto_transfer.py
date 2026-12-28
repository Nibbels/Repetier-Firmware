"""X44 #2995 to the reviewed M115 date builds. Static RX table only.

Read the two original Arduino ZIPs. No changes to prior pins, programs
or recorded runs. A positive result still requires a verified reference
table, its tools and the same execution assumptions.
"""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

import solo_auto_build as builds
import solo_auto_date as stamp
import solo_irq_preserve as irq
import solo_native_stack as fg

BOARD = builds.BOARD
require = builds.require
# Published archive, tested revision, SHA of the transient pre-report
# ZIP recorded by CI. The latter is not a member of the published ZIP.
PINS = {
    2995: ('c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61',
           '1b16d0320fe91624862b47eaf07987b5c74c0f00',
           'a7ac241faf0c3d88750327ad3a6cfffbdd6c12eeff3d7ed42d94edcb90627fc2'),
    2999: ('89a9f33fd0f6ddb6fd2af646b6d9e241b2c0cdb64abf734c56a715b786f4c53c',
           '0cc14d0c98ac39f9cb485eed60b928e80371f322',
           'e74bfbae541502e0562f11a14876927974263828d35c9e3a3d13558cf95a1e28'),
    3000: ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
           'c48c392c0f0d8cd2fa074e57079126c48d5ed70c',
           '7d84f532b5f81b5b4bb1f396b27cb8286c45fc3e18bf8c50198af820cfbba917'),
}
TEXT, END, DIGIT = 0x1164, 0x1220, 0x1191
A73 = ('crt','verifiedSwitchTableRanges','foreground','interrupts','foregroundMask',
       'sourceOwnershipFingerprint')
EEPROM = {0x3bc02:0x9af8,0x3bc14:0x9af8,0x3bc1e:0xba1f,0x3bc26:0x9afa,0x3bc28:0x9af9}


def admission(row,pins):
    """#3000 adds the charged EEPROM inventory to A73. Check it separately."""
    mask = row['foregroundMask']
    sites = [int(pc,16) for pc,reg,op in mask['explicitSystemRegisterSites']
             if reg=='EECR' and op in ('out','sbi','cbi','sts')]
    require(sorted(sites)==sorted(EEPROM),'EECR writes')
    if pins!=PINS[3000]:
        require('eepromAdmission' not in mask,'unexpected admission record')
        return
    peak = max(v['localPlusClosedCalleeCycles'] for v in mask['rows'])
    require(peak==mask['largestClosedLocalCycles']==994 and
            mask['maxInFlightInstructionCycles']==5 and
            mask['continuousForegroundHeaterResponseCycles']==peak+5, 'nominal mask')
    expected = dict(sites=list(map(hex,sorted(sites))),extraPerVisit=4,
                    largestClosedLocalCycles=peak,maxInFlightInstructionCycles=6,
                    continuousForegroundHeaterResponseCycles=peak+6)
    lease = row['checkedLeaseResponse']
    require(lease['eeprom']==expected and lease['releaseProof'] is False and
            builds.fingerprint(lease)=='f64fcb03c696c498452325b8c8241f36d5c2cf92310379390ce248c27d39dd44',
            'checked lease response')
    require(mask.pop('eepromAdmission')==expected,'charged EEPROM mask')


def combined(ihex, binary, flash):
    """Check both combined images, including the absent gap before boot."""
    require(len(binary)==0x3fd1e and binary.startswith(flash), 'combined binary')
    require(set(binary[len(flash):0x3e000])=={255}, 'boot gap')
    base = pos = 0
    lines = ihex.splitlines()
    require(lines[-1]==b':00000001FF', 'combined EOF')
    gaps = []
    for line in lines[:-1]:
        raw = bytes.fromhex(line[1:].decode('ascii'))
        require(line.startswith(b':') and len(raw)==raw[0]+5 and sum(raw)%256==0,
                'combined checksum')
        addr,kind,body = int.from_bytes(raw[1:3],'big'),raw[3],raw[4:-1]
        if kind==4:
            require(addr==0 and len(body)==2,'combined base')
            base = int.from_bytes(body,'big') << 16
            continue
        p = base+addr
        if p!=pos:
            gaps.append((pos,p))
        require(kind==0 and body and binary[p:p+len(body)]==body,'combined data')
        pos = p+len(body)
    require(pos==len(binary) and gaps==[(len(flash),0x3e000)],'combined layout')
    return builds.digest(binary[len(flash):])


def project(documents, pins, hashes):
    """Remove only checked identifiers. Preserve all X44 timing values."""
    _,revision,temporary = pins
    docs = deepcopy(documents)
    summary = docs['summary']
    target = summary['targets']
    require(summary.pop('sha')==revision, 'summary revision')
    images = target.pop('image_sha256')
    require(set(images)=={'Repetier.ino.'+ext for ext in
            ('eep','hex','with_bootloader.bin','with_bootloader.hex')}, 'image set')
    expected = {'build/'+name:value for name,value in images.items()}
    elf = expected['build/Repetier.ino.elf'] = target.pop('elf_sha256')
    expected['build/firmware.map'] = target.pop('map_sha256')
    for name in builds.REPORTS:
        doc = docs[name]
        if name in ('irq-cpu','advance-service'):
            require(doc.pop('testedMerge')==revision and doc.pop('sha256')==temporary,
                    name+' input')
        else:
            require(doc.pop('candidate_sha')==revision,name+' revision')
    transport = docs['linked-transport']['boards']
    expected['disassembly.txt'] = transport.pop('disassembly_sha256')
    require(hashes==expected, 'published file hashes')
    require(transport.pop('elf_sha256')==elf, 'UART ELF')
    require(docs['irq-cpu']['boards']['17']['conditionalOwnCpuBudget'].pop('elfSha256')==elf,
            'IRQ ELF')
    require(docs['advance-service']['boards'].pop('elfSha256')==elf,'Advance ELF')
    a73 = docs['a73']
    require(a73['merge']==revision and a73['archiveSha256']==temporary and
            not a73['archiveFailures'] and a73['boards']['hashes']==hashes, 'A73 identity')
    admission(a73['boards'],pins)
    # The A73 inputs below corroborate the CFG. No P0 decision or
    # reviewedImageOwnership record is imported into a different build.
    docs['a73'] = {key:a73['boards'][key] for key in A73}
    require(docs['a73']['verifiedSwitchTableRanges']==list(map(list,fg.flash.TABLES)),
            'switch ranges')
    docs['eep'] = images['Repetier.ino.eep']
    return builds.fingerprint(docs)


def evidence(path, build, pins):
    require((build.info['archiveSha256'],build.info['sha'])==pins[:2], 'unreviewed CI archive')
    with ZipFile(path) as z:
        def read(name):
            return z.read(BOARD+'/'+name)
        docs = {}
        for name in ('summary','a73',*builds.REPORTS):
            member = 'summary.json' if name=='summary' else (
                'a73-linked.json' if name=='a73' else 'task0032/'+name+'.json')
            doc = docs[name] = json.loads(z.read(member))
            key = 'targets' if name=='summary' else 'boards'
            doc[key] = doc[key][BOARD]
        hashes = {k:builds.digest(read(k)) for k in docs['a73']['boards']['hashes']}
        require(hashes['build/Repetier.ino.elf']==build.parts['elf'] and
                hashes['build/Repetier.ino.hex']==build.parts['hex'], 'image identity')
        require(stamp.evidence(z,BOARD)==(build.elf,build.symbols,build.listing),'ELF and listing')
        boot = combined(read('build/Repetier.ino.with_bootloader.hex'),
                        read('build/Repetier.ino.with_bootloader.bin'),build.flash)
        sources = {p.removeprefix(builds.SKETCH):z.read(p)
                   for p in z.namelist() if builds.is_source(p)}
        hits = sorted((name,line.strip()) for name,src in sources.items() for line in src.splitlines()
                      if re.search(rb'\btFirmware\b',line))
        require(len(sources)==200 and len(hits)==3 and hits[0][0]=='Communication.cpp' and
                hits[0][1].startswith(b'FSTRINGVALUE(Com::tFirmware,') and
                hits[1:]==[('Communication.h',b'FSTRINGVAR(tFirmware)'),
                           ('GCodeSystem.cpp',b'Com::printFLN(Com::tFirmware);')] and
                b'case 115: return reportFirmware();' in sources['GCodeCommands.cpp'],
                'M115 source uses')
    return project(docs,pins,hashes),boot,docs,hashes


def lpm(code,pc):
    x = irq.word(code,pc)
    return x in (0x95c8,0x95d8) or x & 0xfe0c == 0x9004


def interrupt_reads(code,sites,rev):
    """Cover every IRQ flash read, even for an arbitrary low index byte."""
    def straight(p,raw):
        data = bytes.fromhex(raw)
        require(code[p:p+len(data)]==data,'IRQ lookup')
        require(all(rev[q]=={q-2} for q in range(p+2,p+len(data),2)),'lookup entry')
    # ZH=0, optionally double Z, subtract a fixed 16-bit constant.
    straight(0xd32e,'f0e0 ee0f ff1f eb54 f74e 2591 3591 8491')
    straight(0xe114,'f0e0 e95c f54e e491')
    straight(0x2ca62,'f0e0 ee0f ff1f e958 f14d 6591 7591 2491')
    # Four ways to 2cae0. Z is an unsigned byte, byte+128, or a signed
    # byte (MOV/ADD/SBC) plus 320 or 384. Other instructions change r19.
    straight(0x2cad6,'f0e0 382f 3795 3327 3795')
    straight(0x2cb3a,'f0e0 e058 ff4f 382f 3295 330f 307e cbcf')
    straight(0x2cb68,'0e2e 000c ff0b e05c fe4f 382f 330f 330f 330f b2cf')
    straight(0x2cb94,'0e2e 000c ff0b e058 fe4f 382f 330f 330f 9dcf')
    require(rev[0x2cae0]=={0x2cade,0x2cb48,0x2cb7a,0x2cba4},'period entries')
    straight(0x2cae0,'ee0f ff1f e75c ff4c 6591 7591 2491')
    allowed = {0xe11a} | {p+i for p in (0xd338,0x2ca6c,0x2cae8) for i in (0,2,4)}
    require({p for p in sites if lpm(code,p)}==allowed, 'IRQ LPM set')
    addresses = set()
    for x in range(256):
        signed = x if x<128 else x-256
        addresses.add((x-0xe5c9) & 65535)
        for low,sub in ((x,0xe74b),(x,0xd189),(x,0xcfc7),(x+128,0xcfc7),
                        (signed+320,0xcfc7),(signed+384,0xcfc7)):
            addresses.update((2*low-sub+j)&65535 for j in range(3))
    require(min(addresses)>=END and max(addresses)<0x5092,'IRQ read overlaps literal')
    return len(allowed)


def payload(code):
    """Check that the identified M115 use branches only on the terminator."""
    require(len(code)==247316 and code[TEXT:END].count(0)==1 and code[END-1]==0,
            'M115 termination')
    # Dispatch loads 1164 into r25:r24. printFLN calls printF, which
    # loads through Z, increments Y, tests zero and calls UsbSerial::write.
    for p,raw in (
            (0xc84c,'84e6 91e1 0e94af40'),(0x815e,'0e94e036 0c941c3d'),
            (0x6dc0,'cf93 df93 ec01 fe01 8491 2196 8823 19f0 0f942d50 f8cf df91 cf91 0895'),
            # The input r24 is stored to the TX ring at 2a09c. The full
            # and failed paths test independent flags, indices and timeout.
            (0x2a05a,'90912305 9111 35c0 90916a06 9f5f 9f73 20916b06 9213 10c0 '
                     '20e0 30e1 40916b06 9413 0ac0 0fb6 07fe 03c0 2150 3109 b1f7 '
                     '81e0 80932305 0895 e0916a06 f0e0 e65d f94f 8083 90936a06 '
                     '20912405 30912505 2f5f 3f4f 30932505 20932405 8091c100 '
                     '85fd 07c0 20916b06 9217 19f0 8062 8093c100 0895'),
            # UDRE consumes the payload with LD, STS UDR0. Subsequent
            # tests reload lossFlags_ into r25 before testing that register.
            (0x29f32,'e82f f0e0 e65d f94f 9081 9093c600 8f5f 8f73 80936b06 90912906 97ff')):
        raw = bytes.fromhex(raw)
        require(code[p:p+len(raw)]==raw,'M115 instruction at '+hex(p))


def graphs(build):
    require(build.offset==148 and build.text_size==247316 and
            len(build.flash)==247996, 'X44 layout')
    names = [(int(m[1],16),int(m[2],16),m[3]) for m in re.finditer(
             rb'^([a-f0-9]+) ([a-f0-9]+) [tT] (.+)$',build.symbols,re.M)]
    require([(p,n,s) for p,n,s in names if p<END and TEXT<p+n]==[(TEXT,188,b'Com::tFirmware')],
            'overlapping literal')
    code = build.flash[:build.text_size]
    payload(code)
    tables,edges,reverse,calls = fg.graph(code)
    require(len(edges)==89940 and len(calls)==4678 and len(tables)==13,'foreground graph')
    require(all(p in edges and irq.word(code,p)==x for p,x in EEPROM.items()),'EECR instructions')
    require(reverse[0xc84e]=={0xc84c} and reverse[0xc850]=={0xc84e} and
            calls[0xc850]==0x815e and calls[0x815e]==0x6dc0 and calls[0x6dd0]==0x2a05a,
            'M115 call chain')
    sites,rev = set(),defaultdict(set)
    for v in irq.VECTORS:
        g = {}
        sites.update(irq.audit(code,v,edges=g)[1])
        for (p,*_),children in g.items():
            for child in children:
                rev[child[0]].add(p)
    require(len(sites)==8670,'IRQ graph')
    # This includes the second word of a four-byte instruction.
    require(all(p+irq.width(irq.word(code,p))<=TEXT or p>=END for p in sites | edges.keys()),
            'executable data')
    loads = interrupt_reads(code,sites,rev)
    # Ordinary foreground LPM values remain abstract. The indirect jumps
    # are resolved from the separate tables by fg.graph, not from strings.
    stats = dict(foregroundPcs=len(edges),irqPcs=len(sites),irqFlashLoads=loads,
                 switchTables=len(tables),foregroundFlashLoads=sum(lpm(code,p) for p in edges))
    return stats,(tables,edges,calls,dict(rev))


def controls(a,b,docs,hashes,pins,identity,reverse):
    stamp.controls(a,b)
    count = 5
    def reject(check,*args):
        try:
            check(*args)
        except (AssertionError,ValueError):
            return
        raise RuntimeError('transfer negative control accepted')
    for p in (0x6dcc,0x2a09c,0x29f3c,0xc84c):
        code = bytearray(b[0][148:247464])
        code[p] ^= 1
        reject(payload,code)
        count += 1
    # Alter one address-forming instruction per lookup, and insert a
    # fifth incoming edge bypassing the four proven period prefixes.
    code = b[0][148:247464]
    sites = set(reverse)
    interrupt_reads(code,sites,reverse)
    for p in (0xe118,0xd336,0x2ca6a,0x2cb6c):
        trial = bytearray(code)
        trial[p] ^= 1
        reject(interrupt_reads,trial,sites,reverse)
        count += 1
    reject(interrupt_reads,code,sites,reverse | {0x2cae0:reverse[0x2cae0] | {0x2cb44}})
    count += 1
    # Mutations inside the already inspected projection, so no archive
    # pin can mask an omitted timing value or ignored report identity.
    for path in (('summary','targets','map_sha256'),('a73','archiveSha256'),
                 ('linked-transport','boards','disassembly_sha256'),
                 ('advance-service','sha256'),('compare-tail','candidate_sha'),
                 ('irq-cpu','boards','17','conditionalOwnCpuBudget','elfSha256')):
        trial = deepcopy(docs)
        node = trial
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = '0'*len(node[path[-1]])
        reject(project,trial,pins,hashes)
        count += 1
    for name,key in (('compare-tail','max_cycles'),('linked-transport','rx_max_cycles'),
                     ('advance-service','ownInvocationUpperCycles')):
        trial = deepcopy(docs)
        trial[name]['boards'][key] += 1
        require(project(trial,pins,hashes)!=identity,'timing mutation')
        count += 1
    if pins==PINS[3000]:
        for field in ('sites','extraPerVisit','lease'):
            trial = deepcopy(docs)
            row = trial['a73']['boards']
            mask = row['foregroundMask']['eepromAdmission']
            if field=='sites':
                mask['sites'].pop()
            elif field=='lease':
                row['checkedLeaseResponse']['eeprom']['maxInFlightInstructionCycles'] -= 1
            else:
                mask[field] = 0
            reject(project,trial,pins,hashes)
            count += 1
    return count


def review(reference_zip,candidate_zip):
    """Only for the firmware-date case. All other cases stay unapproved."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    result = dict(board=BOARD,staticRx=False,runHistory=False,releaseProof=False)
    try:
        left,right = map(builds.inspect,(reference_zip,candidate_zip))
        require(left.info['archiveSha256']==PINS[2995][0],'expected Arduino #2995')
        by_archive = {row[0]:n for n,row in PINS.items() if n!=2995}
        n = by_archive.get(right.info['archiveSha256'])
        require(n is not None, 'unreviewed date archive')
        require(left.parts.keys()==right.parts.keys() and
                {k for k in left.parts if left.parts[k]!=right.parts[k]}==
                {'summary','elf','hex','listing','irq-cpu','linked-transport','advance-service'},
                'unexpected input difference')
        a,b = [(image.elf,image.symbols,image.listing) for image in (left,right)]
        when = stamp.date_only(a,b)
        dates = builds.date_change(left,right)
        require(dates==dict(symbol='Com::tFirmware',before='Dec 27 2026',after='Dec 28 2026',
                            flashOffsets=[hex(DIGIT)]) and dates['after']==when,
                'unexpected firmware date')
        require(builds.classify(left,right)['counts']=={'same':731},'code labels')
        prior,tail,*_ = evidence(reference_zip,left,PINS[2995])
        identity,boot,docs,hashes = evidence(candidate_zip,right,PINS[n])
        require(prior==identity and boot==tail,'X44 timing reports or combined images')
        earlier,old = graphs(left)
        stats,new = graphs(right)
        require(earlier==stats and old==new,'control-flow difference')
        tests = controls(a,b,docs,hashes,PINS[n],identity,new[-1])
    except (ValueError,AssertionError,KeyError,IndexError,TypeError,BadZipFile) as exc:
        return result | dict(reason=str(exc) or 'date or linked graph check failed')
    return result | dict(staticRx=True,reference=2995,candidate=n,firmwareDate=dates,
                         referenceArchive=left.info['archiveSha256'],
                         candidateArchive=right.info['archiveSha256'],
                         projectionSha256=identity,graphs=stats,controls=tests)


if __name__=='__main__':
    if len(sys.argv)<3:
        raise SystemExit('Use python3 -B solo_auto_transfer.py 2995.zip 2999.zip [3000.zip]')
    reference,*candidates = map(Path,sys.argv[1:])
    reports = [review(reference,path) for path in candidates]
    print(json.dumps(reports,indent=2))
    if not all(report['staticRx'] for report in reports):
        raise SystemExit(1)
