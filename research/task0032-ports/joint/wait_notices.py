"""X44. Conditional status bounds between the publications of ACK15 and ACK269."""
from functools import lru_cache
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_replyspace as room

gap,flow,tx,pair = room.gap,room.flow,room.tx,room.pair
FIRST,LAST = 15,269
LINES = range(FIRST,LAST+1)
PERIOD,MASK = 64*256,0xffffffff
MS,FRAC = 0x4a9,0x4a8
DATA,BUSY = gap.SERIAL+8,gap.SERIAL+12
FAILED = 0xf152
WAIT = b'wait\r\n'
STATES = (b'',room.NOTICE,b'busy: paused for user interaction\r\n',
          b'busy: heating\r\n',b'busy: calibration\r\n')


def ms_upper(cycles):
    """Timer0 in normal mode. Include one unserviced flag at the first sample."""
    if type(cycles) is not int or cycles<0:
        raise ValueError('Expected a nonnegative elapsed cycle count')
    services = 1+(cycles+PERIOD-1)//PERIOD
    return (128*services+124)//125


def limits():
    rows = {}
    for name,threshold in (('partialTimeout',201),('wait',1001),('busy',2000)):
        first = (125*threshold-124+127)//128
        safe = (first-2)*PERIOD
        assert ms_upper(safe)<threshold<=ms_upper(safe+1)
        rows[name] = dict(threshold=threshold,firstPossibleServices=first,safeCycles=safe)
    return rows


def wire_bounds(m110,packets,acks):
    """Sufficient model-cycle conditions for completed healthy V2 histories.

    Use the last RX byte of each input and the final LF of each ACK. These are
    end times, not start or publication times. Validate only the order used here.
    """
    if type(m110) is not int or m110<0:
        raise ValueError('Expected a nonnegative M110 completion time')
    rx,lf = {FIRST-1:m110},{}
    for n in LINES:
        if n not in packets or n not in acks:
            raise ValueError('Missing packet or ACK')
        p,a = packets[n],acks[n]
        if (type(p) is not int or type(a) is not int or not rx[n-1]<p<a
                or (n>FIRST and lf[n-1]>=a)):
            raise ValueError('Bad packet or ACK completion time')
        rx[n],lf[n] = p,a

    def peak(width,lookback):
        totals = {n:lf[n+width]-rx[n-lookback] for n in range(FIRST,LAST-width+1)}
        first = max(totals,key=totals.get)
        cycles = totals[first]
        return dict(first=first,last=first+width,cycles=cycles,msUpper=ms_upper(cycles))

    # The data timestamp can predate the final byte of n. A busy emitted
    # after publication of ACK n cannot predate that byte.
    adjacent,five = peak(1,1),peak(5,0)
    return dict(adjacent=adjacent,five=five,noWait=adjacent['msUpper']<=1000,
                noPartialTimeout=adjacent['msUpper']<=200,oneBusy=five['msUpper']<2000)


