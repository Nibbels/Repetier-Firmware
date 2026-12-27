"""Branch the commissioned replay before the first TOV3 observation.

Clone only in-memory interpreter state. The original, unbranched execution at
+128 cycles must match the corresponding branch. No serial port is opened.
"""
from copy import copy
from joint_start import Trial, cold_boot


def snapshot(src):
    # The image is read-only. Diagnostic histories are append-only, except
    # for the current vector row and any partially consumed ADCL/H pair.
    def clone(obj):
        other=copy(obj)
        for key,value in vars(obj).items():
            if key=="calls":
                other.calls=[]    # linked interpreter debug log only
            elif isinstance(value,(bytearray,list,dict)):
                setattr(other,key,copy(value))
        return other
    dst=clone(src)
    dst.rows={n:rows[:-1]+[rows[-1][:]] if rows else [] for n,rows in src.rows.items()}
    dst.adc=clone(src.adc)
    assert not src.adc.locked
    for name in ("t0","t3","t5"):
        timer=clone(getattr(src,name))
        timer.events={bit:events[:] for bit,events in timer.events.items()}
        setattr(dst,name,timer)
    return dst


class Shifted(Trial):
    flag_offset=10432
    checking=False
    pivot=None

    def boundary(self,pc):
        if self.checking:
            if len(self.x4)==2:
                raise cold_boot.Done
        elif self.pivot is None and self.first_wrap and self.cy>=self.first_wrap+10000:
            assert len(self.host)==8 and self.host[0][0]==self.first_wrap+self.flag_offset+128
            assert len(self.rows[22])==4095 and len(self.adc.reads)==4095
            self.pivot=snapshot(self)
        return super().boundary(pc)

    def sweep(self):
        state=self.pivot
        flag=self.rows[22][4095][0]
        assert state.cy<flag-64
        windows=[]
        for shift in range(-64,576):
            trial=snapshot(state)
            trial.checking=True
            trial.host=[(flag+shift+i*640,v) for i,(_,v) in enumerate(state.host)]
            try:
                trial.run(trial.pc,35000)
            except cold_boot.Done:
                pass
            assert [value for t,value in trial.x4]==[True,False]
            assert trial.mem[0x71]==0 and not trial.mem[0x25]&16
            assert not trial.fifo and not trial.host
            assert not trial.symget("UsbSerial::lossFlags_")
            assert bytes(v for _,_,v in trial.reads[-8:])==b"M104 S0\n"
            assert len(trial.reads)==28
            assert [(e,v) for e,t,v in trial.reads]==trial.received
            assert trial.pre[4095]==self.pre[4095]
            assert trial.published[127][0]==4096 and trial.published[127][2]==1
            assert len(trial.adc.reads)==len(trial.rows[22])
            assert not trial.t3.flags&2 and not trial.t5.flags&2
            clear,=[f["cycle"]+self.epochs[3] for f in trial.t3.clears if f["bit"]==1]
            due,entry,update,exit_=trial.rows[22][4095]
            assert due==flag and entry<update<clear<exit_
            ages=[t-e for e,t,v in trial.reads[-8:]]
            windows.append((max(ages),shift,ages.index(max(ages)),entry<=flag+shift<clear,
                            entry<=flag+shift<exit_,trial.x4[-1][0]-trial.reads[-1][0]))
            if shift==128:
                assert trial.x4==self.x4 and trial.reads==self.reads
                assert trial.rows[22][4095]==self.rows[22][4095]
                assert trial.published[127]==self.published[127]
        print("SHIFTED",len(windows),"max latency, offset, byte",max(windows)[:3],
              "before TOV3 clear",sum(w[3] for w in windows),
              "in PWM",sum(w[4] for w in windows),
              "max time from LF to X4 low",max(w[5] for w in windows))
