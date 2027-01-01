"""One host receiver test per damaged or missing V2 packet around M400.

Pass the firmware tree, the pilot RF2000-X44 directory and C's 0aaa5d15
parallel/c directory. Keep task0032-ports on PYTHONPATH. No device I/O.
"""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import re
import shutil
import subprocess
import sys
import solo_endpoint_binary as sender

PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
PINS={'serial-protocol.cpp':'23dab6f0dff5d0084030ac1bedf9e0f9e50d0fafc5c414c3d39b97ff832970d9',
      'serial-protocol.py':'1b9ce0cfacec9be2ad1b3a4add88e9a5e972a4300b3654b15a5fbba0acfd43f1',
      'serial-recovery.inc':'06d9148c778d682e123425fddc4bd96be61c3d9f2a970284705d5509651553c5'}


def once(src,key,text):
    assert src.count(key)==1,key
    return src.replace(key,text)


def fixture(c):
    content=(c/'recovery_stream.inc').read_bytes()
    assert sha256(content).hexdigest()=='72dcac2eae026cd3a1879fc72e6560169a1c2ee44fc37381432216bb960ddabb'
    # C's V1 history has M400 at N229. Here every motion packet uses V2,
    # M400 is N271, and the final heater shutdown is N273.
    nums={228:270,229:271,230:272,231:272,232:273}
    text=re.sub(r'\b(22[89]|23[012])\b',lambda m:str(nums[int(m[0])]),content.decode())
    text=once(text,'        expectN(n);','''        assert(checkedStream==((n==271&&!other) ? ReplayMode::Ascii : ReplayMode::Binary));
        assert(serialReceive.lastCommandWasBinary==(n!=271||other));
        expectN(n);''')
    # As in C's recovery_fault.inc, follow a missing ASCII M400 to the
    # actual stop after three requests, not just to the initial wait.
    i=text.index('        rxFeed(sync+packet);')
    j=text.index('        accept(n);',i)
    text=text[:i]+r'''        if(gap && ascii) {
            for(unsigned i=1;i<=3;i++) {
                readReply("");
                assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==i);
                rxFeed(sync+packet);
                readReply("");
                assert(serialReceive.lastLineNumber==270 && !GCodeInput::peekCurrentCommand());
                clockMs+=2000;
                readReply(i==3 ? "" : "\r\nResend:271\r\nok\r\n");
            }
            assert(recovery.cause()==ResendPolicy::Cause::Exhausted && !UsbSerial::lossFlags());
            return RecoveryReplay::stoppedAt(270);
        }
        rxFeed(sync+packet);
'''+text[j:]
    packets=sender.packets()
    assert sha256(b''.join(packets)).hexdigest()=='40dafd3069aeb1edeed22b9e22acd2d4479a06f5a65ae169cf0741151d16f451'
    assert len(packets)==259 and all(int.from_bytes(p[4:6],'little')==n
                                    for n,p in enumerate(packets,15))
    other=packets[256]
    assert len(other)==10 and int.from_bytes(other[6:8],'little')==400
    raw=b'N271 M400'
    checksum=0
    for b in raw: checksum^=b
    packets[256]=raw+b'*'+str(checksum).encode()+b'\n'
    def literal(packet):
        return 'std::string("'+''.join('\\x%02x'%b for b in packet)+'",%d)'%len(packet)
    data=',\n'.join('{'+','.join(map(literal,group))+'}' for group in (packets,[other]))
    return once(text,'PACKETS',data)


def run(root,app,c):
    assert sha256((app/'build/Repetier.ino.elf').read_bytes()).hexdigest()==PILOT
    for name in ('GCodeInput.cpp','UsbSerial.cpp','ResendEnvelope.h','GCode.cpp','Commands.cpp'):
        line,data=(app/'build/sketch'/name).read_bytes().split(b'\n',1)
        assert line.startswith(b'#line 1 ') and data==(root/'Repetier'/name).read_bytes(),name
    for name,pin in PINS.items():
        assert sha256((root/'tests'/name).read_bytes()).hexdigest()==pin
    jobs=[prefix+kind+'-'+str(n) for prefix in ('','v2-') for kind in ('checksum','missing')
          for n in (270,271,272)]
    jobs+=['clean-0','v2-clean-0']
    with TemporaryDirectory() as work:
        tests=Path(work)/'tests'
        shutil.copytree(root/'tests',tests)
        shutil.copytree(root/'Repetier',Path(work)/'Repetier')
        src=tests/'serial-protocol.cpp'
        marker='int main(int argc, char** argv) {'
        code=once(src.read_text(),marker,fixture(c)+'\n'+marker)
        marker='    if(scenario.compare(0,3,"rx-")'
        src.write_text(once(code,marker,'    if(scenario[0]==\'@\'){recoveryWindow(scenario.substr(1));return 0;}\n'+marker))
        driver=tests/'serial-protocol.py'
        stop='        subprocess.run([str(replay), "m3904-retired-wire"]'
        code=driver.read_text()
        assert code.count(stop)==1
        driver.write_text(code.split(stop)[0]+f'''
        for case in {jobs!r}:
            subprocess.run([replay, "@"+case], check=True, timeout=10)
            print(case,'PASS',flush=True)
main()
''')
        subprocess.run([sys.executable,'-B',driver],cwd=work,check=True)
    print('V2 modes',len(jobs),'cases, 2 healthy, 7 repaired, 4 Unreplayable, 1 Exhausted, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
