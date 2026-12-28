"""Compare the source decision before and after the two idle interrupt openings."""
from pathlib import Path
import subprocess
import sys
import tempfile
from solo_advance_cache import replace

HEADER=r'''
#include <cassert>
#include <cstdio>
static int state,afterFirst,afterSecond,events;
static bool bit(int n) {return (state>>n)&1;}
static void event(int n) {events=events*10+n;}
static void open(int n) {event(n);state=n==1?afterFirst:afterSecond;}
struct Job {bool machineFaulted(){return bit(0);} bool stopBraking(){return bit(1);}};
struct Pause {bool allowsQueueAdvance(){return bit(2);}};
struct Output {void onIdleTick(){event(3);}};
namespace Printer {Job printJob; Pause pause; Output extrusionOutput;}
namespace PrintLine {
bool directMoveActive(){return bit(3);}
bool hasActiveQueuedMove(){return bit(4);}
bool hasLines(){return bit(5);}
}
namespace StepExecutor {
bool queuedMotionMoving(){return bit(6);}
bool needCmpWait(){return bit(7);}
void suspendQueuedEnergy(){event(4);}
void stepSlowedZCompensation(){event(bit(0)?8:5);}
int performQueueMove(){event(6);return 1;}
int performDirectMove(){event(7);return 2;}
}
'''
CHECK=r'''
int main(){
    unsigned count=0;
    for(int s=0;s<128;++s)
    for(int a=0;a<2;++a)
    for(int b=0;b<256;++b){
        afterFirst=a; afterSecond=b;
        state=s; events=0;
        const int expected=baseline();
        const int trace=events;
        state=s; events=0;
        assert(candidate()==expected && events==trace);
        ++count;
    }
    printf("%u dispatch comparisons passed\n",count);
}
'''


def section(path,name):
    text=(path/'HAL.cpp').read_text()
    start='        const bool directActive = PrintLine::directMoveActive();'
    stop='\n    }\n    // One final compare commit'
    assert text.count(start)==text.count(stop)==1
    body=text[text.index(start):text.index(stop)]
    assert body.count('asm volatile(')==2
    for i,n in enumerate((2,5),1):
        site='asm volatile("sei'+r'\n\tnop'*n+r'\n\tcli" ::: "memory");'
        body=replace(body,site,f'open({i});')
    return 'int '+name+'(){ int delay=3000;\n'+body+'\n return delay; }\n'


def check(old,new):
    a=section(old,'baseline')
    b=section(new,'candidate')
    stale=replace(b,'bool reuseDecision = false;', 'bool reuseDecision = ordinary;')
    staleStop=replace(b,'if (healthy && !ordinary && StepExecutor::queuedMotionMoving())',
                        'if (healthy && !ordinary && !Printer::printJob.stopBraking() && StepExecutor::queuedMotionMoving())')
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/'probe.cpp'
        exe=Path(work)/'probe'
        for fragment in (b,stale,staleStop):
            source.write_text(HEADER+a+fragment+CHECK)
            subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            str(source),'-o',str(exe)],check=True)
            test=subprocess.run([exe],cwd=work,capture_output=True,text=True)
            if fragment==b:
                assert test.returncode==0 and test.stdout.startswith('65536 '),test
                print(test.stdout.strip())
            else:
                assert test.returncode!=0 and 'candidate()==expected' in test.stderr,test
                print('stale idle decision rejected' if fragment==stale else 'lost braking decision rejected')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checkout/Repetier and local-build/source/Repetier')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
