"""X44 linked two-tier allowance runs under the reference V2 stream."""
from functools import partial
from unittest.mock import patch
import solo_reserve_run as replay

IMAGES = {
    'tiers':('014cb2a1d987f0e853fb0319a651c6238de0664341b88c9ed898db79895e9e1e',247332,
             'be9165832fed16d34effe4448186c1c1d2ab06ac47f3af339b2324b89ca77ec3'),
}
SITES = {'tiers':(0x1707a,0x28494)}


if __name__=='__main__':
    group=replay.group
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        replay.planner,replay.advance,replay.guards=replay.addresses(root)
        with patch.object(replay.trial,'pauses',(200,275,500),create=True), \
             patch.object(replay.Watch,'boundary',group.Pause.boundary):
            group.run(partial(replay.Combined,ms=0,planner=replay.planner),args,root,target)