def sources(root):
    digest = room.pre.sources(root)
    files = flow.job.sense.sources(root)
    order = flow.job.mesh.ordered
    order(files,'GCode.h','enum FirmwareState { NotBusy = 0,','Processing,','Paused,',
          'WaitHeater,','Calibrating };')
    order(files,'GCodeInput.cpp','struct PendingAck','line=n;pending=true;return true;',
          'pending=false;return true;', 'static void stageAck(', 'if(!pendingAck.stage(line))',
          'void GCodeInput::keepAlive(','if(pendingAck.pending || recovery.phase()!=ReplayPhase::Healthy)return;',
          'millis_t now = HAL::timeInMilliseconds();','if (state != NotBusy)',
          'if ((now - serialReceive.lastBusySignal) < keepAliveIntervalMs)',
          'PSTR("busy: paused for user interaction")','PSTR("busy: heating")',
          'PSTR("busy: calibration")','PSTR("busy: processing")','serialReceive.lastBusySignal = now;',
          'void GCodeInput::requestResend(', 'recovery.fault(', 'discardUnadmittedFrame();',
          'if(admitted)commandQueue.publish();','stageAck(serialReceive.currentLineNumber);',
          'keepAlive(NotBusy);','void GCodeInput::readFrame()', 'commandQueue.full()',
          'keepAlive(Processing);','return;', 'const millis_t now = HAL::timeInMilliseconds();',
          'if (!HAL::serialByteAvailable() && recovery.phase()==ReplayPhase::Healthy)',
          'const millis_t idleTime = now - serialReceive.timeOfLastDataPacket;',
          'frame.length > 0) && idleTime > 200)', 'requestResend();',
          'else if (commandQueue.empty() && idleTime > 1000)', 'Com::printFLN(Com::tWait);',
          'serialReceive.timeOfLastDataPacket = now;', '!HAL::serialByteAvailable())',
          'serialReceive.timeOfLastDataPacket = now;', 'HAL::serialReadByte();',
          'processFrame(commandQueue.writeSlot());','return;','void GCodeInput::readFromSerial()',
          'if(!pendingAck.pending &&', 'readFrame();','serviceTransportTx();')
    assert files['GCodeInput.cpp'].count('lastBusySignal')==3
    assert sum(f.count('keepAlive(NotBusy)') for f in files.values())==2
    order(files,'UsbSerial.cpp','void UsbSerial::write(uint8_t byte)', 'while(next==tx_.tail)',
          'blockingTxFailed_=true;', 'tx_.head = next;', 'bool UsbSerial::tryWriteSpan(',
          'if (count > free) return false;', 'tx_.head = head;')
    order(files,'GCodeInput.h','static void requestResend(bool replayable=false);')
    order(files,'ResendPolicy.h','void fault(', 'if (!replayable) { fatal(Cause::Unreplayable); return; }')
    order(files,'Communication.cpp','FSTRINGVALUE(Com::tWait, "wait")')
    order(files,'Commands.cpp','enum FirmwareState state = NotBusy;', 'checkForPeriodicalActions(state);',
          'void Commands::checkForPeriodicalActions(', 'if (state != NotBusy)',
          'GCodeInput::keepAlive(state);', 'if (state == NotBusy &&', 'GCodeInput::readFromSerial();',
          'if (state == WaitHeater)', 'Commands::printTemperatures();','loopFeatures();',
          'void Commands::printTemperatures(', 'if ((now - lastTemperatureSignal) > 1000)',
          'void Commands::setFanSpeed(', 'if (HAL::partFanSpeed() == speed)',
          'Com::printFLN(Com::tFanspeed,')
    order(files,'GCodeThermal.cpp','void reportTemperature(', 'Commands::printTemperatures(com->hasX());')
    order(files,'Extruder.cpp','Com::printF(Com::tTargetExtr,','Com::printFLN(Com::tTargetBedColon,')
    order(files,'Printer.cpp','if (!Extruder::allHeatersCalibrated())',
          'PSTR("Error: PID tune required before printing")','bool Printer::queueGCodeCoordinates(',
          'PSTR("G0/1: invalid motion value")','if (!bedCalibrationReady())',
          'if (!areAxisHomed())','PSTR("G0/1: invalid transformed position")',
          'PSTR("G0/1: invalid prepared motion")')
    order(files,'GCodeCommands.cpp','case 1: queueLinearMove(com); break;')
    order(files,'GCodeMotion.cpp','if (isMovingAllowed() && Printer::queueGCodeCoordinates(com))')
    order(files,'RF.cpp','void handleStartStandby(', 'if (active())',
          'Printer::inactivity.heatTimeoutExpired(now)', 'Extruder::setTemperatureForExtruder(0, h);',
          'Printer::inactivity.stepperTimeoutExpired(now)', 'Commands::setFanSpeed((uint8_t)0);',
          'handleStrainGaugeFeatures(uTime);','bool isMovingAllowed()',
          'if (!Printer::movementUnlocked())','if (isAnyScanRunning())','return true;')
    order(files,'PressureFeatures.cpp','if (pauseDue && protection.pauseEnabled())',
          'if (protection.checkPause(', 'PSTR("Warning: pressure pause [digits]: ")')
    order(files,'HAL.h','typedef uint32_t millis_t;', 'timeInMilliseconds()', 'return millis();')
    order(files,'HAL.cpp','void HAL::setupTimer()', 'TCCR0B = _BV(CS01) | _BV(CS00);')
    order(files,'AvrClock.cpp','F_CPU == 16000000UL','ISR(TIMER0_OVF_vect)',
          'uint32_t ms = elapsedMs + 1;', 'uint8_t f = remainder + 3;', 'if (f >= 125)',
          'f -= 125;', '++ms;', 'remainder = f;', 'elapsedMs = ms;', 'unsigned long millis()',
          'ATOMIC_BLOCK(ATOMIC_RESTORESTATE)', 'result = elapsedMs;')
    flow.geometry()
    for n in LINES:
        i = n-14
        assert flow.PACKETS[n]==flow.job.binary.encoded(
            struct.pack('<HHHHfff',0x11cd,0,n,1,i/5,i/80,5880))
    return digest


def timer(img,cycles):
    prices = set()
    for f in range(125):
        c = room.Trial(img)
        c.setup(16,0,22)
        c.put(MS,MASK,4)
        c.put(FRAC,f)
        c.setflag(7,False)
        c.pushreturn(tx.w.RETURN)
        try:
            c.run(4*23)
        except gap.boot.Done:
            pass
        assert c.pc==tx.w.RETURN and c.sp==0x21ff and not c.return_stack and c.flag(7)
        for (p,t,_),(q,u,_) in zip(c.trace,c.trace[1:]):
            assert u-t==cycles(p,q)
        assert c.trace[-1][0]==0xa6fe and c.cy-c.trace[-1][1]==5
        assert (c.get(MS,4),c.get(FRAC))==divmod(f+3,125)
        prices.add(c.cy+5)
    return sorted(prices)


