"""X44. Direct binary G1 ACK through the planner to the next heater service."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_column as column, wait_job_e as job

ack,pair,binary = column.ack,column.pair,job.job.binary
ENTRY,READ,HEAD,DISPATCH = 0x36408,0x1037c,0x2a02e,0x364c2
EXEC,X,ACCEPT = 0x341e8,0x26c88,0x22e3e
CASES = ('ahead','direct','single')
RX,TX = 0x526,0x62a
A16,A17 = b'ok 16\r\n',b'ok 17\r\n'
BUSY = b'busy: processing\r\n'


def sources(root):
    files = job.job.sense.sources(root)
    job.anchors(files)
    order = job.job.mesh.ordered
    order(files,'GCodeInput.cpp','if(pendingAck.pending || recovery.phase()!=ReplayPhase::Healthy)return;',
          'if ((now - serialReceive.lastBusySignal) < keepAliveIntervalMs)', 'serialReceive.lastBusySignal = now;',
          'if(admitted)commandQueue.publish();','stageAck(serialReceive.currentLineNumber);','keepAlive(NotBusy);',
          'void GCodeInput::readFromSerial()', 'readFrame();', 'serviceTransportTx();', 'readFrame();','serviceTransportTx();')
    order(files,'GCodeInput.h','keepAliveIntervalMs = 2000;')
    order(files,'Commands.cpp','void Commands::commandLoop()', 'GCodeInput::readFromSerial();',
          'GCodeInput::serviceEmergencyInput();', 'GCodeInput::dispatchDeferred()', 'Commands::executeGCode(code);',
          'GCodeInput::popCurrentCommand();','Commands::checkForPeriodicalActions(Processing);',
          'void Commands::checkForPeriodicalActions(', 'GCodeInput::keepAlive(state);',
          'recalculateZCompensation();','if(serviceTransportFailure())','const bool regulated = serviceTemperatureTick();')
    order(files,'Printer.cpp','const auto result = PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary',
          'bool Printer::queueGCodeCoordinates(', 'PrintLine::waitForFreeLine()', 'const auto result = publishGCodeMove(')
    order(files,'Motion.cpp','QueueMoveResult PrintLine::prepareQueueMove(', 'Printer::prepareDestinationSteps(',
          'p->setSegmentGeometry(', 'MotionPlanner::prepareCheckedMove(', 'bool PrintLine::waitForFreeLine()',
          'if (queue.count() < MoveQueue::capacity)', 'Commands::checkForPeriodicalActions(Processing);')
    return job.job.sense.DIGEST


class Stop(Exception):
    pass


class Probe(column.chain.prior.Hotend):
    # Isolated traces hold UDRE idle. The retry and live controls
    # instead execute the TX vector, including a final empty selection.
    active,inside = False,False

    def boundary(self,pc):
        if not self.active:
            return super().boundary(pc)
        if (self.retry and self.flag(7) and self.cy>=self.next and self.get(0xc1)&32
                and self.trace and column.chain.prior.eligible(*self.img.code[self.trace[-1][0]][1:3],True)):
            # If no byte is written the shifter timeline is unchanged.
            if self.get(0x66b)!=self.get(0x66a):
                self.next = max(self.cy+column.WRITE,self.next+column.FRAME)
            self.starts.append(self.cy)
            self.resume[self.cy+5] = pc
            self.setflag(7,False)
            self.pushreturn(pc)
            self.cy += 5
            self.pc = 4*26
            return True
        self.trace.append((pc,self.cy,self.flag(7)))
        if pc==EXEC:
            self.inside = True
        if pc==ACCEPT:
            self.inside = False
        if pc==DISPATCH:
            self.line = self.get(self.pair(16)+4,4)
        if pc==HEAD:
            self.caller = list(self.return_stack)
        if pc==self.end:
            raise Stop

    def transport(self,a):
        # The isolated planner span is independent of the TX cursor.
        if self.inside and not self.retry and self.old<40:
            assert a not in (0x524,0x525,0xc1,0xc6) and not TX<=a<0x66c

    def read(self,a):
        self.transport(a)
        # Occupancy controls use no old slot contents before the planner return.
        if self.active:
            assert not 0xc63<=a<0xc63+65*self.old
        return super().read(a)

    def write(self,a,v):
        if not self.active:
            return super().write(a,v)
        self.transport(a)
        return ack.g.base.cold_boot.linked.CPU.write(self,a,v)

    def until(self,pc,end):
        self.trace,self.cy,self.end = [],0,end
        self.setflag(7,True)
        try:
            self.run(pc,100000)
        except Stop:
            pass
        assert self.pc==end and self.flag(7)
        return self.trace

    def run_case(self,case,count,*,lag=1999,retry=False,relaxed=False,supply=0):
        if case not in CASES or type(count) is not int or count not in range(41):
            raise ValueError('Unknown motion case or queue depth')
        self.setup('first')
        self.active,self.old,self.retry,self.line = True,count,False,None
        self.next = retry
        self.starts,self.resume = [],{}
        ahead = case=='ahead'
        tail = 90 if ahead else 112
        packet = binary.packets()[2]
        x,z,e,oldX = (.2,.2,.0125,30) if ahead else (.4,.2,.025,61)
        if case=='single':
            x,z,e,oldX = 1000/152.38,1000/1280,0,1000
            packet = binary.encoded(struct.pack('<HHHHfff',0x11cd,0,17,1,1001/152.38,1/280,5880))
        assert len(packet)==22
        self.mem[RX+112:RX+134] = packet
        if ahead:
            self.mem[RX+90:RX+112] = binary.packets()[1]
        old = 63 if retry else 0 if ahead else 7
        self.mem[TX:TX+old] = (b'x'*56+A16)[63-old:]
        for a,v,w in ((0x626,134,1),(0x627,tail,1),(0x20f,16-ahead,4),(0x213,16-ahead,4),
                      (0x220,1,1),(0x4de,2,1),(0x21b,2500-lag,4),(0x4d0,1,1),(0x66a,old,1),(0x66b,0,1),
                      (0xc1,0xb8 if old else 0x98,1),(0x524,old,2),(0x6cc,1,1),(0x800,3,1),
                      (0x487,1,1),(0x488,1,1),(0xaa3,10,2),(0xa9d,1,1),(0x47e,256000,4),
                      (0x6b1,38000,4),(0x6b5,38000,4),(0x6c0,oldX,4),(0x6c8,round(z*1280),4),
                      (0x168f,count,1),(0x168e,count%40,1),(0xa39,0 if relaxed else 70,1)):
            self.put(a,v,w)
        def put(name,x,i=0):
            self.symput(name,int.from_bytes(struct.pack('<f',x),'little'),4,i*4)
        for i,k in enumerate((228570,228570,128000,1680000)):
            self.symput('Printer::maxPrintAccelerationStepsPerSquareSecond_',k,4,4*i)
        for i,v in enumerate((x,0,z,e)):
            put('Printer::moveTarget',v,i)
        put('Printer::extrusionPlanner',e)
        put('Printer::extrusionPlanner',-.5 if ahead else 0,2)
        put('Printer::axisStepsPerMM_',280,3)
        put('Printer::axisMMPerSteps_',1/280,3)
        for key,v in (('Printer::maxXYJerk_',10),('Printer::maxZJerk_',1),('Extruder::motionJerk_',12)):
            put(key,v)
        self.symput('(anonymous namespace)::supply',supply,2,4)
        self.symput('(anonymous namespace)::supply',5,1,9)
        if ahead:
            self.pushreturn(ack.g.base.RETURN)
            self.until(READ,ack.g.base.RETURN)
            assert self.get(0x627)==112 and self.get(0x16ec)==1 and self.get(0x66a)==7
        if retry:
            self.retry = False
            self.pushreturn(ack.g.base.RETURN)
            self.until(READ,ack.g.base.RETURN)
            assert self.get(0x4f0)==1 and self.get(0x627)==134
            self.retry = True
        return self.until(ENTRY,ACCEPT if 0<count<40 else ack.START)


class Watch(Probe):
    """Continue the isolated command loop with actual UDRE services through the first CLI."""
    def stream(self,phase,lag,dual):
        if (type(phase) is not int or not 0<=phase<=640 or type(lag) is not int or lag not in (1999,2000)
                or type(dual) is not bool):
            raise ValueError('Bad initial shifter phase, busy age or heating mode')
        self.dual,self.phase = dual,phase
        return self.run_case('direct',0,lag=lag)

    def until(self,pc,end):
        assert pc==ENTRY and end==ack.START
        self.retry,self.next = True,self.phase
        self.sent,self.shot = bytearray(),{}
        tr = super().until(pc,ack.g.CLI)
        self.shot[ack.g.CLI] = self.snapshot()
        return tr

    def setup(self,*args):
        if self.dual:
            ack.Controller.setup(self,*args)
        else:
            super().setup(*args)

    def boundary(self,pc):
        result = super().boundary(pc)
        if self.active and not result and pc in (ack.START,EXEC,ACCEPT,ack.g.BEGIN):
            self.shot[pc] = self.snapshot()
        return result

    def snapshot(self):
        return self.cy,self.get(0x66b),self.get(0x66a),self.get(0xc1),self.next-self.cy

    def write(self,a,v):
        if self.active and a==0xc6:
            assert self.trace[-1][0]==0x29f3c
            self.sent.append(v)
        return super().write(a,v)


def reprice(c,tr,cost):
    for (p,t,_),(q,u,_) in zip(tr,tr[1:]):
        if q==4*26:
            q,u = c.resume[u],u-5
        assert u-t==cost(p,q),(hex(p),hex(q),u-t,cost(p,q))


def streaming(img,cost,phase,lag,dual):
    c = Watch(img)
    tr = c.stream(phase,lag,dual)
    reprice(c,tr,cost)
    assert c.line==c.get(0x20f,4)==17 and c.get(0x4de)==2 and c.get(0x627)==134
    assert c.get(0x168f)==1 and c.get(0x16ec)==0
    assert c.r[24]==0 and c.r[22]==(255 if dual else 250)
    assert list(c.shot)==[EXEC,ACCEPT,ack.START,ack.g.BEGIN,ack.g.CLI]
    assert c.shot[ACCEPT][1:4]==(14,14,0x98)
    m,g,h = [c.shot[p] for p in (ack.START,ack.g.BEGIN,ack.g.CLI)]
    assert h[0]-g[0]==40
    if lag==2000:
        assert m[1:]==(19,32,0xb8,562)
        assert h[1:]==(29+dual,32,0xb8,484 if dual else 425)
        assert bytes(c.sent)==(A16+A17+BUSY)[:29+dual]
        assert c.mem[TX+14:TX+32]==BUSY
    else:
        assert m[1:4]==h[1:4]==(14,14,0x98)
        assert bytes(c.sent)==A16+A17
    # Reprice each interrupted site through return, including the empty ISR.
    ends = iter((t+5 for p,t,f in tr if p==0x29f30))
    prices = [end-t for t,end in zip(c.starts,ends,strict=True)]
    assert set(prices)=={61,74} and prices.count(74)==len(c.sent)
    assert h[0]-m[0]==(6304 if dual else 5797)+74*(h[1]-m[1])
    return dict(phase=phase,age=lag,dual=dual,start=m,cli=h,writes=len(c.sent),
                empty=prices.count(61),planner=c.shot[ACCEPT][0]-c.shot[EXEC][0])


def windows(points,end):
    """Minimum exposed foreground points, with the first 640 costs always free."""
    if type(end) is not int or not column.FRAME<end<=21000 or any(
            type(p) is not int or not 0<p<end for p in points) or any(
            a>=b for a,b in zip(points,points[1:])):
        raise ValueError('Expected ordered interior points on a long dispatch')
    if not any(t>column.FRAME for t in points):
        raise ValueError("No opportunities past the initial shifter delay")
    return _windows(tuple(t for t in points if t>column.FRAME),end)


@lru_cache(32)
def _windows(points,end):
    def mode(span):
        missed = ack.missed(points,42,span)
        # 42 spans of even the shorter kind cover an entire dispatch here.
        last = next(n for n,v in enumerate(missed) if v<=column.bound(end,n,'mixed')[1])-1
        if last<0:
            raise ValueError("Insufficient planner span")
        return dict(through=last,at14=missed[14],at21=missed[21],
                    slack=missed[last]-column.bound(end,last,'mixed')[1],
                    next=missed[last+1]-column.bound(end,last+1,'mixed')[1])
    return [mode(span) for span in column.SPAN]


def host_bound():
    # Normal five-frame sender. Epoch here is the completion of N17.
    # After the ACK17 publication at p >= epoch, allow LF15 to remain
    # in UDR for up to another two complete frame periods.
    f = column.FRAME
    t = 10000+3*22*f
    n20,n21 = 3*22*f,4*22*f
    assert 3*f<2*22*f
    for extra in (0,1,10000,n21):
        p = t+extra
        limit = max(t+2*22*f,p+3*f)+22*f
        rows = job.host(p+2*f,limit-f)
        assert [x[0] for x in rows]==list(range(15,22))
        assert rows[2][2]==t and rows[4][2]==t+2*22*f
        assert rows[5][2]==rows[6][1]==limit<=p+n20
        assert rows[6][2]<=p+n21
    return n20,n21


def record(img,cost,case,count,**kw):
    c = Probe(img)
    tr = c.run_case(case,count,**kw)
    k, = [i for i,(p,t,o) in enumerate(tr) if p==HEAD]
    t0 = tr[k][1]
    assert c.get(0x627)==134 and not c.get(0x4f0) and c.get(0xc1)==0xb8
    reprice(c,tr,cost)
    path = dict(own=c.cy-t0,points=len(list(ack.eligible(img,tr[k:-1]))))
    if kw.get('retry'):
        assert c.line is None and c.caller==[0x364da,0x9ed0,0x70f0,0xd434]
        assert c.return_stack==[0x364da,0x9ed8,0x70e4] and c.get(0x16ec)==1
        assert c.get(0x66a)==6 and c.get(0x66b)==7 and c.mem[TX+63:TX+64]+c.mem[TX:TX+6]==A17
        assert path==dict(own=180,points=94)
        assert len(c.starts)==7 and c.starts[-1]+74<t0
        return dict(**path,starts=c.starts),None
    assert c.caller==[0x3640c,0x10498,0xd434] and c.line==(16 if case=='ahead' else 17)
    assert c.get(0x21b,4)==(2500 if kw.get('lag')==2000 else 501)
    data = A16+A17+(BUSY if kw.get('lag')==2000 else b'')
    assert c.get(0x66a)==len(data) and c.mem[TX:TX+len(data)]==data
    pcs = [p for p,t,f in tr]
    assert pcs.index(HEAD)<pcs.index(DISPATCH)<pcs.index(EXEC)<pcs.index(0x22202)
    if count==40:
        assert c.return_stack==[0x364c6,0x344b2,0x22222,0x9ed8,0x70e4]
        assert X not in pcs and c.get(0x168f)==40
        return path,None
    if not count:
        assert c.return_stack==[0x364e4,0x9ed8,0x70e4]
        assert c.get(0x168f)==(5 if kw.get('relaxed') else 1)
    else:
        assert c.return_stack==[0x364c6,0x3461a] and c.get(0x168f)==count
    slot = 0xc63+65*(4 if kw.get('relaxed') else count)
    assert (c.get(slot+4,4),c.get(slot+16,4))==dict(direct=(30,4),ahead=(31,3),single=(1,1))[case]
    if case=='single' and count==1:
        assert c.get(slot+2)==3 and c.get(slot+52,2)==42
    i,j = pcs.index(EXEC),pcs.index(ACCEPT)
    assert pcs[i:j].count(X)==3 and ack.START not in pcs[i:j]
    own = tr[j][1]-tr[i][1]
    pts = [t-tr[i][1] for t in ack.eligible(img,tr[i:j])]
    return path,(own,len(pts),windows(pts,own))


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    lower = [ack.shortest(img,v,irq['target']) for v in (17,21,22,23,25)]
    assert lower==[149,121,232,80,66]
    assert img.symbols['Commands::executeGCode(GCode*)']==EXEC and img.symbols['GCodeInput::readFromSerial()']==READ
    assert img.find('Printer::prepareDestinationSteps(')==X and img.find('Extruder::manageTemperatures()')==ack.START
    assert img.find('PrintLine::waitForFreeLine(')==0x22202
    assert img.find('MotionPlanner::prepareCheckedMove(')==0x20e7c
    assert img.code[HEAD-4][1:3]==('sts',('0x066A','r25'))
    assert img.code[ACCEPT-4][1:3]==('call',('0x20e7c',))
    samples = [streaming(img,cost,phase,lag,dual) for phase,lag,dual
               in product((1,320,640),(1999,2000),(False,True))]
    controls = {kind:record(img,cost,'direct',n,**params)[0] for kind,n,params in (
        ('full',40,{}),('retry',0,{'retry':480}),('busy',0,{'lag':2000}))}
    rows = {}
    for case in CASES:
        table = []
        for count in range(40):
            path,row = record(img,cost,case,count)
            if not count:
                empty = path
            table.append(row)
        warmup,row = record(img,cost,case,0,relaxed=True)
        table.append(row)
        low = min(r[0] for r in table)
        fewest = min(r[1] for r in table)
        bounds = []
        for i in range(len(column.SPAN)):
            by_case = [r[2][i] for r in table]
            thresholds = [r['through'] for r in by_case]
            limit = min(thresholds)
            first = by_case[thresholds.index(limit)]
            bounds.append(dict(through=limit,slack=first['slack'],next=first['next'],
                               at14=min(r['at14'] for r in by_case),at21=min(r['at21'] for r in by_case)))
        rows[case] = dict(empty=empty,warmup=warmup,minimum=low,points=fewest,
                          bounds=bounds,cases=len(table))
    wall = min(row['minimum']+min(lower)*row['bounds'][0]['at14'] for row in rows.values())
    host = host_bound()
    assert [row['minimum'] for row in rows.values()]==[17407,17378,19693]
    assert [[v['through'] for v in row['bounds']] for row in rows.values()]==[[25,26],[25,26],[28,30]]
    assert controls['full']==dict(own=2732,points=1507)
    assert wall==345332>max(host)
    return dict(rows=rows,controls=controls,wall14=wall,host=host,samples=samples)


def check(root,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Use active assertions')
    digest = sources(Path(root).resolve())
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {ENTRY,READ,HEAD,DISPATCH,ACCEPT,X,0x9ecc,ack.START}<=set(pcs)
    return dict(builds=list(pair.ORDER),source=digest,perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,prepared=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
