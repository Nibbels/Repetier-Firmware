"""Check an RX-conditional Timer1 admission on four X44 routes."""
from functools import partial
from unittest.mock import patch
import solo_reserve_run as replay

IMAGES = {'first': ('8733256947e487cdbd4aedceefbb9eefbc7102fc33395e25dcdf3b135d0c2ec8', 247376, '41b2684b7f6073c1e73ac3304b0c75286aae2405c6c46494106c92b03e0c32c7')}
SITES = {'first':(0x2addc,0x1189c)}
IMAGES['four']=('8b4f602acb4f08ceb9c70d2aa5d57b74025bca52ce638105ecda4e88610f6446',247390,
                '2a8e47d83746502a7717227ef20ba231caa021075e59bd28481db82b5fcba687')
SITES['four']=(0x1af9e,0x29020)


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