def probes(img,cycles,now):
    def setup(age,count=0,partial=0,feed=False):
        c = room.Trial(img)
        c.setup(16,partial,22,count=count,tail=7,deadline='idle')
        if not feed:
            c.put(gap.RX_HEAD,c.get(gap.RX_TAIL))
        c.put(MS,now,4)
        c.put(DATA,(now-age)&MASK,4)
        c.put(BUSY,(now-2000)&MASK,4)
        return c

    def output(c,expected):
        assert c.get(tx.TAIL)==7 and c.get(tx.HEAD)==7+len(expected)
        assert c.get(room.PUBLISHED,2)==7+len(expected)
        assert bytes(c.mem[tx.RING+7:tx.RING+7+len(expected)])==expected

    for age in (1999,2000):
        before = (now-age)&MASK
        notice = room.NOTICE if age==2000 else b''
        after = now if notice else before
        # The real admission executes keepAlive(NotBusy) with a staged ACK.
        c = setup(1,feed=True)
        c.put(BUSY,before,4)
        c.call(gap.PUMP,cycles)
        assert any(p==room.KEEP for p,_,_ in c.trace)
        assert c.get(DATA,4)==now and c.get(BUSY,4)==before
        assert c.get(gap.QUEUE+92)==1 and not c.get(room.PENDING)
        output(c,room.pre.A16)
        c.call(room.KEEP,cycles,1)
        assert c.get(BUSY,4)==after
        output(c,room.pre.A16+notice)
        # Full command FIFO: Processing without inspecting an idle RX.
        c = setup(1001,count=2)
        c.put(BUSY,before,4)
        c.call(gap.PUMP,cycles)
        assert c.get(DATA,4)==(now-1001)&MASK and c.get(BUSY,4)==after
        output(c,notice)

    for age in (1000,1001):
        for count in (0,1):
            c = setup(age,count)
            c.call(gap.PUMP,cycles)
            wait = WAIT if age>1000 and not count else b''
            output(c,wait)
            assert c.get(DATA,4)==(now if wait else (now-age)&MASK)
            # A wait does not renew the processing timer.
            c.call(room.KEEP,cycles,1)
            output(c,wait+room.NOTICE)
            c.call(room.KEEP,cycles,1)
            output(c,wait+room.NOTICE)

    for age in (200,201,1001):
        c = setup(age,partial=3)
        c.call(gap.PUMP,cycles)
        output(c,b'')
        assert c.get(gap.FRAME)==(3 if age==200 else 0)
        assert not c.call(room.DEFER,cycles)
        assert c.call(FAILED,cycles)==int(age>200)

    for state,text in enumerate(STATES):
        c = setup(1)
        c.call(room.KEEP,cycles,state)
        output(c,text)
        assert c.get(BUSY,4)==now
    return dict(processing=len(room.NOTICE),wait=len(WAIT),combined=len(WAIT+room.NOTICE),
                stagedAckRenewsBusy=False,states=[len(s) for s in STATES])


def evaluate(root,values):
    _,img,ins,irq,edge = values
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    for name,p in (('GCodeInput::keepAlive(FirmwareState)',room.KEEP),
                   ('GCodeInput::readFromSerial()',gap.PUMP),('GCodeInput::dispatchDeferred()',room.DEFER),
                   ('GCodeInput::transportFailed()',FAILED),
                   ('__vector_23',0xa69e),('millis',0x8b54)):
        assert img.symbols[name]==p
    assert img.addr('(anonymous namespace)::elapsedMs')==MS
    assert img.addr('(anonymous namespace)::remainder')==FRAC
    assert img.addr('(anonymous namespace)::pendingAck')+4==room.PENDING
    assert img.addr('UsbSerial::txPublished_')==room.PUBLISHED
    prices = timer(img,cycles)
    rows = [probes(img,cycles,now) for now in (12345,0)]
    assert rows[0]==rows[1]
    return dict(clockPrices=prices,residues=125,rollover=True,**rows[0])


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Need active assertions and four images')
    root = Path(root).resolve()
    digest = sources(root)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    per,pcs = rows[0]
    assert {room.KEEP,room.DEFER,gap.PUMP,gap.HEAD,0xa69e,0x8b54}<=set(pcs)
    return dict(source=digest,builds=list(pair.ORDER),perImage=per,distinctFetchedAddresses=len(pcs),
                limits=limits(),adjacent=LAST-FIRST,five=LAST-FIRST-4,first=FIRST,last=LAST,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
