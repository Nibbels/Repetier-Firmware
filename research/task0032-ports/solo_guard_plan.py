"""Run from boot through an E-major XY G1 on local four.
pypy3 -B solo_guard_plan.py FW2992 ZIP2992 BOOT OBJDUMP four new-output-dir
"""
from unittest.mock import patch
import json
import solo_guard_run as guard
from solo_endpoint_print import Print

group = guard.replay.group


class Plan(Print):
    def __init__(self,*args,case,**kw):
        super().__init__(*args,**kw)
        self.batches[2] = (b'G1 Z0.3 F300\nM400\nG1 E0.714 F400\nM400\n'
                           b'G1 X35.006 Y0.006 E0.725 F400\nM400\nM114\nM104 S0\n')
        self.next_disp[2] = 15
        self.slots = []
        self.visits = []

    def boundary(self,pc):
        action = super().boundary(pc)
        if action or len(self.commands)<12:
            return action
        if pc==0x30ca2:
            q = self.pair(28)
            self.slots.append((self.cy,q,self.get(q+2),self.get(q+3),
                               [self.get(q+4+i*4,4) for i in range(4)],
                               self.get(q+60,4),self.get(0x488),self.get(0x7da,4),
                               self.get(0x7de,4),self.get(0x46a,4,True),self.get(0x46e,4,True)))
        if pc in (0x30d86,0x30f3e,0x36d6c):
            self.visits.append((self.cy,pc,self.get(0x7de,4),self.get(0xa35,2,True)))
        return action

    def record(self,bank):
        data = super().record(bank)
        data.update(slots=self.slots,visits=self.visits)
        return data


def check(data):
    assert len(data['commands'])==15 and data['tx'].count('ok 0\r\n')==15
    assert not data['adcLost'] and 'T:190.0 /210' in data['tx']
    assert bytes(v for ready,read,v in data['reads'])==''.join(line for _,line in data['sender']).encode()
    assert data['checkpoints'][11][2:6]==[5333,0,379,200]
    assert data['checkpoints'][13][2:6]==[5334,1,379,204] and data['finalE']==204
    assert data['slots']==[[tick,0x11f9,3,0xbf,[1,1,0,3],3-i,1,139810,remainder,-5,-5]
                           for i,(tick,remainder) in enumerate(((131012014,8388600),
                                                             (131248479,139802),
                                                             (131720417,279612)))]
    assert data['visits']==[[131012099,0x30d86,8388600,0],[131012317,0x30f3e,8528410,1],
                            [131248564,0x30d86,139802,0],[131720502,0x30d86,279612,0]]
    first,second,third = (row[0] for row in data['slots'])
    assert [(axis,second<t<third) for t,axis,sign,rise,pc,n in data['pulses'] if t>=first and rise]==[
        (0,True),(1,True)]
    print('G1_PLAN',data['slots'][0],'extra',data['visits'][1],'netE=4 releaseProof=False')


if __name__=='__main__':
    args,root,target = group.inputs()
    with patch.dict(group.HEX,{'four':guard.IMAGES['four'][0]}):
        assert group.identify(root)=='four'
        group.run(Plan,args,root,target)
    check(json.loads((target/'wet.json').read_text()))
