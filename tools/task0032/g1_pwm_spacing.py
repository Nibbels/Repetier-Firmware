"""Bind only the disposable 512 us diagnostic meters to the linked timing.

The production 256 us source, tests and measurement scripts are unmodified.
Use after setting the initial OCR0B to 159. The checked write, ADC
accumulation, channel sequence, WDI edges and consumer publication checks
still come from executed firmware. No simulated clock or GPIO override.
"""
from pathlib import Path


def configure(directory):
    def edit(name, rules):
        f = Path(directory) / (name + '.py')
        source = f.read_text()
        for before, after in rules:
            assert before in source, (f, before)
            source = source.replace(before, after)
        compile(source, str(f), 'exec')
        f.write_text(source)

    batch = [('[31::32]', '[15::16]')]
    ramp = 'total(end-32, end)' in (directory / 'peripheral_fixture.py').read_text()
    edit('peripheral_fixture', batch + [
        ('len(self.adc.reads)//32', 'len(self.adc.reads)//16'),
        ("tie['adcReadCount']//32", "tie['adcReadCount']//16"),
        ('len(reads)%32', 'len(reads)%16'),
        ('self.t0.ocr[1] + 64', 'self.t0.ocr[1] + 128'),
        ('i // 32', 'i // 16'), ('count % 32', 'count % 16'),
        ('count // 32', 'count // 16'),
        ('== pwm % 391', '== (2*pwm) % 391'),
        ('== pwm % 39', '== (2*pwm) % 39'),
        ('(pwm // 125)*2 + int(pwm % 125 >= 62)', '(4*pwm)//125')
    ] + ([
        ('range(32, count+1, 32)', 'range(16, count+1, 16)'),
        ('total(end-32, end) >> 3', 'total(end-16, end) >> 2'),
        ('count-count%32', 'count-count%16')
    ] if ramp else []))
    edit('foreground_fixture', batch + [('Every 32nd ADC', 'Every 16th ADC')] + ([
        ('reads[n*32:n*32+32]) >> 3', 'reads[n*16:n*16+16]) >> 2')
    ] if ramp else []))
    edit('foreground_stamp_order', batch)
    # Keep the older, tighter <4032 rearm requirement for the comparison.
    edit('g1_ratio_services', [('range(10240,end+1,4096)', 'range(10240,end+1,8192)')])
    # Match the first powered frame in wall time. At phase 204 the
    # original 256 us run starts it on service 411. With 512 us it
    # would start on 283 (145 ms), after the 122 ms wire window.
    # A *fresh* 102 start at 512 us puts it on service 206, exactly
    # the same scheduled cycle as before. Keep the 204 counterexample
    # and keep the original strict overlap assertion in both meters.
    edit('mesh_powered', [
        ('c.mem[self.pwm]=204', 'c.mem[self.pwm]=102'),
        ('initialHeaterPwmPhase=204', 'initialHeaterPwmPhase=102')
    ])
