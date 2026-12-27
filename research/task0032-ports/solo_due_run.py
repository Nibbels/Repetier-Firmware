"""One common boot and six complete AVR routes per local Solo schedule."""
from pathlib import Path
import re
import sys
from unittest.mock import patch
import solo_rate_run as trial
from solo_e_watch import Watch
from solo_rate_run import group

IMAGES={
    'ahead': ('cb5e1828585f2f5b75fcbb50c67e237e3701b64e9fd53f4a8e6d41d02790195a', 247472, 'ea21d36eb8a17b4ac3d861a3ba9c2a8ae04936f85a93003e3f1f829054090d59'),
    'level': ('e2bd88f25a78b8b137a9471a2945488980076f7c931c635095b395c69129cfc1', 247426, '4ecb1ebd5471742248e3801da0ddaedbed9936d1eca8571878a1eec84fccf3df'),
    'sooner': ('1c97606963df1db87fa1c23701cc0323ac030f8d31446eaeacdcc35efd80620e', 247398, '50fb1aa7489f463c92afc821d5b5a09f31c6b95173f72f2c1afe31795f3b3cdd'),
    'steady': ('7eea263f223a727b0c72495b0dbb2bba37a0b2a8ccf94aa038a4bf3234c44cdc', 247352, 'b0eb33e1d24e0529f02cdc692c98e62627c44f175edc427e39f995a63138cc13'),
    'stack': ('7d5fae2f6f38f59cd70933d33a31f17b0be276dfbd5a78fa467bf5954d711481', 247246, '4181e5f5ba18a512ea14159c5267e0c01ed1c867b8ffb2ed5d02ddcc6fa37671'),
    'due': ('81d1678ab726651ab469beba1c801e8953d72c8b37b55118bf2eb0b6eba71c75', 247216, '75a531183ab9998c8b75ec22f1d09a3711513039862c8b741bf1a512df75d101'),
}


def layout(img):
    rows=trial.layout(img)
    phase=[k for k in rows if k.startswith('_ZL11queuedPhase')]
    if phase:
        key,=phase
        assert 'queuedOnRamp' not in rows
        assert rows[key]==(0x80078c,1)
        assert rows['StepExecutor::queuedCadencePeriod']==(0x800790,2)
        assert rows['StepExecutor::queuedCadenceScale']==(0x800792,2)
        assert rows['StepExecutor::queuedExitEnergy']==(0x800794,4)
        assert not any(img.initial[0x78c:0x798])
        rows['queuedOnRamp']=rows.pop(key)
    # LTO assigns a new numeric suffix after exporting the phase byte.
    # Normalize this suffix only and reject any non-unique match.
    normalized={re.sub(r"\.lto_priv\.\d+$","",k):v for k,v in rows.items()}
    assert len(normalized)==len(rows)
    return normalized


original_observers=group.solo_route.base.observers


def observers(stack,ref,img):
    # The additional exported phase shifts GCC's clone number by one.
    # Verify both resolved CALLs and compare only the normalized display
    # name in a private view. No CPU data, addresses or instructions move.
    if name not in ('steady','sooner','level','ahead'):
        return original_observers(stack,ref,img)
    from copy import copy
    pc=0x6b20
    addr=img.symbols['main']+pc-ref.symbols['main']
    view=copy(img)
    view.code=img.code.copy()
    for model,loc,num in [(ref,pc,1190),(img,addr,1191)]:
        row=model.code[loc]
        assert row[:2]==(4,'call')
        label=f'serviceTransportFailure() [clone .lto_priv.{num}]'
        assert row[3].endswith('<'+label+'>')
        assert len(row[2])==1 and int(row[2][0],16)==int(row[3].split()[0],16)
        assert int(row[2][0],16) in model.code
    view.code[addr]=row[:3]+(row[3].replace('.lto_priv.1191]','.lto_priv.1190]'),)+row[4:]
    return original_observers(stack,ref,view)


class Combined(trial.Trace,Watch):
    """Observe the rate and E stores in the same execution."""
    pass


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        assert 'queuedPhase' in symbols or name=='due'
        # No legacy PC probes. Use both sets of passive write observations.
        with patch.object(group.solo_route.base,'observers',observers), patch.object(Watch,'boundary',group.Pause.boundary), \
             patch.multiple(trial,Trace=Combined,name=name,pc=pc,pauses=(275,),create=True), \
             patch.object(group.joint_auto,'sram',layout):
            group.run(trial.Suite,args,root,target)
