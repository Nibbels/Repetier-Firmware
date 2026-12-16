#!/usr/bin/env python3
"""Prepare a private RF2000 RX255/B64 or B159 meter with E0 already at 200 C.

Start with a fixed meter bound to this exact build. Use fresh output paths.
The foreground and PWM/lease checks run on the linked ELF. This fixture
assumes a steady PID history at the epoch, not a physical warm-up trace.

    python3 -B g1_rx_heat.py r2-fixed-64 hot build-r2.zip
    python3 -B hot/tools/task0032/g1_combined_sweep.py --archive build-r2.zip --evidence build-r2 --advance on --feed 60 --offset 320 --out hot.z
    python3 -B g1_hot_dor.py
    python3 -B g1_hot_dor.py hot build-r2.zip hot.z

The first check replays the frozen FIFO2 counterexample. The second requires
the precise overrun on 9e0b570 or a complete passing trace on other images.
For the pinned B159 pair use g1_pwm_hold.py to measure every edge, the
temperature channel order and the actual receive slack at each phase.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil
from zipfile import ZipFile


# Pin the six input templates, including the fixed ADC, B64 and RX255 edits.
# The separate build binding changes for each candidate.
TEMPLATES = ('g1_combined_sweep', 'g1_combined', 'foreground_fixture',
             'peripheral_fixture', 'mesh_powered', 'g1_combined_check')
FIXED = 'de65216569bb37d84bc5acc5ca1af3d046611f61f075763a7e04f7c929fae555'


def prepare(meter, destination, archive):
    assert not destination.exists() and not destination.resolve().is_relative_to(meter.resolve())
    src = meter / 'tools/task0032'
    texts = {k: (src / (k+'.py')).read_text() for k in TEMPLATES}
    # The extended offset tuple was also used with spaces after commas
    # in sparse local reproductions. Normalize only that exact spelling.
    offsets = '(0, 1, 80, 160, 320, 480, 640, 800, 1280, 2048, 4096, 4800, 8000, 12000, 15360, 15920, 16000, 16080, 16640, 32000)'
    templates = ''.join(texts.values()).replace(offsets, offsets.replace(' ', ''))
    fingerprint = sha256(templates.encode()).hexdigest()
    spacing = {
        FIXED: (32, None),
        '23c5e1698f208e1f96c6fe608b9c9f67b0089766eb1999aa22a8364f6d4626f6':
            (32, 'ef9b841184078687670e99dc609ae9abd1653886b885f5d490ecc3988c70c3ea'),
        '8332905b4552ef915fcda9c2ae7d916c56ec504141d37c062c8520a19b7ae964':
            (16, 'fc12613deaf57215935505ebe990b452d69265dcaf2caab273900f572b3ef060'),
    }
    batch, expected = spacing[fingerprint]
    if expected:
        assert sha256(archive.read_bytes()).hexdigest() == expected
    assert "board='RF2000'" in texts['g1_combined_sweep']
    binding = (src / 'g1_ratio_matrix.py').read_text().splitlines()
    assert f"DIGEST = '{sha256(archive.read_bytes()).hexdigest()}'" in binding
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and f"SHA = '{meta['sha']}'" in binding
        elf = z.read('RF2000/build/Repetier.ino.elf')
        assert sha256(elf).hexdigest() == meta['targets']['RF2000']['elf_sha256']

    def change(name, *pairs):
        text = texts[name]
        for old, new in pairs:
            assert text.count(old) == 1, (name, old)
            text = text.replace(old, new)
        compile(text, name+'.py', 'exec')
        texts[name] = text

    # Retain the sense results and heater state at the first flagged store.
    change('g1_combined_sweep',
           *([('choices=(0,640,4096,16000)', 'choices=(0,320,640,4096,16000)')] if not expected else []),
           ('powered=bool(c.mem[0x25]&16),watchdog=per.watchdog_resets,',
            """powered=bool(c.mem[0x25]&16),watchdog=per.watchdog_resets,
                    duty=c.mem[per.power.duty], mask=c.mem[0x71],heaterEdges=per.power.actual_edges(clock.now()),
                    readback=per.power.readback(), checks={x['name']:x['completed'] for x in fg.calls.values() if 'senseThermalReady' in x['name'] or 'senseContextLocked' in x['name']},
                    minHeight=c.symget('Printer::senseOffsetMinimum',4,signed=True),
                    guards=per.power.min_left, deadlines=per.power.deadlines,"""),
           )

    # Precondition only E0 in the setup. All later updates execute in firmware.
    change('g1_combined',
           ("        c.mem[loc:loc+4]=struct.pack('<f',200.)",
            """        c.mem[loc:loc+4]=struct.pack('<f',200.)
        from peripheral_fixture import ram_symbol
        # Conditional preheated E0, 200 C at input 90 (90*4 -> 210 C less RF2000 offset).
        assert c.img.board=='RF2000' and c.mem[ptr+HEATER['sensorType']]==3 and c.mem[ptr+HEATER['pwmIndex']]==0
        assert per.channels[0]==13 and per.adc.inputs[13]==512
        per.adc.inputs[13]=90
        per.initial['channelInput10bit']=dict(per.adc.inputs)
        per.initial['preheatedE0']='200 C target and reading, ADC90, PID I=64, slope=0, cache valid at epoch, initial PWM off'
        assert c.mem[ptr+HEATER['pidDriveMax']]>=64
        c.put(ptr+HEATER['currentTemperature'],360,2)
        c.put(ptr+HEATER['pidHistoryValid'],1)
        c.put(ptr+HEATER['flags'],4)
        for key,value in [('currentTemperatureC',200.),('previousTemperature',200.),('lastDecoupleTemp',200.),('tempIState',64.),('filteredSlope',0.)]:
            at=ptr+HEATER[key]
            c.mem[at:at+4]=struct.pack('<f',value)
        cached=c.img.addr(ram_symbol(c.img,'controllerReadings'))
        c.put(cached,0,4)
        c.put(cached+4,2)
        assert per.power.readback()==[360,200.,200.,64.]
