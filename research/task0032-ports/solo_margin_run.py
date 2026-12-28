"""Linked X44 trials of command-normalized deep-queue allowance limits."""
from functools import partial
from unittest.mock import patch
import solo_reserve_run as replay

IMAGES={
    'cap8':('81991e6ddae1faed00171185e1189dd13922b573d24cbb8d28b721e9d6943e22',247324,
            '6a427adcb64fa963aac329faac56686e37a7443aaa183c64a8897950c88a8a14'),
    'cap12':('05276d2ae49b9b1df5eab0bac4cce35daf5e395fce561508a6b722511e5102f5',247336,
             'af0aa0f9222d93fcca9094b3907b1c26946bd067f9764137b578b72a8175d84a'),
    'cap16':('f66cc4fb7047a64a8407260b34331825169848105d4b3b30832bf70bd5e7c02b',247336,
             '5bae0a2a3cbab5e55e30478ec339ae704e62c6670f6159b6553c38c53f6b9581')
}
SITES={'cap8':(0x2a302,0x15204),'cap12':(0x1707a,0x28498),'cap16':(0x1707a,0x28498)}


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
