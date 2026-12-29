"""X44. Which idle lead releases can actually re-arm Timer0 A?"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
from pathlib import Path
import json
import re
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import timer_retire, wait_return, wait_vacant as empty, wait_writers as writers

clear,pair,hand = empty.clear,empty.c.pair,empty.c.release.hand
WRITERS = '33a6f2ac7bf9618a754c836c4c408342abf6fbcb99f4512cf56770abfb19ed26'


def direct(files):
    """Check all production callers, including the pause helper. No expression inference."""
    def calls(name):
        for file,body in files.items():
            for match in re.finditer(r'\b'+name+r'\s*\(',body):
                tail = body[match.end():]
                if tail.startswith(('int32_t ','const int32_t ','Phase ')):  # definitions and declarations
                    continue
                depth = 1
                for i,s in enumerate(tail):
                    depth += int(s=='(')-int(s==')')
                    if not depth:
                        yield file,''.join(tail[:i].split())
                        break
                else:
                    raise AssertionError('Incomplete argument list')
    guards = sorted(calls('prepareDirectMove'))
    assert guards==[('Motion.cpp','steps,false,feedrate,stop'),
                    ('PanelMotion.cpp','steps,true,speed,GuardedStop::Normal,true'),
                    ('Printer.cpp','steps,false')]
    offset = sorted(calls('offsetRelativeStepsCoordinates'))
    assert offset==[('Extruder.cpp','dx,dy,0,0'),
                    ('Homing.cpp','x?offset:0,x?0:offset,0,0,DirectMoveMode::Homing'),
                    ('PrintJob.cpp','0,0,0,-lroundf(steps),DirectMoveMode::DeferredExtrusion'),
                    ('PrintPause.cpp','0,0,0,steps'),
                    ('PrintPause.cpp','0,0,0,steps,DirectMoveMode::DeferredExtrusion'),
                    ('PrintPause.cpp','x,y,z,e')]
    move = list(calls('moveWhile'))
    assert move==[('PrintPause.cpp',s) for s in (
        'Phase::Retracting,0,0,0,-retractSteps','Phase::Parking,0,0,steps[Z_AXIS],0',
        'Phase::Parking,steps[X_AXIS],steps[Y_AXIS],0,0',
        'Phase::Returning,stepsToReturn(X_AXIS),stepsToReturn(Y_AXIS),0,0',
        'Phase::Returning,0,0,stepsToReturn(Z_AXIS),0','Phase::Returning,0,0,0,extruderReturnSteps_')]
    order = writers.wait_forward.mesh.ordered
    order(files,'Printer.cpp','const int32_t steps[4] = {dx, dy, dz, de};',
          'PrintLine::prepareDirectMove(steps, false);')
    for file in ('PanelMotion.cpp','Motion.cpp'):
        order(files,file,'int32_t steps[4] = {};','steps[axis] =','prepareDirectMove(steps')
    order(files,'Motion.cpp','delta[axis] = steps;', 'if (steps)', 'setMoveOfAxis(axis);',
          'direct.stepProfile.advanceL = 0;', 'direct.dir = 0;',
          'direct.setAxisSteps(axis, steps[axis]);',
          'MotionPlanner::prepareCheckedMove(direct, axisDistanceMM, feedrate, queue.count())')
    order(files,'Motion.h','inline bool isXYZMove()', 'return dir & 112;')
    order(files,'MotionPlanner.h','const float* requestedESteps = nullptr')
    order(files,'MotionPlanner.cpp','const float eSteps = requestedESteps ? *requestedESteps :',
          'float(move.delta[E_AXIS])', 'move.joinFlags &= ~(FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING);',
          'if (eSteps != 0)', 'FLAG_JOIN_EXTRUDING;',
          'if (!move.isXYZMove() || !(move.joinFlags & FLAG_JOIN_EXTRUDING))',
          'stepProfile.advanceL = 0;')
    return len(guards),len(offset),len(move)


def owner(files):
    order = writers.wait_forward.mesh.ordered
    order(files,'MoveQueue.h','if (!active_ || count_ < 2) return nullptr;', 'void retireFront()',
          'active_ = nullptr;', '--count_;','void clear()', 'count_ = 0;')
    order(files,'StepExecutor.cpp','if (move->stepsRemaining<=0 || move->isNoMove())',
          'return finishQueuedSegment(*move,anchor);','return performMove<FOR_QUEUE>(move);',
          'auto* next=PrintLine::queue.following();','auto* next=readyQueuedSuccessor();',
          'finishMove(move,true);','PrintLine::queue.activateFront();',
          'updateAdvanceSteps(move,0);','finishMove(move,true);',
          'if (move->stepsRemaining <= 0 || move->isNoMove())','finishMove(*move,forQueue);')
    order(files,'ExtrusionOutput.h','clearSteps();','void clearSteps()', 'leadSteps_ = 0;',
          'void trackLead(', 'setLeadSteps(steps);','leadSteps_ = steps;', 'addSteps(difference);',
          'void onIdleTick()', 'if (relaxTicks_)', '--relaxTicks_;', 'else if (leadSteps_)',
          'setLeadSteps(0);', 'volatile int16_t leadSteps_ = 0;')
    order(files,'Commands.cpp','motion == MotionWait::AllOutputs;', 'if (queueAndZSettled',
          'settled = advance.drain();')
    for file,target in (('GCodeMotion.cpp','Printer::applyAdvanceSettings();'),
                        ('Extruder.cpp','Printer::extrusionOutput.setAdvanceEnabled('),
                        ('UiSettings.cpp','EEPROM::storeToolMotion(eNr,EEPROM::ToolMotionSetting::Advance,value);')):
        order(files,file,'Commands::waitForMotion(Commands::MotionWait::AllOutputs,',target)
    order(files,'UiSettings.cpp','void UIDisplay::changeExtruderSetting(',
          'Commands::waitForMotion(Commands::MotionWait::AllOutputs,','case UI_ACTION_ADVANCE_L_E0:')
    order(files,'EepromZoneRuntime.cpp','bool loadFull(', 'if(!startup && (!idle() || !heatersOff()))',
          'live.finishMotion();','bool EEPROM::storeToolMotion(', 'Printer::applyAdvanceSettings();')
    order(files,'PrintJob.h','bool beginMotionEmergency()', 'terminal_=Terminal::MotionPending;',
          'bool finishMotionEmergency()', 'if(!motionEmergencyPending())return false;')
    order(files,'Printer.cpp','stopTerminalMotionLocked();','discardTerminalMotionLocked();',
          'stopTerminalMotionLocked();','discardTerminalMotionLocked();',
          'if(!printJob.beginMotionEmergency())return;', 'stopTerminalMotionLocked();',
          'if(!printJob.finishMotionEmergency())return;', 'discardTerminalMotionLocked();',
          'if(!motionCleanupPending)stopTerminalMotionLocked();','discardTerminalMotionLocked();')
    order(files,'RF.cpp','extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Emergency);',
          'PrintLine::discardQueuedMoves();')
    order(files,'Printer.cpp','extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Emergency);',
          'PrintLine::discardQueuedMoves();','extrusionOutput.inhibit(ExtrusionOutput::Inhibit::PrintStop);',
          'PrintLine::discardQueuedMoves();')
    order(files,'HAL.cpp','cmpWait = StepExecutor::needCmpWait();','if (!cmpWait)',
          'Printer::extrusionOutput.onIdleTick();','void ExtrusionOutput::startTimer(',
          'if (!pending || blocked() || !stepInterval_ ||','!canChangeDirection(pending)',
          'TIFR0 = _BV(OCF0A);','const uint8_t counter = TCNT0;',
          'if (uint8_t(EXTRUDER_OCR - counter) > 1)', 'EXTRUDER_TIMSK = mask | _BV(EXTRUDER_OCIE);')
    return direct(files)


def invariant(links):
    """Lead represented by zero or positive. Widen every active output to either."""
    todo,seen = [((0,0),0)],set()
    while todo:
        state = u,h = todo.pop()
        if state in seen:
            continue
        seen.add(state)
        assert not h or u[1]
        # drain, inhibits and direct zero-gain updates can only drop h.
        todo.extend(((u,0),((0,0),0)))
        for src,dst,op in links:
            if src==u:
                heads = (0,1) if op in ('productive-or-repeat','seamless') else (
                    (0,) if op in ('start-zero','stationary-exit') else (h,))
                todo.extend((dst,next_h) for next_h in heads)
    assert len(seen)==1+3*writers.CAPACITY
    return len(seen)


def graph(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    op = partial(empty.c.deadline.slots.axes.op,ins)
    def stores(a):
        return sorted(p for p,r in ins.items() if r[1]=='sts' and op(p)[1].startswith(f'0x{a:04x},'))
    def calls(a):
        return sorted(p for p,r in ins.items() if r[1]=='call' and op(p)[1]==hex(a))
    assert stores(0xa37)==[0x2ee8c,0x35b8c] and stores(0xa38)==[0x2ee88,0x35b88]
    assert op(0xe600)==('andi','r24, 0x06') and op(0xe604)==('call','0xdb4e')
    assert stores(0x809)==[0xd900,0xdb50]
    assert op(0xd8fe)==op(0xdb4e)==('ldi','r24, 0x01')
    assert op(0xd900)==op(0xdb50)==('sts','0x0809, r24')
    assert [op(a) for a in (0x312da,0x312de,0x2edd6,0x2edda,0x2ee76)]==[
        ('lds','r24, 0x0809'),('cpse','r24, r1'),('lds','r18, 0x0809'),('cpse','r18, r1'),('ret','')]
    assert all(ins[p][1]=='rjmp' and irq['target'](ins[p][2])==q
               for p,q in ((0x312e0,0x31318),(0x2eddc,0x2ee76)))
    assert stores(0x168f)==[0x17076,0x27406,0x28480,0x3b380]
    assert calls(0x2ee78)==[0xed0a,0x2eeb8,0x31314]
    assert calls(0x28454)==[0x2ca4e,0x31438,0x31444,0x3144c,0x31464]
    assert calls(0x2c970)==[0xe8a0,0x28904,0x29904,0x2d0aa,0x2d190,0x2d236]
    assert [op(p) for p in (0x35b88,0x35b8c,0xebf8,0xec06,0xec08,0xed06,0xed08)]==[
        ('sts','0x0a38, r1'),('sts','0x0a37, r1'),('lds','r24, 0x0a39'),('subi','r24, 0x01'),
        ('sts','0x0a39, r24'),('ldi','r25, 0x00'),('ldi','r24, 0x00')]
    clear.idle.last_slot(ins,irq['target'])
    # The second exhausted test cannot fire independently. The other
    # productive retirements are stationary or have a reserved successor.
    timer_retire.linked(g,start,ins,irq)
    h = wait_return.last.stationary(g,start,ins,irq)
    node = partial(timer_retire.retire.node,h)
    assert not nx.has_path(nx.restricted_view(h,[node(0x2d0a2)],[]),node(0xe7a0),node(0x2d0aa))
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    source, = (u for u in g if u[0]==0xec26)
    def suffix(route,extra):
        gates = empty.TAIL|empty.entry.ROUTES[route]|extra|{0xed04:0xed06,0xebfe:0xec00,0x2ee86:0x2ee88}
        path = clear.path(g,source,None,gates,cost,0)
        assert set(path)-blocked=={source}
        pcs = {u[0] for u in path}
        assert {0xed0a,0x2eddc,0xecda,0xe854}<=pcs
        assert (0x2ee72 in pcs)==(0x2edda not in extra)
        assert all(any(v in path and gates.get(u[0],v[0])==v[0] for v in g[u])
                   for u in path if g[u])
        last, = (u for u in path if not g[u])
        assert last[0]==0xe6a2
        return path[last]+5
    prices = [[suffix(r,d) for r in empty.ROUTES] for d in
              ({},empty.FLAGS|empty.READY,empty.FLAGS|empty.READY|empty.FUTURE)]
    assert [max(row) for row in prices]==[755,747,740]
    failed = [suffix(route,{0x2edda:0x2eddc}) for route in empty.ROUTES]
    return dict(stationary=len(h),routes=empty.ROUTES,withRelease=prices,expired=failed)


def image(args):
    with patch.object(wait_return,'cut',graph):
        return wait_return.image(args)


def decision(target,h,q,direction,armed,relax):
    """Advance active, no drain, no inhibit, known DIR, positive interval."""
    if not 0<=h<=16383 or not -32767<=q<=16384 or direction not in (-1,1):
        raise ValueError('Lead, nominal debt or direction out of range')
    if abs(target)>320:  # starting at zero applied correction, movable
        return 'bypass'
    if relax:
        return 'countdown'
    if not h:
        return 'zero'
    if armed:
        return 'running'
    if not q:
        return 'settled'
    return 'held' if q==-direction else 'arm'


def cases():
    yield from product((-8,), (0,1,2,16383), range(-2,3), (-1,1), (False,True),
                       (0,1), (0,1,2,255), (0,36,255))
    yield from product((-321,-320,320,321), (2,), (-2,), (1,), (False,), (0,70), (2,), (0,))


def probe(img,target,h,q,d,armed,relax,delta,cd):
    z = hand.Cpu(img,q,h,d,delta,armed)
    for a,v,n in ((0x100,2,1),(0x107,1,1),(0x108,1,1),(0x30,8,1),(0x462,1000,4),
                  (0x488,1,1),(0x484,320,2),(0x46a,target,4),(0x673,12,1),(0x672,12,1),
                  (0x6f,0,1),(0xa39,relax,1),(0xa3e,cd,4),(0x35,2,1)):
        z.put(a,v,n)
    kind = decision(target,h,q,d,armed,relax)
    release = kind in ('arm','settled','held','running')
    arm = kind=='arm'
    replace = arm and delta>1
    z.execute(0xec26,masked=True,fragment=True,stop=(0xecda,))
    assert z.pc==0xecda and not any(flag for _,_,flag in z.trace)
    pcs = {p for p,_,_ in z.trace}
    assert (0xebf4 in pcs)==(kind!='bypass') and (0xed0a in pcs)==release,(target,h,q,d,relax,kind)
    assert (0x2ee72 in pcs)==arm and len(z.samples)==int(arm)
    lead = 0 if release else h
    remain = cd-min(cd,254) if replace else cd
    assert z.state()==(q+lead,lead,relax-(kind=='countdown'),remain,d,0,7 if armed or arm else 5)
    assert z.mem[0x35]==(0 if arm else 2)
    assert (z.mem[0x47]-158)%256==(max(2,min(cd+1,255)) if replace else delta)
    writes = [a for _,a,_,_ in z.events if a in (0x22,0x35,0x47,0x6e)]
    assert writes==([0x35,0x47,0x35,0x6e] if replace else [0x35,0x6e] if arm else [])
    if not arm:
        return kind,None
    # Force just the next compare, with no intervening writer or fault.
    z.vector(21)
    sign = 1 if q>0 else -1
    step = not remain and d==sign
    turn = not remain and d!=sign
    assert z.state()==(q-sign*step,0,0,max(0,remain-254),sign if turn else d,0,7)
    high = 64 if sign>0 else 0
    assert [v for _,a,v,_ in z.events if a==0x22]==([high|16,high] if step else [high] if turn else [])
    assert (z.mem[0x47]-z.mem[0x46])%256==(37 if step else 41 if turn else min(255,1+remain))
    return kind,'pulse' if step else 'direction' if turn else 'wait'


def expiration(img,enable,flag,ticks):
    """An exhausted, active last slot. Only the matching enabled flag is live."""
    ptr = img.addr('PrintLine::queue')
    assert [img.addr(s) for s in img.symbols if 'heaterLeaseFailed' in s]==[0x809]
    z = hand.Cpu(img,-2,2,1)
    for a,v,n in ((0x168b,ptr,2),(0x168e,1,1),(0x168f,1,1),(ptr+3,0x99,1),
                  (0x78b,1,1),(0x88,1000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),
                  (0x488,1,1),(0x484,320,2),(0x46a,-8,4),(0x462,1000,4),(0x20d,15,1),
                  (0x208,0,4),(hand.E+4,ticks,1),(0x71,enable,1),(0x38,flag,1)):
        z.put(a,v,n)
    assert not z.get(0x809) and not z.get(ptr+60,4)
    z.vector(17)
    pcs = {p for p,_,_ in z.trace}
    assert {0x2d0a2,0x312a8,0x2d0aa,0x2c970,0x2d108}<=pcs
    assert not z.get(0x168b,2) and not z.get(0x168f) and z.get(0x88,2)==1000
    failed = bool(enable & flag & 6)
    assert z.get(0x809)==(0xe604 in pcs)==(0x312e0 in pcs)==failed
    assert (0x31314 in pcs)==(0x2ee72 in pcs)==(not failed)
    if not failed:
        assert z.state()==(-2,0,ticks,0,1,0,7)
        return 'priorRelease'
    assert z.state()==(0,2,ticks,0,1,0,5) and not z.get(0x71)
    # Assume no intervening cleanup. No elapsed time or thermal history claim.
    z.vector(17)
    pcs = {p for p,_,_ in z.trace}
    assert {0xec26,0xebf4,0xecda}<=pcs and 0x2ee72 not in pcs
    assert (0xed0a in pcs)==(0x2eddc in pcs)==(not ticks)
    assert z.get(0x809) and z.get(0x88,2)==3000
    assert z.state()==((0,2,ticks-1,0,1,0,5) if ticks else (-2,0,0,0,1,0,5))
    return 'failedDelay' if ticks else 'failedRelease'


def evaluate(root,inputs):
    rows,next_a = Counter(),Counter()
    for args in cases():
        kind,action = probe(inputs[1],*args)
        rows[kind] += 1
        if action:
            next_a[action] += 1
    assert sum(next_a.values())==rows['arm']
    controls = Counter(expiration(inputs[1],*args) for args in
                       product((0,2,4,8),(0,2,4,8),(0,1,70)))
    assert controls==dict(priorRelease=42,failedRelease=2,failedDelay=4)
    return dict(decisions=dict(rows),firstCompare=dict(next_a),prior=dict(controls))


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Four X44 images, one to four jobs and assertions required')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    pair.bind(paths)
    assert clear.wait_replay.digest(writers.check(root))==WRITERS
    callers = owner(writers.sense.sources(root))
    count = invariant(list(writers.edges()))
    results = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert all(r==results[0] for r in results)
    first,pcs = results[0]
    assert {0xec26,0xebf4,0xed0a,0x2ee72,0xdaf0,0xda46,0x312e0,0x2eddc,0x31314,0x2d0aa}<=set(pcs)
    args = [(root,paths[0],k,p) for k,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(image,args))
    pair.bind(paths)
    assert all(r==rows[0] for r in rows)
    costs,_,linked = rows[0]
    return dict(builds=list(pair.ORDER),directCallers=callers,abstractStates=count,
                graph=costs,linkedAddresses=len(linked),perImage=first,distinctFetchedAddresses=len(pcs),
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
