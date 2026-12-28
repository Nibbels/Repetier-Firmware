"""Replay the isolated early E probes with solo_guard_run inputs."""
from functools import partial
from unittest.mock import patch
import solo_guard_run as guard

IMAGES = {'split': ('7f3fdfa860b1022dc498f46b88de14a6600bc4864f1e1ecb3904362565ea1338', 247418, '6a1e8a451c77a8deea027aa6d4a4aaf599d521f4a34af0e262cc89bb1d797e1d'), 'double': ('fd0050b366c7b8999d85d70ab16c369af3220544cf056e2b443940a8e80fb7ed', 247446, '3d4fdc16deab54431a895348b72dd3fd3a0f5395cb7ea1db2c1bf3e118f36740')}
IMAGES['compact3']=('988935e801f1634efa243fa9b5c73af29bd8b25930df27d73ac2b62b5d88df82',247432,'af4ea2199d718d12fd54be8816a8958b968cbca80268e39e6497d64422c1a443')
replay=guard.replay
group=replay.group

def run():
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        assert group.identify(root) in IMAGES
        replay.planner,replay.advance,replay.guards=replay.addresses(root)
        with patch.object(replay.trial,'pauses',(200,275,500),create=True), \
             patch.object(replay.Watch,'boundary',group.Pause.boundary):
            group.run(partial(replay.Combined,ms=0,planner=replay.planner),args,root,target)

if __name__=='__main__':
    run()
