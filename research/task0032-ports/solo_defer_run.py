"""Use the solo_split_run inputs and also record masked TX intervals."""
from functools import partial
import json
from unittest.mock import patch
import solo_split_run as app
from solo_defer_paths import IMAGES
replay,group=app.replay,app.group

class Log(replay.Combined):
    def __init__(self,*args,**kw):
        self.events=[]
        super().__init__(*args,**kw)

    def write(self,a,v):
        if a in (0xc1,0xc6):
            top=self.irq[-1][0] if self.irq else 0
            self.events.append([self.cy,a,v,top,self.pc])
        super().write(a,v)

    def record(self,bank):
        t=super().record(bank)
        log=[self.events,self.rows[26],self.rows[17],self.rows[25],len(self.output)]
        (target/('tx-'+str(self.ms)+'.dat')).write_text(json.dumps(log))
        return t

if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in (app.IMAGES|IMAGES).items()}):
        name=group.identify(root)
        assert name in ('1a','double','defer','front')
        replay.planner,replay.advance,replay.guards=replay.addresses(root)
        with patch.object(replay.trial,'pauses',(200,275,500),create=True),patch.object(replay.Watch,'boundary',group.Pause.boundary):
            group.run(partial(Log,ms=0,planner=replay.planner),args,root,target)
