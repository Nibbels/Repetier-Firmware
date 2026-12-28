"""X44 mixed blocks. Fill more of the queue before the third gap, same 256 moves."""
from functools import partial
from unittest.mock import patch
import json
from solo_block_serial import Blocks,Combined,snapshot,run,group,IMAGES,addresses,trial

# Only the first two extra waits change. The two later waits stay at 150 ms.
WAITS={'full':(0,0),'last':(150,0),'early':(0,150),'middle':(75,75),'near':(150,100)}


def intervals(original,key):
    result=list(original)
    assert [i for i,t in enumerate(result) if t==2440000]==[33,97,161,225]
    for i,ms in zip((33,97),WAITS[key],strict=True):
        result[i]=40000+16000*ms
    return result


class Supply(Blocks):
    def send(self):
        if self.idx==2:
            assert self.feed==5880 and not self.sent and self.before_e is None and not self.irq
            for key in WAITS:
                other=snapshot(self)
                other.intervals=intervals(self.intervals,key)
                Combined.send(other)
                try:
                    other.run(other.pc,90000000)
                except group.solo_route.cold_boot.Done:
                    record=other.record(other.ee)
                    record['supply']=key
                    (group.folder/(key+'.json')).write_text(json.dumps(record,separators=(',',':'))+'\n')
                else:
                    raise AssertionError(('unfinished',key))
        Combined.send(self)


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in ('1a','half')
        planner,run.advance,run.guards=addresses(root)
        assert run.advance==0x312a8
        with patch.object(trial,'pauses',(),create=True):
            group.run(partial(Supply,ms=0,planner=planner),args,root,target)
        (target/'wet.json').rename(target/'f5880.json')
