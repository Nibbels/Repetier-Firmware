"""Diagnostic capture only. No acceptance or replacement of historical pins.

PyPy 3.11+ on Linux. Arguments: checkout 35798809, ZIP #2992, ZIP #1436,
avr-objdump, Arduino IRQ archive, candidate archive, new folder, profiles.
For an extracted RF2000-X44 pilot directory use #3000 as structural reference.
Choose 'boot' alone for the preparatory handoff without running a contour.
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from contour_sites import (BOARD, VERIFY, aliases, layout, load_image, model,
                           observers, pair, preflight, route, sites, tools_for)


def run(source,previous,original,objdump,control,app,out,names):
    tools_for(previous,original,objdump)
    boot=names==['boot']
    assert names and not out.exists()
    if not boot:
        model.batches(names)  # unique known profiles
    img,meta,pins,_=load_image(app,objdump)
    if app.is_dir():
        VERIFY(control,model.ARDUINO)
        kind='pilot'
    else:
        kind='candidate'
    with ZipFile(control) as z:
        info=json.loads(z.read('summary.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert not info['failures'] and info['sha']==irq['testedMerge']
        assert kind=='pilot' or meta['BUILD']==info['sha']
        vector=irq['boards'][BOARD]['17']
        assert vector['conditionalOwnCpuBudget']['elfSha256']==sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()
        gates=vector['pendingAdvanceGate']
    details=dict(kind=kind,report=sha256(control.read_bytes()).hexdigest(),
                 input=meta,image=pins,profiles={},releaseProof=False)
    out.mkdir()

    class Capture(model.Native):
        def __init__(self,*args):
            super().__init__(*args)
            if boot:
                details['handoff']=True
                raise pair.Finished

        def boundary(self,pc):
            # Select the same event as Branch.boundary, record the new time.
            if (pc==self.at_loop and not self.skip and self.idx==2 and self.moment
                    and self.cy-self.moment>240000 and len(self.commands)==7
                    and not self.host and not self.fifo):
                details['origin']=self.cy
                print('CAPTURE',self.cy,self.img.flash.reads,flush=True)
                for name in names:
                    import os
                    import traceback
                    pid=os.fork()
                    if not pid:
                        with (out/(name+'.log')).open('x') as log:
                            sys.stdout=sys.stderr=log
                            try:
                                self.replay(pc,name)
                            except BaseException:
                                traceback.print_exc()
                                log.flush()
                                os._exit(1)
                            log.flush()
                            os._exit(0)
                    assert os.waitpid(pid,0)[1]==0,name
                    files=(name,name+'.gaps')
                    details['profiles'][name]={key:sha256((out/key).read_bytes()).hexdigest()
                                              for key in files}
                    (out/(name+'.capture.json')).write_text(
                        json.dumps(details,indent=2,sort_keys=True)+'\n')
                    print('UNREVIEWED',name,details['profiles'][name],flush=True)
                raise pair.Finished
            return super(pair.Branch,self).boundary(pc)

    def image(target,tools,ref,constructor):
        assert (target,tools,constructor)==(app,objdump,layout(img)['constructor'])
        details['map']=preflight(ref,img,gates)
        img.flash=pair.CheckedFlash(img.flash)
        return img

    original_observers=route.base.observers
    def startup(stack,ref,candidate):
        stack.enter_context(observers(sites(candidate)))
        return original_observers(stack,ref,aliases(ref,candidate))

    # Preflight uses the original startup verifier. Install the name adapter
    # only when route.simulate is about to install the startup hooks itself.
    def verified_image(*args):
        with patch.object(route.base,'observers',original_observers):
            return image(*args)

    with TemporaryDirectory() as work, ZipFile(original) as baseline:
        loader=Path(work)/'loader.hex'
        path='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'
        loader.write_bytes(baseline.read(path))
        if not app.is_dir() and app!=control:
            with ZipFile(app) as z:
                assert z.read(path)==loader.read_bytes()
        config=layout(img)
        with patch.object(pair.Branch,'out',out,create=True), \
             patch.object(route.base,'image',verified_image), \
             patch.object(route.base,'observers',startup), \
             patch.object(pair,'DATE',config['day']), \
             patch.object(route.start,'synthetic',partial(pair.bank.commissioned,archive=previous)):
            try:
                route.simulate(source,previous,loader,objdump,app,'mesh',out/'unexpected',
                               pins['PINS'],config['constructor'],Capture)
            except pair.Finished:
                assert details.get('handoff') if boot else set(details['profiles'])==set(names)
            else:
                raise AssertionError('missing profile fork')
    (out/'capture.json').write_text(json.dumps(details,indent=2,sort_keys=True)+'\n')
    print('UNREVIEWED',kind,'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<9:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:8]),sys.argv[8:])
