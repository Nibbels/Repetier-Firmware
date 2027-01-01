"""Non-CI inputs for reloc_timer.py. Only for the independently pinned pilot."""
from hashlib import sha256
import inspect
import json
import runpy
import re
from subprocess import check_output
from timer_pair import BOARD, P, SKETCH, verify

IRQ='dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56'


class Pilot:
    def __init__(self,root,directory,objdump):
        self.data={}
        for name in ('disassembly.txt','symbols.txt','build/Repetier.ino.elf'):
            self.data[P+name]=(directory/name).read_bytes()
        listing=check_output([objdump,'-h','-d','-S','-C','-z','-I',root/'Repetier',
                              directory/'build/Repetier.ino.elf'])
        machine=re.compile(rb'^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$',re.M)
        assert machine.findall(listing)==machine.findall(self.data[P+'disassembly.txt'])
        self.data[P+'disassembly.txt']=listing
        for f in (directory/'build/sketch').iterdir():
            if f.suffix not in ('.h','.cpp','.ino'):
                continue
            body=f.read_bytes()
            source=root/'Repetier'/f.name
            if f.name=='Repetier.ino.cpp':
                source=source.with_suffix('')
                lines=body.split(b'\n',2)
                assert lines[0]==b'#include <Arduino.h>' and lines[1].startswith(b'#line 1 ')
                assert lines[2]==source.read_bytes()+b'\n'
                self.data[SKETCH+f.name]=body
                continue
            assert source.is_file()
            if body!=source.read_bytes():
                first,rest=body.split(b'\n',1)
                assert first.startswith(b'#line 1 ') and rest==source.read_bytes(),f
            self.data[SKETCH+f.name]=body
        assert P+'verification.json' not in self.data

    def namelist(self):
        return list(self.data)

    def read(self,name):
        return self.data[name]


def pilot_graph(root):
    # Reuse the complete diagnostic on the local input without manufacturing
    # a verification.json or treating the old verification as a new decision.
    path=root/'tools/task0034/irq-mask-cfg.py'
    verify(path,IRQ)
    irq=runpy.run_path(str(path))
    source=inspect.getsource(irq['inventory'])
    test='    assert json.loads(z.read(p + "verification.json"))["status"] == "verified"'
    assert source.count(test)==1
    irq.update(Pilot=Pilot)
    exec(source.replace(test,'    assert type(z) is Pilot'),irq)
    return dict(irq)


def prepare(root,directory,ranges,objdump):
    from pwm_sample_state import timer3_prerequisite
    import advance_service as advance
    z=Pilot(root,directory,objdump)
    irq=pilot_graph(root)
    paths,shortest=advance.linked_compare_paths(z.read(P+'disassembly.txt').decode(),ranges)
    assert len(paths)==4
    sample=dict(elfSha256=sha256(z.read(P+'build/Repetier.ino.elf')).hexdigest(),
                linkedComparePaths=paths,minimumOwnBodyCycles=shortest,
                flagToNextUnchangedEqualityCycles=(256-1)*advance.PRESCALE,
                elapsedArrivalSourceReview=advance.review_elapsed_arrival_source(z,SKETCH))
    z.data['task0032/advance-service.json']=json.dumps({'boards':{BOARD:sample}}).encode()
    q=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    prereq=timer3_prerequisite(q[22])
    assert prereq['passed'] and prereq['unrestrictedBodyCycles']==1557
    print('PILOT paths',len(paths),'floor',shortest,'gate',q[17]['pendingAdvanceGate']['gateEntry'],
          'graph',q[17]['states'],'B',prereq['unrestrictedBodyCycles'],flush=True)
    state=irq['inventory'](z,BOARD,True,True,True,pwm_sample_state=True)[22]['sampleStateDiagnostic']
    costs=[state[k]['edgeCostBodyCycles'] for k in ('originalGraph','sampleCoherentFullGraph')]
    print('PILOT sample costs',costs,flush=True)
    assert costs==[1122,1098]
    return z,irq,json.loads(json.dumps(q))
