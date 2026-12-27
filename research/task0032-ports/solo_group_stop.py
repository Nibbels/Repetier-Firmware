"""Diagnostic only. Preserve the first terminal report as a failed route.
The normal group replay rejects this outcome. Never count it as a pass.
"""
import solo_group_run as group


class Stop(group.Group):
    fault=None
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.marks=[]
        self.renewals=[]
        self.run_at=[]
        for symbol,at in (('heaterLeaseFailed',0x809),('ThermalEmergency12_GLOBAL__N_16ledgerE',0x89e)):
            assert [v-0x800000 for k,v in self.img.symbols.items() if symbol in k]==[at]

    def boundary(self,pc):
        if pc==self.at_loop and not self.skip:
            self.run_at.append(self.cy)
        return super().boundary(pc)

    def write(self,a,v):
        if a==0x128 and self.t5 is not None:
            self.renewals.append((self.cy,self.mem[0x129]*256+v))
        if self.sent and a in (0x809,0x8bf,0x8c0,0x71,0x4d7):
            self.marks.append((self.cy,self.pc,a,v,self.irq[-1][0] if self.irq else 0))
        try:
            super().write(a,v)
        except AssertionError as error:
            if a!=0xc6 or v!=10 or error.args!=(b'Error: THERMAL EMERGENCY',):
                raise
            assert self.output.endswith(b'Error: THERMAL EMERGENCY\r\n')
            self.fault=self.cy
            print('REJECT',self.case,self.cy,self.mem[0x89e:0x8c1].hex(),self.mem[0x809],
                  self.xyz,len(self.e_edges),self.mask[-4:],self.grants[-2:],flush=True)
            raise group.solo_route.cold_boot.Done

    def record(self,bank):
        if self.fault is None:
            return super().record(bank)
        assert self.fault==self.cy and self.mem[0x8bf] and not self.mem[0x25]&16
        return dict(case=self.case,failed='THERMAL EMERGENCY',at=self.cy,
            ledger=self.mem[0x89e:0x8ec].hex(),lease=self.mem[0x809],
            marks=self.marks,loops=self.run_at,outputs=self.output.decode('ascii'),
            commands=self.commands,checkpoints=self.checkpoints,grants=self.grants,
            timer5=self.epochs[5],renewals=self.renewals,progressEvents=self.t5.events[2],
            progressFlags=self.t5.flags,
            timer3=self.epochs[3],timerEvents=self.t3.events[2],timerFlags=self.t3.flags,
            x4=self.x4,mask=self.mask,rows=self.rows,reads=self.reads,received=self.received,
            packets=self.sent,acks=self.acked,pulses=self.pulses,extruder=self.e_edges,
            adcLost=self.adc.lost_locked,published=self.published,xyz=self.xyz,
            minsp=self.minsp)


if __name__=='__main__':
    args,root,target=group.inputs()
    group.run(Stop,args,root,target)
