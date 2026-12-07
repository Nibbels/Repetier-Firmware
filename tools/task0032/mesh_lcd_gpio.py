"""Strict warm HD44780 GPIO observer for the panel-driven mesh replay.

The actual LCD byte/nibble routine executes on the shared AVR CPU. Admit
only reviewed linked write sites, pin masks and strobe chronology. This
models output latching, not an LCD busy flag or an electrical timing bound.
"""
class PanelLcd:
    def __init__(self, c):
        self.c = c
        img = c.img
        # The production source maps RS=63, EN=65, D4=59, D5=64;
        # D6/D7=44/66 on RF1000, 23/98 on the RF2000 family.
        self.pins = dict(rs=(0x108,2), en=(0x108,8),
                         d4=(0x31,32), d5=(0x108,4))
        self.pins.update(d6=(0x10b,32),d7=(0x108,16)) if img.board=='RF1000' else self.pins.update(d6=(0x22,2),d7=(0x105,8))
        self.byte = img.symbols['lcdWriteByte(unsigned char, unsigned char)']
        self.nibble = img.symbols['lcdWriteNibble(unsigned char)']
        self.sites = {}
        def site(start, off, pin, masked, op='sts'):
            pc=start+off;addr,mask=self.pins[pin]
            _,actual,args,_=img.code[pc]
            assert actual==op, (img.board, pin, hex(pc), actual)
            if op=='sts':
                assert int(args[0],0)==addr
            else:
                assert int(args[0],0)+0x20==addr and 1<<int(args[1],0)==mask
            assert pc not in self.sites
            self.sites[pc]=(pin,masked)
        site(self.byte,0x1e,'rs',True)
        site(self.nibble,0x04,'d4',False,'sbi')
        site(self.nibble,0x14,'d5',True)
        if img.board=='RF1000':
            site(self.nibble,0x7c,'d4',False,'cbi')
            site(self.nibble,0x28,'d6',True)
            site(self.nibble,0x3c,'d7',True)
            site(self.nibble,0x4c,'en',True)
            site(self.nibble,0x68,'en',True)
        else:
            assert img.board in ('RF2000','RF2000v2','RF2000-X44')
            site(self.nibble,0x68,'d4',False,'cbi')
            site(self.nibble,0x1e,'d6',False,'sbi')
            site(self.nibble,0x70,'d6',False,'cbi')
            site(self.nibble,0x2a,'d7',False)
            site(self.nibble,0x38,'en',True)
            site(self.nibble,0x54,'en',True)
        for addr,mask in self.pins.values():
            # Declared already-initialized panel. Do not write firmware
            # RAM or ports after the timed execution begins.
            c.mem[addr-1] |= mask
            c.mem[addr] &= ~mask
        self.active=None;self.rows=[];self.stage=None;self.nibbles=0
        self.last_fall=None

    def boundary(self, pc, now):
        c=self.c
        if pc==self.byte:
            assert self.active is None and c.flag(7)
            rs=c.r[22]
            assert rs in (0,1)
            self.active=dict(start=now,rs=rs,value=c.r[24],writes=[],nibbles=[])
            self.stage='rs';self.nibbles=0
        elif pc==self.nibble:
            assert self.active is not None and self.stage=='nibble'
            shift=4 if self.nibbles==0 else 0
            assert c.r[24]==(self.active['value']>>shift)&15
            self.stage='d4'

    def write(self, addr, value, now, pc):
        if pc not in self.sites:
            return False
        c=self.c;row=self.active
        pin,masked=self.sites[pc]
        target,mask=self.pins[pin]
        assert row is not None and addr==target and c.mem[addr-1]&mask
        assert not masked or not c.flag(7), ('unmasked shared LCD RMW',hex(pc))
        assert not (c.mem[addr]^value)&~mask, ('LCD touched another owner',hex(pc),hex(addr))
        bit=int(bool(value&mask))
        if self.stage=='rs':
            assert pin=='rs' and bit==row['rs']
            self.stage='nibble'
        elif self.stage in ('d4','d5','d6','d7'):
            assert pin==self.stage
            data=int(pin[1])-4
            shift=4 if self.nibbles==0 else 0
            assert bit==((row['value']>>(shift+data))&1)
            self.stage='d'+str(data+5) if data<3 else 'raise'
        elif self.stage=='raise':
            assert pin=='en' and bit==1 and not (c.mem[addr]&mask)
            nibble=sum(int(bool(c.mem[a]&m))<<i for i,(a,m) in enumerate(
                self.pins['d'+str(k)] for k in range(4,8)))
            assert nibble==(row['value']>>(4 if self.nibbles==0 else 0))&15
            row['nibbles'].append(dict(value=nibble,rise=now))
            self.stage='fall'
        else:
            assert self.stage=='fall' and pin=='en' and bit==0 and c.mem[addr]&mask
            pulse=row['nibbles'][-1]
            pulse['fall']=now
            assert now-pulse['rise']>=8
            if self.last_fall is not None and self.nibbles==0:
                assert pulse['rise']-self.last_fall>=5120
            self.nibbles+=1
            if self.nibbles==2:
                self.last_fall=now
                self.stage=None
            else:self.stage='nibble'
        row['writes'].append(dict(cycle=now,pc=hex(pc),pin=pin,bit=bit,masked=not c.flag(7)))
        if self.stage is None:
            self.rows.append(row);self.active=None
        return True

    def report(self):
        assert self.active is None and self.stage is None and self.rows
        assert any(r['rs']==0 for r in self.rows) and any(r['rs']==1 for r in self.rows)
        assert all(r['rs'] or r['value']&0x80 for r in self.rows)
        return dict(bytes=self.rows,scope='Actual linked panel byte/nibble writes and shared GPIO exclusion; no LCD electrical acceptance')
