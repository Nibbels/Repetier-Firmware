"""X44 isolated queue decision. Same six routes as the combined dispatch builds."""
import re
from unittest.mock import patch
import solo_due_run as run
from solo_due_run import Combined,Watch,group,trial

IMAGES={
    'reuseinline': ('f1c6ed53ab6f258be436b8a2416607ca494fc28fe04f8eee8bfb522f8d05912d', 247414, '452398902ff91f2e812d39fe0101225eda565b6563a08ccee05fff93ec9b42dc'),
    'reuse': ('5311896faba0c2cca13f80d0889cbf56e6fcc2be333ba4d2480485795f74b4a8', 247324, 'c11165165113a2865c21f4ceba3c933e33603a38ba7c562d0a9bbc2f4de16f5e'),
}


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        assert 'queuedPhase' not in symbols and 'queuedOnRamp' in symbols
        with patch.object(Watch,'boundary',group.Pause.boundary), \
             patch.multiple(trial,Trace=Combined,name=name,pc=pc,pauses=(275,),create=True), \
             patch.object(group.joint_auto,'sram',run.layout):
            group.run(trial.Suite,args,root,target)
