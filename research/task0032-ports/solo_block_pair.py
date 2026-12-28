"""Follow six adjacent sender clocks on #2995 to the end of the V2 job."""
from functools import partial
import json
from unittest.mock import patch
from solo_block_gap import Gap,GAPS,resume,group,IMAGES,addresses,run,trial
from solo_block_phase import LIMITS

LEFT={'rate':69600,'balance':43368,'join':40861}


def ticks(kind,side):
    return LIMITS[kind]*16000+LEFT[kind]+side


class Finish(Gap):
    item=len(GAPS)
    ran=False

    def boundary(self,pc):
        act=super().boundary(pc)
        if act and not self.ran and len(self.sent)==166 and not self.adc.locked:
            if self.cy>=self.sent[160][1]+16000*260+16000:
                self.ran=True
                for kind in LEFT:
                    for side in (0,1):
                        delay=ticks(kind,side)
                        copy=resume(self,delay)
                        copy.test=False
                        try:
                            copy.run(copy.pc,30000000)
                        except group.solo_route.cold_boot.Done:
                            data=copy.record(copy.ee)
                            (group.folder/f'{kind}{side}.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
                            print('COMPLETE',kind,side,delay,copy.nete,flush=True)
                        else:
                            raise AssertionError(('incomplete',kind,side))
        return act


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        assert group.identify(root)=='1a'
        planner,run.advance,run.guards=addresses(root)
        assert run.advance==0x312a8
        with patch.object(trial,'pauses',(),create=True):
            group.run(partial(Finish,ms=0,planner=planner),args,root,target)
        (target/'wet.json').rename(target/'wait400.json')
        assert len(list(target.glob('*.json')))==7
