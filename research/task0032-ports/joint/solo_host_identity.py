"""X44 #2995 replies used by the isolated server probe. No real serial port."""
from hashlib import sha256
import json
from pathlib import Path
import sys


# Payload only. An ACK belongs to its request and precedes this output.
M360 = b''.join(b'Config:' + field + b'\r\n' for field in b"""
Baudrate:250000 InputBuffer:127 NumExtruder:1 MixingExtruder:0 HeatedBed:1
Fan:1 Fan2:0 LCD:1 SoftwarePowerSwitch:0 XHomeDir:-1 YHomeDir:-1 ZHomeDir:-1
XHomePos:0.00 YHomePos:0.00 ZHomePos:0.00 SupportG10G11:0
SupportLocalFilamentchange:0 CaseLights:1 EEPROM:1 PrintlineCache:40
JerkXY:13.00 JerkZ:0.30 KeepAliveInterval:2000 XMin:0 YMin:0 ZMin:0
XMax:230.00 YMax:245.00 ZMax:200.00 XSize:230.00 YSize:245.00 ZSize:200.00
XPrintAccel:1500.00 YPrintAccel:1500.00 ZPrintAccel:100.00
XTravelAccel:1500.00 YTravelAccel:1500.00 ZTravelAccel:100.00
PrinterType:Cartesian MaxBedTemp:0 Extr.1:Jerk:12.00 Extr.1:MaxSpeed:25.00
Extr.1:Acceleration:6000.00 Extr.1:MaxTemp:270
""".split())


def main():
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 with assertions')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from joint import wait_rxwindow as win
    from joint.solo_host_job import M115

    class Probe(win.watch.solo_route.Route):
        def __init__(self,*args,ms):
            super().__init__(*args)
            assert ms==0
            self.batches=[b'M115\n',b'M360\n',b'M539\n',b'M355\n',b'M105\n',b'M114\n']
            self.next_disp=list(range(1,7))

    class Output:
        tx=None

        def write_text(self,data):
            trace=json.loads(data)
            assert trace['bank']==win.watch.BANK and len(trace['commands'])==6
            assert not trace['pulses'] and not trace['states'][-1]['loss'] and not trace['states'][-1]['terminal']
            self.tx=trace['tx'].encode('latin1')

    out=Output()
    win.simulate(*(Path(s).resolve() for s in sys.argv[1:]),out,Probe)
    start=(b'\r\nstart\r\nInfo:Unknown Reset\r\nBed max. Temp. unset; '
           b'Configuration > Temperatures > Bed\r\nStart Watchdog\r\n')
    replies=(M115,M360,b'',b'M355: light 1\r\n',b'',b'X:0.00 Y:0.00 Z:0.00 E:0.00\r\n')
    assert out.tx==start+b''.join(b'ok 0\r\n'+payload for payload in replies)
    assert sha256(out.tx).hexdigest()=='35ce03f9afe811d73dfc88e37a94ac983219052559ab82aa61776cb568014261'
    print('SOLO_HOST_IDENTITY #2995 PASS',len(out.tx),len(M360),sha256(M360).hexdigest())


if __name__=='__main__':
    main()
