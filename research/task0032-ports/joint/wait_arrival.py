"""X44. Relate the first N21 reads to queued motion and the heater visit after ACK17."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import wait_wireprefix as wire, wait_readyline as ready
from joint import wait_replyspace as room, wait_occupancy as slots

PINS = {
    'readyline':'524804b31614d2d6f3368dc4e0f52d559519e6a7127cb47f72231240bfe01814',
    'wireprefix':'1c4fa0f0e40425b7d7413803375f04347da3215336a1ec3b1b2945447d486258',
    'replyspace':'b0e78107b868a0f733276cb4d80b7e2bb06c32486d8e4e401971ff235be1c627',
    'occupancy':'7d98eeb90b925bc763b63238fe294d818366a8807d215b8349d28f61b6c39fff',
    'live':'0858e32d3c98708926ac6a6bb5130c851320b2f1f92ee7d284fcf831831d377e',
    'job':'8b8ff4f3c9b783cdfc239978a9d1f068be3f9797dbe4f392ae869164826e332c'}
FRAME,DETECT = wire.FRAME,608


def anchors(files):
    order = wire.flow.job.mesh.ordered
    order(files,'Configuration.h','#define GCODE_BUFFER_SIZE                   2')
    order(files,'GCodeInput.cpp','class CommandQueue','return count_ >= GCODE_BUFFER_SIZE;',
          'return empty() ? nullptr : &slots_[read_];','void publish()', '++count_;',
          'void retireFront()', '--count_;','if(admitted)commandQueue.publish();',
          'stageAck(serialReceive.currentLineNumber);','return commandQueue.front();',
          'commandQueue.retireFront();','void GCodeInput::readFrame()','if (commandQueue.full()',
          'processFrame(commandQueue.writeSlot());','admittingFrame = false;','return;')
    order(files,'Commands.cpp','void Commands::commandLoop()','if(DiagnosticHistory::activeUnit())',
          'if(terminal) {','GCodeInput::readFromSerial();','return;',
          'GCodeInput::readFromSerial();','GCodeInput::serviceEmergencyInput();',
          'if (!blocked && (hostScan || GCodeInput::dispatchDeferred()))',
          'GCode* code = GCodeInput::peekCurrentCommand();','if (!blocked && deferHostForPanel(code))',
          'Commands::executeGCode(code);','GCodeInput::popCurrentCommand();',
          'Commands::checkForPeriodicalActions(Processing);','enum FirmwareState state = NotBusy;',
          'Commands::checkForPeriodicalActions(state);','void Commands::checkForPeriodicalActions(',
          'if (Printer::startLine.active() || Printer::printJob.completionActive())',
          'GCodeInput::readFromSerial();','const bool regulated = serviceTemperatureTick();',
          'if (state == NotBusy && (regulated ||','GCodeInput::readFromSerial();')
    order(files,'GCodeCommands.cpp','void Commands::executeGCode(GCode* com)',
          'if (com->hasG())','GCodeCommands::dispatchMotion(com);')
    order(files,'Motion.h','FLAG_WARMUP = 1;', 'FLAG_REPEAT = 32;','FLAG_REPEAT_DONE = 64;',
          'FLAG_BLOCKED = 128;', 'flags |= FLAG_BLOCKED;', 'flags &= ~FLAG_BLOCKED;')
    order(files,'Motion.cpp','p->setQueueTaskId(QueueTask::None);','p->flags = (mode ==',
          'if (warmup) PrintLine::publishWarmup();','void PrintLine::publishWarmup()',
          'p->setQueueTaskId(QueueTask::None);','p->flags = FLAG_WARMUP;')
    order(files,'MotionPlanner.cpp','newest.unblock();')
    assert all('.block()' not in body and '->block()' not in body for body in files.values())
    calls = {name:text.count('GCodeInput::readFromSerial();') for name,text in files.items()
             if 'GCodeInput::readFromSerial();' in text}
    assert calls=={'Commands.cpp':6,'PrintJob.cpp':2}
    order(files,'PrintJob.cpp','case Phase::BrakingOutput:', 'GCodeInput::readFromSerial();',
          'case Phase::DrainingOutput:', 'GCodeInput::readFromSerial();')


def dispatch(ahead,late,*,deferred=False,full=False):
    """Minimum completed movement publication before the next regular heater visit."""
    if any(type(x) is not bool for x in (ahead,late,deferred,full)) or (ahead and late):
        raise ValueError('NotBusy requires an empty command FIFO before admission')
    # N17 was accepted in order. With two command slots the only possible
    # earlier command still waiting for the foreground is N16.
    finished = 15 if ahead else 16
    if not (late or deferred or full):
        finished += 1
    return finished


def cutoff(t,length):
    """Completed frames and forced UDR retirements strictly before t."""
    if type(t) is not int or type(length) is not int or length<1:
        raise ValueError('Need an integral deadline and positive packet size')
    done = wire.strict(t,length)
    started = wire.strict(t+DETECT,length)
    # A new start leaves at most two unread predecessors for a clean prefix.
    return done,max(0,done-3,started-3)


def receiver(root,start):
    """Latest admissible reads. Remove one, then exercise the simultaneous cases."""
    cls = wire.plan.ack.g.receiver(root)
    packet = wire.flow.PACKETS[21]
    assert len(packet)==22 and packet[:5]==bytes.fromhex('cd11000015')
    frames = [(i*FRAME-DETECT,i*FRAME,b) for i,b in enumerate(packet,1)]
    done,needed = cutoff(start,len(packet))
    assert (start,done,needed)==(5908,9,7)
    last = frames[needed+2][0]
    assert last==5792 and last<start<frames[needed+2][1]
    cases = []
    for order in (False,True):
        for delta in (-1,0,1,None):
            rx = cls(frames,peripheral_first=order)
            for i in range(needed):
                if i==needed-1 and delta is None:
                    break
                edge = frames[i+3][0]+(-1 if i<needed-1 else delta)
                assert rx.begin_read(edge-1,edge)==packet[i]
                rx.advance(edge)
            rx.advance(start-1)
            lose = delta is None or delta==1 or (delta==0 and order)
            assert [r['id'] for r in rx.reads]==list(range(needed-int(delta is None)))
            assert rx.dropped==([(last,8)] if lose else [])
            assert rx.max_fifo==2
            cases.append(dict(peripheralFirst=order,delta=delta,reads=len(rx.reads),loss=lose))
    return dict(completed=done,requiredReads=needed,latestSeventh=last,cases=cases)


def ranges():
    """Apply the two-slot argument at ACK n to G1 n-1 and packet n+4."""
    # The additional text bound here is per sliding five-reply window.
    # Per credit the looser, independent 18-byte bound is sufficient.
    entries = []
    for plain,status in zip(wire.chain(0)[1:],wire.chain(18)[1:],strict=True):
        n = status['line']+1
        assert plain['packet']==status['packet']==n+4
        # N15 may leave up to eleven bytes including M110. From N20 on,
        # the LF freeing this input has left the software ring.
        demand = (11+7*(n-15) if n<20 else room.window(n))+18
        assert demand<=63
        assert plain['end']>0 and status['bytes']>=4
        entries.append((n,demand,slots.ceiling(n-15),status['bytes'],status['start']))
    assert [r[0] for r in entries]==list(range(17,270))
    early = [r for r in entries if r[2]<slots.CAP]
    assert len(early)==34 and early[-1][0]==50
    assert min(r[4] for r in early)==4338
    return dict(lines=len(entries),noWaitByCount=len(early),through=early[-1][0],
                maximumWithNotice=max(r[1] for r in entries),earlyMinimum=min(r[3] for r in early),
                earlyMargin=min(r[4] for r in early)-5*FRAME,
                atLeastFiveWithSpace=sum(r[3]>=5 for r in entries),
                atLeastFourWithSpace=sum(r[3]>=4 for r in entries),
                perLine=wire.digest(entries))


def run_report(name,args):
    raw = subprocess.check_output([sys.executable,'-B',HERE/f'wait_{name}.py',*args])
    if sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError('Different report: '+name)
    return json.loads(raw)


def run(source,observer,progress,images,cache,fresh=False):
    if not __debug__ or len(images)!=4:
        raise ValueError('Active assertions and all four X44 images required')
    source,observer,progress,cache,*images = [Path(i).resolve() for i in
                                              (source,observer,progress,cache,*images)]
    source_files = wire.flow.job.sense.sources(source)
    anchors(source_files)
    args = [source,observer,progress,*images,'--cache',cache]
    if fresh:
        args.append('--fresh')
    line = run_report('readyline',args)
    jobs = {'wireprefix':[source,observer,*images],'replyspace':[source,*images],
            'live':[source,*images,'--jobs','2'],'job':[source],'occupancy':[source]}
    with ThreadPoolExecutor(2) as pool:
        futures = {k:pool.submit(run_report,k,a) for k,a in jobs.items()}
        reports = {k:f.result() for k,f in futures.items()}
    w,r,q,j = (reports[k] for k in ('wireprefix','replyspace','occupancy','job'))
    live = reports['live']
    assert live['builds']==line['builds'] and live['reference']['path']==j
    assert live['pair']==['0xec26','0xe438'] and live['occupied'] and live['firstGapOnly']
    assert live['linked']['openings'][:2]==[169,171]
    assert live['prices']['common']==10196 and live['prices']['tx']['84']['firstReturn']==568
    assert w['builds']==r['builds']==line['builds']
    assert w['source']==r['source']==q['source']==line['source']
    assert w['creditflow']==ready.bundle.PINS['creditflow']
    p = ready.bundle.batch.read('preheat',(cache/'preheat.json').read_bytes())['perImage']
    a = w['profiles']['18']['first'][1]
    assert (a['packet'],a['edges'],a['depth'])==(21,q['earlyX'][1],25)
    assert a['window']==26 and a['fiveBy']==30
    assert a['start']-5*FRAME==2708
    occupancy = [x['before'] for x in q['prefix'][1:3]]
    assert occupancy==[5,6] and max(occupancy)<q['capacity']
    assert [row['fits'] for row in r['perImage']['cases']]==[True,True,True,False]
    assert r['perImage']['cases'][1]['ack17']==61
    assert [p['controls'][k]['own'] for k in ('retry','full')]==[180,2732]
    executed = {k:dispatch(k=='ahead',k=='late') for k in ('ahead','direct','late')}
    assert min(executed.values())==16 and q['earlyX'][1:3]==[31,30]
    assert j['n21']['movableDown']==0 and j['n21']['settledUp']==32<j['afterPulseRequired']-1
    return dict(builds=w['builds'],source=w['source'],reports=PINS,
                preheat=ready.bundle.batch.PINS['preheat'],publishedThrough=executed,
                beforePlanning=occupancy,extension=ranges(),rx=receiver(source,a['start']),wireMargin=a['start']-5*FRAME,
                occupiedPair=live['pair'],firstReturn=568,commonPhases=10196,firstGapOnly=True,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False,unconditionalPairReduction=0)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('progress')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',required=True)
    parser.add_argument('--fresh',action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(**vars(args)),sort_keys=True))
