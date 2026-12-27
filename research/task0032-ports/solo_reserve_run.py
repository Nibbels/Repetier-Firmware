"""Four complete local credited Solo streams per bonus, including linked guard reads."""
from functools import partial
from pathlib import Path
import re
from unittest.mock import patch
import solo_rate_run as trial
from solo_e_watch import Watch
from solo_rate_run import group

IMAGES={
    'stamp': ('0016cd284ce797f2f273e526c862bf18d207fa91692d41d69fb30a5eda97accc', 247448, '07652c3c6819781d18bb436563281b513642897540db3790f8d3050420cc3c9e'),
    'phase': ('d47df8ff63fd9bec2dbf89fd4f8a10165e1f04a37dc46cccccaec9ee4042e717', 247550, 'd39ea5482f29c4e6e0119c8b58b40cbd45dae5ceac175b2268f9c09735484045'),
    'low': ('17f4ce55b23b6bca522cb0b3db57cd10ad76fdde6ba87fab08ae7fb1cc899f19', 247324, '66f2b285c5368e33037a96690d45fdad0af42a81e835ec1990b617eaf5070176'),
    'rise': ('55ccf1f781bbee12c8e2aadf137c3ab4d0dccfbc3c78dc2baa3c32e8a7d6247b', 247318, 'b11471fbe974f44e50ba06455f1a950f3f03a9ace9f3c03ad206098c154ae557'),
    'hold': ('fe7be54ca8a26f11d01a35c51928376fc2f2b2d53515e7bf8e5f3aac33b644a6', 247284, 'fbd5e05710bc4dd882f8287b56d49a9af2b7e623f4de50379312ee1c403d99c3'),
    'flat': ('9fb897dd7ff23ab83f17701fd4d9ccf2bc6f5ac65f77d0ef783ae3fe15832960', 247284, '2d016791657f6b68811a6069882d25dd6233c9bcbef8f78067953a9c1ed0dab0'),
    'half': ('0403349dc792d01b12e8fa10b1b5a3a24e74818cd6f04cdee1a6a645254590c6', 247316, 'edb5232145850ef79664916d234217ff0f6f3ee604b76955e9110fe0069158ec'),
}


class Combined(trial.Trace,Watch):
    def __init__(self,*args,**kw):
        self.decisions=[]
        self.rates=[]
        super().__init__(*args,**kw)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and self.sent:
            if pc==advance:
                ptr=self.pair(24)
                self.rates.append((self.cy,self.pair(22),ptr,self.get(ptr+58,2)))
            if pc in guards:
                self.decisions.append((self.cy,len(self.commands)+7,pc,self.mem[0x168f],self.pair(30),int(self.flag(7))))
        return act

    def record(self,bank):
        d=super().record(bank)
        d.update(guards=self.decisions,rates=self.rates)
        return d


def addresses(root):
    symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
    def entry(label):
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] '+label+r'\(',symbols,re.M)
        return int(pc,16)
    start=entry('MotionPlanner::updateLookahead')
    guards=start+0x5c,start+0x552
    text=(root/group.joint_auto.BOARD/'disassembly.txt').read_text()
    for pc in guards:
        assert re.search(rf'^\s*{pc:x}:\s+80 91 8f 16\s+lds\s+r24, 0x168F',text,re.M)
        assert re.search(rf'^\s*{pc+4:x}:\s+83 30\s+cpi\s+r24, 0x03',text,re.M)
    return entry('MotionPlanner::prepareCheckedMove'),entry('StepExecutor::updateAdvanceSteps'),guards


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        planner,advance,guards=addresses(root)
        with patch.object(trial,'pauses',(200,275,500),create=True),patch.object(Watch,'boundary',group.Pause.boundary):
            group.run(partial(Combined,ms=0,planner=planner),args,root,target)
