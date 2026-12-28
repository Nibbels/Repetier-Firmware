"""X44 mixed blocks. Resolve three real transitions at N176 at CPU-clock resolution."""
from functools import partial
import json
import sys
from unittest.mock import patch
from solo_block_gap import Gap,GAPS,sample,group,IMAGES,addresses,run,trial

LIMITS={'balance':270,'join':285,'rate':260}


def extra(q,d):
    assert q.cy>=d['x'][-1]
    d.update(guards=[r for r in q.decisions if r[1]==176],
             rx=q.rows[25][71+161*22:71+166*22],
             pub=[r for r in q.published_rates if r[1]==176],
             byteCount=len(q.reads),cut=q.cy)


def key(d,kind):
    if kind=='balance':
        return d['locked'][23][-1]==11
    if kind=='rate':
        return d['rates'][23][1]>=4312
    return all(r[1] for r in d['rates'][:62])


def collect(src,kind):
    low=LIMITS[kind]
    data={}
    with (group.folder/'starts.jsonl').open('x') as out:
        def read(delta):
            if delta not in data:
                d=sample(src,low,shift=delta,detail=extra)
                d['shift']=delta
                out.write(json.dumps(d,separators=(',',':'))+'\n')
                out.flush()
                data[delta]=key(d,kind)
            return data[delta]
        left,right=0,80000
        assert read(left) and not read(right)
        # One bracket with differing endpoints, no monotonicity assumed.
        while right-left>1:
            mid=(left+right)//2
            if read(mid):
                left=mid
            else:
                right=mid
        print('BRACKET',kind,low,left,right,flush=True)
        for i in range(-320,320):
            read(right+i)
        print('COVERED',kind,len(data),flush=True)


class Sweep(Gap):
    item=len(GAPS)
    ran=False

    def boundary(self,pc):
        act=super().boundary(pc)
        if act and not self.test and not self.ran and len(self.sent)==166 and not self.adc.locked:
            if self.cy>=self.sent[160][1]+16000*LIMITS[kind]+16000:
                self.ran=True
                collect(self,kind)
        return act


if __name__=='__main__':
    if not __debug__ or sys.argv[-1] not in LIMITS:
        raise SystemExit('Supply FW NEW BOOT OBJDUMP original-build fresh-dir rate|balance|join')
    kind=sys.argv.pop()
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        assert group.identify(root)=='1a'
        planner,run.advance,run.guards=addresses(root)
        assert run.advance==0x312a8
        with patch.object(trial,'pauses',(),create=True):
            group.run(partial(Sweep,ms=0,planner=planner),args,root,target)
        (target/'wet.json').rename(target/'wait400.json')
