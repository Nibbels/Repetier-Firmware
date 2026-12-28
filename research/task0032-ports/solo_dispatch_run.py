"""X44 active dispatch trials using the same six #2995 Solo routes."""
import re
from unittest.mock import patch
import solo_due_run as run
from solo_due_run import Combined,Watch,group,trial
from solo_dispatch_build import ORIGIN

IMAGES={
    'branch': ('cfb6447e8337e98a7fbef5483414cfa792256e8ea36f406da4300e8071017c7d', 247480, '82a42454733e5e84b9eceb8fa84209dbcf5cc1ddf65e1b741816e0be37b03b07'),
    'branchdue': ('36111be8612fbdd698603a8c61ae88d831c0acc1111fc19690f207e17b1aed9c', 247224, 'fce5b48d1cd39fd7e9496a3a9ef6ebe9d027f409883db0d3d3381e505d908bc1'),
    'directcheck': ('75eb09d0755357ed767634d8677dfc207c097060aa231ec77a9f027ff37f6ba2', 247570, '8b54191d380287ac057da79fb10170c3ca0d1372b8862d8701bb9bfdf8ccd883'),
}


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        assert ('queuedPhase' in symbols)==(ORIGIN[name]=='ahead')
        with patch.object(run,'name',ORIGIN[name],create=True), \
             patch.object(group.solo_route.base,'observers',run.observers), \
             patch.object(Watch,'boundary',group.Pause.boundary), \
             patch.multiple(trial,Trace=Combined,name=name,pc=pc,pauses=(275,),create=True), \
             patch.object(group.joint_auto,'sram',run.layout):
            group.run(trial.Suite,args,root,target)
