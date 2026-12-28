"""X44 linked activation target runs under the reference V2 stream."""
from functools import partial
from unittest.mock import patch
import solo_reserve_run as replay
from solo_clock_feed import Finish, STARTS, TickPause

IMAGES = {
    'latch':('bb032c9ef3b6b285e2781bf36b6fd9a7522fa229d9e55a82d031512dd707800b',247530,
            'e9f35879b898cdc12b6a8712665b7a5fd2e89076d6d680fa986d707cc3ab4776'),
    'flow':('38c0bce540a47136ee709d9b4f08cd32f566b1de40f5f9633f5cd10bd0650eb3',247514,
            '19af6613de9781a78cf9b05af3649a916d5e74302dbdb8884e4c9b2c667f9ae1'),
    'window':('b3d78823e1414030319879c5f3f4d5ecc0d1c23e1c05066fc203d1d854208487',247514,
              '32aacb5a571f776b76fb6bbe16813ae8965399213ec76115da17dc7fb62e5905'),
    'drain':('2af03ba712dd3a07ffe1b7e957a851bd13dfe4d227b8b546325535395c838eae',247410,
             '02c2d13f5cfb87f3798175adc6bd8eb70e27fe4a0f12c55488ae0ef89dec7834'),
}
SITES = {'latch':(0x1707a,0x28484),'flow':(0x1707a,0x28484),'window':(0x1707a,0x28484),'drain':(0x1707a,0x28484)}


if __name__=='__main__':
    group=replay.group
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        replay.planner,replay.advance,replay.guards=replay.addresses(root)
        pauses=(200,275,500)
        if name in ('window','flow','latch'):
            pauses+=tuple(map(TickPause,STARTS))
        with patch.object(replay.trial,'pauses',pauses,create=True), \
             patch.object(replay.Watch,'boundary',group.Pause.boundary):
            group.run(partial(Finish,ms=0,planner=replay.planner),args,root,target)
