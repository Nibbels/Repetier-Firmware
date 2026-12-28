"""Re-run the same fourteen adjacent start offsets to the end of the X44 print."""
from functools import partial
from unittest.mock import patch
import solo_reserve_run as run
from solo_reserve_run import Combined,Watch,group,trial,IMAGES,addresses
from solo_join_clock_check import EDGES,DELAY

STARTS=tuple(DELAY+left+i for left in EDGES for i in (0,1))


class TickPause:
    """Supply exact integer CPU ticks to Pause.queue, including sub-ms starts."""
    def __init__(self,ticks):
        self.ticks=ticks

    def __rmul__(self,scale):
        assert scale==16000
        return self.ticks

    def __str__(self):
        return str(self.ticks)+'clk'


class Finish(Combined):
    def record(self,bank):
        d=super().record(bank)
        if isinstance(self.ms,TickPause):
            ticks=self.ms.ticks
            assert d['packets'][223][1]==d['before']+ticks
            d['pauseTicks']=ticks
            d['ms']=ticks/16000
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in ('1a','half')
        planner,run.advance,run.guards=addresses(root)
        pauses=(275,)+tuple(map(TickPause,STARTS))
        with patch.object(trial,'pauses',pauses,create=True),patch.object(Watch,'boundary',group.Pause.boundary):
            group.run(partial(Finish,ms=0,planner=planner),args,root,target)
