"""Relocate only SRAM observations of the X44 Solo startup and V1 models.

Each literal is bound to an owner, size and field offset. No inferred
whole-memory shift, no patch to firmware, command bytes or timing.
"""
import re
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
import contour_sites as site
import grant_open as opening
import restart
import cold_boot
import joint_start
import recovery_panel
import solo_endpoint_binary
from joint import solo_focus,solo_bed,solo_contour

# (original SRAM start, total bytes, owner). One-past-end is deliberate
# for the 16-byte axis scale slice ending at 0x499.
OWNERS = (
    (0x225,4,'_ZN12_GLOBAL__N_17pendingE'),
    (0x45e,43,'Printer::zMotion'),
    (0x489,16,'Printer::axisStepsPerMM_'),
    (0x4cc,1,'_ZN12_GLOBAL__N_122temperatureAdcPositionE'),
    (0x4cd,1,'_ZN12_GLOBAL__N_119temperatureAdcCountE'),
    (0x4ce,2,'_ZN12_GLOBAL__N_117temperatureAdcSumE'),
    (0x4f8,3,'__vector_22::pwm_pos_set'),
    (0x4fb,1,'__vector_22::pwm_count_heater'),
    (0x629,1,'UsbSerial::lossFlags_'),
    (0x62a,66,'UsbSerial::tx_'),
    (0x6cc,1,'Printer::movementUnlocked_'),
    (0x7c3,1,'_ZN12_GLOBAL__N_115outputsAdmittedE'),
    (0x7da,8,'Printer::extrusionCompensation'),
    (0x7fa,5,'_ZN16AccessoryOutputs12_GLOBAL__N_16statesE'),
    (0x800,1,'Printer::xyReferenceFlags'),
    (0xa35,17,'Printer::extrusionOutput'),
    (0xa46,36,'Printer::xyMotion'),
    (0xa9d,6,'Printer::printJob'),
    (0xaa3,299,'_ZN12_GLOBAL__N_111workingMeshE'),
    (0xc63,2605,'PrintLine::queue'),
    (0x1690,93,'_ZN12_GLOBAL__N_112commandQueueE'),
)


def locations(img):
    table={}
    for old,size,key in OWNERS:
        name,=[s for s in img.symbols if re.sub(r'\.lto_priv\.\d+$','',s)==key]
        addr=img.addr(name)
        assert img.sizes[name]==size and 0x200<=addr<addr+size<=0x2200
        for offset in range(size+int(old==0x489)):
            assert old+offset not in table
            table[old+offset]=addr+offset
    assert len(set(table.values()))==len(table)
    return table


@contextmanager
def observe(img):
    table=locations(img)
    with ExitStack() as stack:
        def update(fn,*keys):
            site.replace(stack,fn,{key:table[key] for key in keys})
        update(cold_boot.Probe.dialog,0x7c3)
        update(recovery_panel.Panel.capture,0x7fa,0x7fe,0x7c3,0x225)
        update(joint_start.Trial.boundary,0x4fb,0x4cd,0x4cc,0x4f8,0x4ce)
        update(site.route.verify_mesh,0xaa3)
        update(site.route.Route.snapshot,0x800,0xa46,0x45e,0x487,0x488,
               0x6cc,0x168f,0x16ec,0xaa2,0x629,0xa35)
        update(site.route.Route.boundary,0x45e,0x489,0x499)
        update(site.route.simulate,0xaa2,0x629)
        update(solo_endpoint_binary.Stream.write,0x168f)
        update(solo_contour.Run.write,0xa35,0x7da,0x168f,0x45e)
        update(solo_bed.Bed.boundary,0x66a,0x66b,0x168f)
        update(solo_focus.Focused.observe,0x66a,0x66b,0x168f)
        for fn in (solo_focus.Focused.send,solo_focus.Focused.write,opening.boundary):
            update(fn,0x66a,0x66b)
        update(restart.Observe.fork_train,0x168f,0x46a,0x46e)
        update(restart.Observe.read,0x629)
        yield table


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit('Pass avr-objdump and one or more local X44 directories')
    for folder in sys.argv[2:]:
        img,_,pins,_=site.load_image(Path(folder),Path(sys.argv[1]).resolve())
        with observe(img) as m:
            print(pins['ELF'],len(OWNERS),hex(m[0x168f]),hex(m[0x66a]),flush=True)
