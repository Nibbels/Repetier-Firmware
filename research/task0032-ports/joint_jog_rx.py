"""Branch the commissioned panel test after 20 real PF3 pulses.

640 UART byte-completion positions, eight bytes each. Only the unbranched
+128 case is taken beyond reception through the actual menu interruption.
"""
import joint_jog
from joint_rx import snapshot
from joint_start import cold_boot


class Sweep(joint_jog.Jog):
    checking=False
    pivot=None

    def boundary(self,pc):
        if self.checking:
            if len(self.reads)==28 and not self.irq:
                raise cold_boot.Done
        elif self.pivot is None and self.first_wrap and self.cy>=self.first_wrap+10000:
            assert len(self.host)==8 and self.host[0][0]==self.first_wrap+10432+128
            assert len(self.rows[22])==4095 and len(self.adc.reads)==4095
            assert len(self.pulses)==40 and self.x4==[(12443258,True)]
            self.pivot=snapshot(self)
        return super().boundary(pc)

    def verify_motion(self):
        super().verify_motion()
        self.sweep()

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
                trial.run(trial.pc,25000)
            except cold_boot.Done:
                pass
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
            t,count,age,skip,steps,epoch=trial.near
            assert t==entry and count==40 and steps==20 and not skip
            assert trial.pulses==self.pulses[:40] and trial.samples==state.samples
            assert age+t-epoch==t-trial.pulses[-2][0]-27
            assert trial.get(trial.base,4)==20 and trial.mem[0x20e]==2
            assert trial.get(trial.clock,4,signed=True)==age and trial.cy<trial.t
            assert trial.x4==[(12443258,True)] and trial.mem[0x71]==2
            windows.append((max(ages),shift,ages.index(max(ages)),entry<=flag+shift<clear,
                            entry<=flag+shift<exit_,age+t-epoch))
            if shift==128:
                assert trial.reads==self.reads
                assert trial.rows[22][4095]==self.rows[22][4095]
                assert trial.published[127]==self.published[127]
        print("JOG_RX",len(windows),"max latency, offset, byte",max(windows)[:3],
              "before TOV3 clear",sum(w[3] for w in windows),
              "in PWM",sum(w[4] for w in windows),
              "age",min(w[5] for w in windows),max(w[5] for w in windows))


if __name__=="__main__":
    import sys
    assert len(sys.argv)==5
    sys.argv.append("partial")
    joint_jog.main(Sweep)
