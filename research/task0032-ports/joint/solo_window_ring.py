"""X44 PTY window at the real receiver source. CPython 3.11+, integration checkout.
Build a temporary copy of the stock serial replay. The model supplies the frames.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_window as window, solo_window_check as audit

TREES={'Repetier':'538217bce4679ced12457f3b4cce7d0ae25956a5',
       'tests':'52da9c414de63e4f1f3c85b395c64210731d337b'}

CASE=r"""
static_assert(UsbSerial::receiveCapacity==255 && UsbSerial::hostReceiveCredit==127 &&
              UsbSerial::receiveVisitLimit==127,"different transport");
static void testWindow(unsigned keep) {
    const std::string packets[]={PACKETS};
    auto frame=[&](unsigned n){return packets[n-47];};
    auto join=[&](unsigned n,unsigned last){
        std::string s;
        for(;n<=last;++n)s+=frame(n);
        return s;
    };
    auto accept=[](unsigned n){
        readReply("ok "+std::to_string(n)+"\r\n");
        auto* p=GCodeInput::peekCurrentCommand();
        assert(p && p->hasN() && p->N==n && !p->isV2());
        if(n==53 || n==54)assert(p->hasM() && p->M==105);
        else assert(p->hasG() && p->G==1);
        GCodeInput::popCurrentCommand();
    };
    rxFeed("N46 M110\n");
    readReply("ok\r\n");
    rxFeed(frame(47));
    accept(47);
    assert(checkedStream==ReplayMode::Binary);
    for(int i=0;i<2;++i){
        clockMs+=1001;
        readReply("wait\r\n");
    }
    const auto second=join(54,59);
    assert(join(48,53).size()==102 && frame(54).size()==7 && second.size()==98);
    if(keep==200){
        // The entire first window was delayed rather than lost.
        rxFeed(join(48,59));
        assert(UsbSerial::snapshotReceive().size==200);
    }else{
        assert(keep<=91);
        rxFeed(second.substr(0,98-keep));
        readReply("\r\nResend:48\r\nok\r\n");
        assert(recovery.phase()==ReplayPhase::Sending && recovery.expected()==48);
        assert(!UsbSerial::resyncPending() && !UsbSerial::available());
        assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==47);
        // No foreground visit from marker retirement through the last retry byte.
        rxFeed(second.substr(98-keep)+std::string(64,'\0')+frame(48));
        assert(UsbSerial::snapshotReceive().size==keep+83);
        if(keep+83>127){
            readReply("");
            assert(UsbSerial::snapshotReceive().size==keep+83-127);
            assert(recovery.phase()==ReplayPhase::Waiting && recovery.requests()==1);
            assert(!GCodeInput::peekCurrentCommand() && serialReceive.lastLineNumber==47);
        }
    }
    accept(48);
    assert(recovery.phase()==ReplayPhase::Healthy);
    if(keep!=200){
        assert(!UsbSerial::available());
        rxFeed(join(49,54));
    }
    for(unsigned n=49;n<=59;++n){
        accept(n);
        if(n==54 && keep!=200)rxFeed(join(55,59));
    }
    assert(!UsbSerial::available() && !GCodeInput::peekCurrentCommand());
    assert(serialReceive.lastLineNumber==59 && !GCodeInput::transportFailed());
}
"""


def run(root):
    rev=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    for path,pin in TREES.items():
        assert subprocess.check_output(['git','rev-parse',rev+':'+path],cwd=root,text=True).strip()==pin
    frames=window.commands('gap')[32:45]
    assert sha256(b''.join(frames[7:])).hexdigest()==audit.AFTER['gap']
    initializer=',\n'.join('std::string("'+''.join('\\x%02x'%x for x in f)+'",%d)'%len(f) for f in frames)
    archive=subprocess.check_output(['git','archive','--format=zip',rev,*TREES],cwd=root)
    with TemporaryDirectory() as work:
        with ZipFile(BytesIO(archive)) as files:
            files.extractall(work)
        tests=Path(work)/'tests'
        source=tests/'serial-protocol.cpp'
        s=source.read_text()
        marker='int main(int argc, char** argv) {'
        assert s.count(marker)==1 and s.count('    UsbSerial::begin();\n    if(scenario.compare(0,3,"rx-")')==1
        s=s.replace(marker,CASE.replace('PACKETS',initializer)+'\n'+marker)
        entry='    if(scenario.compare(0,3,"rx-")'
        source.write_text(s.replace(entry,'    if(scenario[0]==\'@\'){testWindow(std::stoul(scenario.substr(1)));return 0;}\n'+entry))
        # Keep the existing source extraction, hooks, flags and compiler command.
        harness=tests/'serial-protocol.py'
        s=harness.read_text()
        stop='        subprocess.run([str(replay), "m3904-retired-wire"]'
        assert s.count(stop)==1
        harness.write_text(s.split(stop)[0]+'''
        for size in [200,*range(92)]:
            subprocess.run([str(replay),"@"+str(size)],check=True,timeout=10)
main()
''')
        subprocess.run([sys.executable,'-B',str(harness)],cwd=work,check=True)
    print('V1 two delayed windows 200 B, 92 stale tails 0..91 B, replay peak 174 B PASS')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
