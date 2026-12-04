"""Verify canonical RF2000 images and every data field in six paired private traces."""
import argparse,hashlib,json,struct
from pathlib import Path
from zipfile import ZipFile

p=argparse.ArgumentParser(description=__doc__)
for name in ('attempt_archive','repaired_archive','attempt_traces','repaired_traces','out'):p.add_argument(name,type=Path)
for name in ('qualified-archive','qualified-traces','workflow-status'):
    p.add_argument('--'+name,type=Path)
a=p.parse_args()
assert len({bool(x) for x in (a.qualified_archive,a.qualified_traces,a.workflow_status)}) == 1
def sha(raw):return hashlib.sha256(raw).hexdigest()
def flash(raw):
    data={}
    base=0
    for line in raw.splitlines():
        assert line.startswith(b':')
        b=bytes.fromhex(line[1:].decode())
        assert len(b)==b[0]+5 and sum(b)%256==0
        addr=int.from_bytes(b[1:3],'big');kind=b[3];payload=b[4:-1]
        if kind==0:
            for i,v in enumerate(payload):
                key=base+addr+i
                assert key not in data
                data[key]=v
        elif kind in (2,4):base=int.from_bytes(payload,'big') << (4 if kind==2 else 16)
        else:assert kind in (1,3,5)
    assert data and min(data)==0 and len(data)==max(data)+1
    return bytes(data[i] for i in range(len(data)))
def elf_sections(raw):
    assert raw[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',raw,18)[0]==83
    origin=struct.unpack_from('<I',raw,32)[0]
    size,count,strings=struct.unpack_from('<HHH',raw,46)
    assert size>=40 and 0<=strings<count
    headers=[struct.unpack_from('<10I',raw,origin+i*size) for i in range(count)]
    _,_,_,_,off,n,*_=headers[strings]
    tbl=raw[off:off+n]
    sections={}
    for name,_,_,addr,off,n,*_ in headers:
        title=tbl[name:tbl.index(b'\0',name)].decode()
        if title in ('.text','.data'):
            assert title not in sections
            sections[title]=(addr,raw[off:off+n])
    assert set(sections)=={'.text','.data'}
    return sections
def identity(archive,expected,repaired):
    with ZipFile(archive) as z:
        m=json.loads(z.read('summary.json'));assert m['sha']==expected and (not m['failures'])==repaired
        elf=z.read('RF2000/build/Repetier.ino.elf');plain=z.read('RF2000/build/Repetier.ino.hex')
        board=m['targets']['RF2000']
        assert sha(elf)==board['elf_sha256']
        recovery=z.read('RF2000/build/Repetier.ino.with_bootloader.hex')
        eep=z.read('RF2000/build/Repetier.ino.eep')
        assert [sha(x) for x in (plain,recovery,eep)]==[board['image_sha256'][n] for n in
            ('Repetier.ino.hex','Repetier.ino.with_bootloader.hex','Repetier.ino.eep')]
        sections=elf_sections(elf)
        payload=flash(plain)
        return dict(head=expected,archiveSha256=sha(archive.read_bytes()),elfSha256=sha(elf),hexFileSha256=sha(plain),
                    recoveryHexFileSha256=sha(recovery),eepSha256=sha(eep),addressedBytes=len(payload),addressedSha256=sha(payload),sections={k:dict(address=v[0],size=len(v[1]),sha256=sha(v[1])) for k,v in sections.items()},failures=m['failures']), dict(elf=elf,hex=plain,flash=payload,recoveryHex=recovery,eep=eep,sections=sections)
original,u=identity(a.attempt_archive,'d259b0805b3c1554ae595702d1fc867f0a850eca',False)
repaired,v=identity(a.repaired_archive,'d0110003d92a298bbbdb5f8224eb3ed8267e145c',True)
# The application-build summary and the workflow conclusion are independent.
# The latter is red on both exact hosted attempts.
original.update(workflowRun=1893,workflowRunID=47421895483,workflowConclusion='failure',
                failingTest='task0032-refill-arrival.py')
repaired.update(workflowRun=1895,workflowRunID=47422999795,workflowConclusion='failure',
                failingSteps=['Actual-source queue period and direct-energy host replays',
                              'Linked production motion and transport replays on the same four images'])
same={k:u[k]==v[k] for k in u}
assert all(same[k] for k in ('hex','flash','recoveryHex','eep','sections'))
names=[f'{n}-{m}-{proto}' for n in (32,60) for m,proto in ((0,'binary-v2'),(35,'binary-v2'),(35,'ascii'))]
cases=[]
for name in sorted(names):
    path=a.attempt_traces/(name+'.json');other=a.repaired_traces/(name+'.json')
    row=json.loads(path.read_text());final=json.loads(other.read_text())
    assert row.pop('hostedWorkflowFailures')==original['failures'] and 'hostedWorkflowFailures' not in final
    for x,meta in ((row,original),(final,repaired)):
        assert x.pop('testedSha')==meta['head'] and x.pop('elfSha256')==meta['elfSha256']
    assert row==final,name
    audit=json.loads((a.repaired_traces/(name+'-audit.json')).read_text())
    assert audit['traceSha256']==sha(other.read_bytes())
    cases.append(dict(attemptTraceSha256=sha(path.read_bytes()),allMeasuredTraceFieldsIdentical=True,final=audit))
report = dict(schema=1,releaseProof=False,originalFailedAttempt=original,repaired=repaired,
              byteEquality=same,cases=cases)
if a.qualified_archive:
    qualified,w = identity(a.qualified_archive,'8856e0c0a04dd9232a4519c90f4b56cef8be0269',True)
    status = json.loads(a.workflow_status.read_text())
    for item,identity_row,number,run_id,verdict in zip(status,(original,repaired,qualified),
            (1893,1895,1903),(47421895483,47422999795,47427714812),('failure','failure','success'),strict=True):
        assert item['repository'] == 'Nibbels/Repetier-Firmware' and item['name'] == 'RFx000 firmware'
        assert item['number'] == number and item['id'] == run_id and item['head'] == identity_row['head']
        assert item['status'] == 'completed' and item['conclusion'] == verdict
    qualified.update(workflowRun=1903,workflowRunID=47427714812,workflowConclusion='success')
    equality={k:v[k]==w[k] for k in v}
    assert all(equality[k] for k in ('hex','flash','recoveryHex','eep','sections'))
    for name, case in zip(sorted(names),cases,strict=True):
        prev = json.loads((a.repaired_traces/(name+'.json')).read_text())
        rawfile = a.qualified_traces/(name+'.json')
        curr = json.loads(rawfile.read_text())
        for sample,build in ((prev,repaired),(curr,qualified)):
            assert sample.pop('testedSha')==build['head'] and sample.pop('elfSha256')==build['elfSha256']
        assert prev==curr, name
        audit=json.loads((a.qualified_traces/(name+'-audit.json')).read_text())
        assert audit['traceSha256']==sha(rawfile.read_bytes())
        case['qualified']=audit
    report.update(qualified=qualified,repairedToQualifiedByteEquality=equality)
a.out.write_text(json.dumps(report,indent=2)+'\n')