"""),
           )

    # Observe AVR bool returns and validate controller state after service.
    change('foreground_fixture',
           ("    'tryThermalWatchdogFeed(')",
            "    'tryThermalWatchdogFeed(', 'senseThermalReady(', 'senseContextLocked(')"),
           ("row=self.active.pop();row['end']=now",
            """row=self.active.pop();row['end']=now
            if 'senseThermalReady(' in self.calls[row['function']]['name'] or 'senseContextLocked(' in self.calls[row['function']]['name']:
                row['allowed']=c.r[24]
                row['minimum']=c.symget('Printer::senseOffsetMinimum',4,signed=True)"""),
           ("""            assert row['raw']==2048 and 100<row['currentC']<120 and row['integral']==0
            if power is not None and i==0:
                assert row['targetC']==200 and row['flags']==2
            else:""",
            """            if power is not None and i==0:
                assert row['targetC']==200 and row['flags']==4
                assert row['raw']==360 and row['currentC']==200 and row['integral']==64
            else:
                assert row['raw']==2048 and 100<row['currentC']<120 and row['integral']==0"""),
           )

    # Track channel 13 through ADC accumulation, including the partial tail.
    change('peripheral_fixture',
           ("x['value'] == 512", "x['value'] == (90 if x['channel']==13 else 512)"),
           (f'(count % {batch}) * 512',
            f'(count % {batch}) * (90 if (count//{batch})%len(self.channels)==0 else 512)'),
           ('bytes([0,8])*len(self.channels)', 'bytes([104,1])+bytes([0,8])*(len(self.channels)-1)'),
           )

    # Check duty 64 and each real output transition against its PWM service.
    change('mesh_powered',
           ('        self.thermal=c.img.find',
            """        self.lastPin=False
        self.edgeWindows=[]
        self.thermal=c.img.find"""),
           ('assert value==255 and self.in_set', 'assert value==64 and self.in_set'),
           ('if pin:assert c.mem[0x71]==2 and c.mem[self.duty]==255',
            """if pin:assert c.mem[0x71]==2 and c.mem[self.duty]==64
        assert self.lastPin==self.pwm_before[3]
        if pin!=self.lastPin:
            self.edgeWindows.append((row['start'],now,pin))
            self.lastPin=pin"""),
           ('    def report(self):',
            """    def readback(self):
        c=self.c
        ptr=c.get(c.img.addr('tempController'),2)
        def read(k):
            loc=ptr+HEATER[k]
            return struct.unpack('<f',bytes(c.mem[loc:loc+4]))[0]
        return [c.get(ptr+HEATER['currentTemperature'],2),read('currentTemperatureC'),read('targetTemperatureC'),read('tempIState')]

    def actual_edges(self,now):
        c=self.c
        actual=[dict(cycle=t,high=bool(new&16)) for t,a,old,new in self.p.gpio_writes if a==0x25 and (old^new)&16]
        assert len(actual)==len(self.edgeWindows) and bool(c.mem[0x25]&16)==self.lastPin
        for i,(edge,(start,end,high)) in enumerate(zip(actual,self.edgeWindows)):
            assert start<=edge['cycle']<=end<=now and edge['high']==high==(i%2==0)
        return actual

    def report(self):"""),
           ('assert c.mem[self.duty]==255 and not any', 'assert c.mem[self.duty]==64 and not any'),
           ('assert c.mem[0x71]==2 and c.mem[0x25]&16',
            'assert c.mem[0x71]==2 and bool(c.mem[0x25]&16)==self.lastPin'),
           ('        rise,=actual',
            """        assert actual==self.actual_edges(988*16000)
        assert len(actual)>=2 and self.readback()==[360,200.,200.,64.]
        rise=actual[0]"""),
           )

    # Recheck alternating edges, frame counts and grants on saved captures.
    change('g1_combined_check',
           ("assert len(edges)==1 and edges[0]['high'] and h['finalDuty']==255",
            """assert len(edges)>=2 and all(edge['high']==(i%2==0) for i,edge in enumerate(edges)) and h['finalDuty']==64
    assert len([e for e in edges if e['high']])==len([e for e in h['pwmFrames'] if e['frameDuty']==64])"""),
           ("assert grant['duty']==255", "assert grant['duty']==64"),
           ("assert p['flags']==1 and p['powered'] and p['fault']==0 and not p['drops']",
            """assert p['flags']==1 and p['fault']==0 and not p['drops']
    assert p['mask']==2 and p['duty']==64 and p['guards']>4 and p['readback']==[360,200.,200.,64.]
    assert p['powered']==p['heaterEdges'][-1]['high'] and len(p['grants'])==len(p['deadlines'])
    assert all(g['duty']==64 and g['deadline']==d['deadline'] for g,d in zip(p['grants'],p['deadlines']))"""),
           ("assert p['grants'][-1]['duty']==255", "assert p['grants'][-1]['duty']==64"),
           ("('powered',False)", "('powered',not p['powered'])"),
           )

    shutil.copytree(meter, destination, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    for name, text in texts.items():
        (destination / 'tools/task0032' / (name+'.py')).write_text(text)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    for key in ('meter', 'destination', 'archive'):
        arg.add_argument(key, type=Path)
    opt = arg.parse_args()
    prepare(opt.meter, opt.destination, opt.archive)
