"""Re-use the production-source queue replay for a six-line V1 window.

Change only the temporary host fixture. No printer or live server involved.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def fixture(original):
    left,body=original.split('void fullMotion(const std::string& test) {')
    body,right=body.split('// A real host retains')
    def change(before,after,n=1):
        nonlocal body
        if body.count(before)!=n:
            raise ValueError('Different fullMotion fixture',before)
        body=body.replace(before,after)
    change('for (auto v : {0x11cdu, 0u, n, 1u}) appendU16(payload, v);',
           'appendU16(payload,0x01cd); appendU16(payload,n); payload += char(1);')
    change('n<=7','n<=8',2)
    change('burst.size()==110','burst.size()==114')
    change('burst.size()+22','burst.size()+19')
    change('arrivingDuringWait[21]','arrivingDuringWait[18]')
    change('dispatchedCommands==7 && extrusionRequests==7','dispatchedCommands==8 && extrusionRequests==8')
    # Sixty-four sync bytes followed by a single copy of every outstanding
    # original, all in the receive ring before the next foreground visit.
    start=body.index('        // Synchronization grants')
    end=body.index('        rxFeed(burst);',start)
    body=body[:start]+"""        rxFeed(std::string(64, '\\0') + burst);
        assert(UsbSerial::snapshotReceive().size==178);
"""+body[end+len('        rxFeed(burst);\n'):]
    return left+'void fullMotion(const std::string& test) {'+body+'// A real host retains'+right


def run(root):
    if not __debug__:
        raise ValueError('Assertions required')
    with tempfile.TemporaryDirectory() as work:
        tests=Path(work)/'tests'
        tests.mkdir()
        shutil.copytree(root/'Repetier',Path(work)/'Repetier')
        for src in (root/'tests').glob('serial-*'):
            if src.is_file():
                shutil.copyfile(src,tests/src.name)
        p=tests/'serial-recovery.inc'
        p.write_text(fixture(p.read_text()))
        driver=tests/'serial-protocol.py'
        # Use the same compiler, sources and includes. Run only the four
        # fullMotion scenarios. Separate processes start each case fresh.
        script=driver.read_text()
        start=script.index('        subprocess.run([str(replay), "m3904-retired-wire"]')
        cases=script.index('        for mode in ("good", "resend", "loss", "emergency"):',start)
        end=script.index('        print("Full move queue',cases)
        driver.write_text(script[:start]+script[cases:end]+'\nmain()\n')
        subprocess.run([sys.executable,'-B',str(driver)],check=True)
    print('SOLO_SERVER_WINDOW V1 6 x 19, sync 64, four cases PASS')


if __name__=='__main__':
    source,=sys.argv[1:]
    run(Path(source).resolve())
