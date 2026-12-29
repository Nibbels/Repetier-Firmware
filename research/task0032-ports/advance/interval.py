"""X44 Advance at fixed intervals 36..40. CHECKOUT_1b16d032 2995.zip 1431.zip."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
from subprocess import check_output
from unittest.mock import patch
from zipfile import ZipFile
import importlib
import json
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import solo_auto_cooldown as cooldown
import solo_auto_inventory as inventory
import solo_e_age_native as native
import solo_irq_mask as mask_check
from solo_e_age_pulse import hand, book, ss, set_lead, DRAIN, BASE, AFTER

BOARD = native.BOARD
UNIT, AUTO = 1 << 23, 419431
INTERVALS = range(36, 41)
FEEDS = (25, 24.5, 24, 23, 22.5, 22)


def sources(root):
    def git(*args):
        return check_output(['git',*args],cwd=root,text=True).strip()
    assert git('rev-parse','HEAD') == inventory.BASES[inventory.DURABLE]
    assert not git('status','--porcelain','--untracked-files=all','--','tools','Repetier',
                   'research/task0044-lookahead')


def prices(root, arduino, other):
    """Rebuild the Timer1 cuts and native response against the canonical reports."""
    import advance_service as service
    fg = importlib.import_module('foreground-stack-depth')
    tools = root/'tools/task0034'
    assert Path(fg.__file__).resolve() == tools/'foreground-stack-depth.py'
    assert Path(service.__file__).resolve() == root/'tools/task0032/advance_service.py'
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    masks = runpy.run_path(str(tools/'foreground-irq-masks.py'))
    age = native.age
    assert sha256(Path(age.edge_floor.__file__).read_bytes()).hexdigest() == (
        '84ff31260477fa4d7951bf80dd65b72523a6e7adb8960dc76fbe83266e01e828')
    def ref(name):
        return json.loads(arduino.read(name+'.json'))['boards'][BOARD]
    _,t = book.timing(arduino)
    comp,canonical = ref('task0032/advance-service'),ref('a73-linked')
    z = native.Native(root,arduino,other)
    cuts,gates = [],[]
    original = age.density.minimum
    def observe(g,entry,ins,choices):
        ends = {p for p, *_ in g if ins[p][1]=='reti'}
        assert ends=={0xe6a2} and entry[0]==0xe5ba
        assert age.edge_floor.clocks(ins,0xe6a2,None)==5
        cuts.append(age.split(g,entry,ins,choices))
        return original(g,entry,ins,choices)
    def timer1(g,entry,ins):
        exclusion = irq['timer1_exclusion'](g,entry,ins)
        gates.append(irq['pending_advance_gate'](z,BOARD+'/',g,entry,ins))
        with patch.object(age.density,'minimum',observe):
            age.density.linked(g,entry,ins,irq)
        return exclusion
    with patch.dict(irq['inventory'].__globals__,timer1_exclusion=timer1):
        vectors = irq['inventory'](z,BOARD,constant_pwm=True)
    assert native.plain(vectors)==canonical['interrupts']
    gate, = gates
    assert native.plain(gate)==ref('task0032/irq-cpu')['17']['pendingAdvanceGate']
    assert cuts==[(986,[(0x2d450,437,595),(0x2d4f0,506,606)]),
                  (1040,[(0x2d450,437,649),(0x2d4f0,506,660)])]
    (last,ends),(middle,inside) = cuts
    gap = min(a for p,a,b in ends)+min(b for p,a,b in inside)+last+5*middle
    assert gap==7272
    print('INTERVAL_GAP',gap,'withRETI',gap+7*5,flush=True)

    # #2995 predates the separate EEPROM row. Recompute that row, check
    # every common field and charge six clocks per resumed instruction.
    mask = native.plain(masks['inventory'](z,BOARD,fg,irq,price_eeprom=True))
    eeprom = mask.pop('eepromAdmission')
    assert mask==canonical['foregroundMask']
    assert eeprom==dict(sites=['0x3bc02','0x3bc14','0x3bc1e','0x3bc26','0x3bc28'],
                        extraPerVisit=4,largestClosedLocalCycles=994,
                        maxInFlightInstructionCycles=6,continuousForegroundHeaterResponseCycles=1000)
    vectors[17]['pendingAdvanceGate']=gate
    rows = native.plain(vectors)
    assert service.pending_admission_upper(rows,mask)==comp['pendingAdmission']
    charged = service.pending_admission_upper(rows,mask|eeprom)
    assert charged['premises']==t['premises']
    assert charged['charges']['twoResumedInstructions']==12
    select = charged['pendingToSelectionUpperCycles']
    own = rows['21']['ownCpuBodyCycles']+10
    kept, = [r['retainedTarget'] for r in comp['linkedComparePaths'] if 'retainedTarget' in r]
    arm = rows['17']['acyclicAdmissionMaskedBodyCycles']
    drain, = [r['fullyMaskedAcyclicCalleeCycles'] for r in mask['rows']
              if r['function'].startswith('ExtrusionOutput::drain(')]
    response = select+own+kept['readThroughEnableUpperCycles']
    assert (select,own,response,arm,drain)==(3963,262,4234,1378,323)
    initial = 2*64+response+2*(42*64+response)+1
    first,empty = arm+initial,drain+initial
    assert (t['first'],t['drain'])==(first,empty)==(19585,18530)
    print('INTERVAL_RESPONSE',select,own,response,first,empty,flush=True)
    return gap,response,first,empty


def wait_words(interval):
    assert interval in INTERVALS
    # A reset publishes the entire period, raised to 40 only if the
    # previous direction is known and a timer or wait is still active.
    reset = {40 if interval<40 and d and (w or active) else interval
             for d,w,active in product((-1,0,1),range(2),range(2))}
    assert reset=={interval,40}
    states = reset|{0}
    for w in states:
        assert w<=254 and w-min(w,254)==0
    return states


def clocks(code):
    irq = native.raw
    interrupts = set().union(*(irq.audit(code,v)[1] for v in irq.VECTORS))
    graph = native.stack.graph(code)
    state,controls = cooldown.verify(code,graph,interrupts)
    assert state==((0,36,40),2470) and controls==11
    timer = {}
    irq.audit(code,17,edges=timer)
    assert mask_check.exclusion(code,timer)==24665 and irq.word(code,0xe6a2)==0x9518
    assert {p for p,stack in timer if not timer[p,stack]}=={0xe6a2}
    lower = cooldown.sample(code)
    # Check all counter phases including the final wrap around TCNT0.
    gaps = []
    for interval in INTERVALS:
        waits = wait_words(interval)
        assert waits==({0,40} if interval==40 else {0,interval,40})
        offsets = {w+1 for w in waits if w}
        assert all(((now+offset)%256-now)%256==offset
                   for now,offset in product(range(256),offsets))
        gaps.append(min(lower+64*offset+phase for offset,phase in product(offsets,range(1,65))))
    assert gaps==[2470,2534,2598,2662,2726]
    return gaps


def calibration(img):
    # Execute the linked preparation and locked publication, with the
    # actual Extruder fields in SRAM. These are witnesses, not EEPROM
    # settings, planner inputs, or assumptions about a particular tool.
    obj = img.addr('extruder')
    assert obj==0x2a1 and img.addr('Extruder::current')==0x89a
    assert img.find('PhysicalEClock::prepareInterval(')==0x11838
    n = 0
    for i,feed in enumerate(FEEDS,36):
        assert (i-1)*280*feed<250000<i*280*feed
        for direction,old,armed in product((-1,0,1),(0,1,255,0xffffffff),(False,True)):
            c = hand.Cpu(img,q=0,direction=direction,armed=armed)
            c.put(0x89a,obj,2)
            c.mem[obj+9:obj+17] = pack('<ff',280,feed)
            c.put(hand.E+5,254,4)
            c.put(hand.E+9,old,4)
            c.execute(0xa938,stop=(0xa99e,))
            assert c.trace[-1][0]==0xa99e and c.flag(7)
            assert {0x11838,0xa976,0x1ec1e}<={pc for pc,_,_ in c.trace}
            assert c.get(hand.E+5,4)==i
            expected = max(i,40) if direction and (old or armed) else i
            assert c.state()==(0,0,0,expected,direction,0,5)
            n+=1
    return n


def compare(c,i):
    # Unlike solo_signed_service.compare, both the wait alphabet and
    # the OCR increment after STEP depend on the effective interval.
    p,lead,relax,w,d,draining,mask = c.state()
    assert mask==7 and w in wait_words(i) and c.get(hand.E+5,4)==i
    c.vector(21)
    pins = [(v,t) for _,a,v,t in c.events if a==0x22]
    pulse = 0
    if w:
        assert not pins
        offset = w+1
    elif ss.eligible(p,d,draining):
        sign = 1 if p>0 else -1
        level = 64 if sign>0 else 0
        if d==sign:
            assert [v for v,t in pins]==[level+16,level] and pins[1][1]-pins[0][1]==31
            pulse,offset = sign,i+1
        else:
            assert [v for v,t in pins]==[level]
            d,offset = sign,41
    else:
        assert not pins
        mask,offset = 5,None
    if offset is not None:
        assert (c.mem[0x47]-c.mem[0x46])%256==offset
    assert c.state()==(p-pulse,lead,relax,0,d,draining,mask)
    assert c.cy<=262
    return pulse


def probes(path):
    img = hand.cold_boot.linked.Image(path,BOARD)
    assert img.addr(book.OUTPUT)==hand.E and img.find('__vector_21')==0xd8cc
    assert img.find('ExtrusionOutput::drain(')==DRAIN
    prepared = calibration(img)
    transitions = thresholds = held = carries = 0
    for i in INTERVALS:
        for s,d,w in product((-1,1),(-1,0,1),sorted(wait_words(i))):
            for p in range(1,40):
                c = hand.Cpu(img,q=s*p,direction=d,delta=0,armed=True)
                c.put(hand.E+5,i,4)
                c.put(hand.E+9,w,4)
                step = compare(c,i)
                transitions+=1
                remaining,_,_,rest,direction,_,mask = c.state()
                for distance in range(1,p+1):
                    if distance==1 and d!=s:
                        continue
                    assert step in (0,s) and mask==7
                    left = distance-s*step
                    assert 0<=left<=s*remaining and (left!=1 or direction==s)
                    assert 1+left+(direction!=s)+bool(rest)==distance+(d!=s)+bool(w)
                    thresholds+=1
            if d==s:
                continue
            # A single reverse step stays held until the drain request.
            for delta in (0,1,2,255):
                c = hand.Cpu(img,q=0,direction=d,delta=delta)
                c.put(hand.E+5,i,4)
                c.put(hand.E+9,w,4)
                assert ss.book(c,s,0)==s and c.state()[-1]==5
                set_lead(c,0)
                assert c.state()[-1]==5
                c.execute(DRAIN,masked=True)
                assert c.state()[-2:]==(1,7)
                assert c.mem[0x47]==(158+(delta if delta<=1 else w+1 if w else 2))%256
                if delta<=1 and w:
                    assert not compare(c,i)
                assert not compare(c,i) and c.state()[4]==s
                assert compare(c,i)==s and not compare(c,i) and c.state()[-1]==5
                held+=1
        # A worst-case initial ECMP remainder gives carries at bookings
        # 1 and 20. No inter-call elapsed time is simulated in this test.
        for s in (-1,1):
            c = hand.Cpu(img,q=0,direction=s)
            c.put(hand.E+5,i,4)
            c.put(ss.REM,UNIT-1 if s==1 else 0,4)
            adds = [ss.book(c,s,AUTO) for _ in range(20)]
            assert adds==[2*s]+[s]*18+[2*s] and c.state()[0]==22*s
            carries+=1
    counts = prepared,transitions,thresholds,held,carries
    print('INTERVAL_AVR',path.name,counts,flush=True)
    return counts


def envelope(gap,block):
    """Exact maximum over k>=1 of (k+ceil(k*rho)-1)*B - (k-1)*T."""
    slack = gap*UNIT-block*(UNIT+AUTO)
    if slack<=0:
        raise ValueError('no positive service margin for this density')
    best = where = k = 0
    while True:
        k+=1
        extras = (k*AUTO+UNIT-1)//UNIT
        excess = (k+extras-1)*block-(k-1)*gap
        if excess>best:
            best,where = excess,k
        # ceil(k*rho) <= k*rho+1. The upper bound on the right
        # strictly decreases, so all subsequent k are covered as well.
        assert excess*UNIT<=gap*UNIT-k*slack
        if gap*UNIT-k*slack<=best*UNIT:
            return best,where,k


def service(gap,response,first,empty):
    assert UNIT==book.UNIT and AUTO==book.AUTO
    assert (gap,response,first,empty)==(7272,4234,19585,18530)
    rows = []
    for interval in INTERVALS:
        block = (interval+2)*64+response
        for reti in (0,5):
            spacing = gap+7*reti
            burst,where,stop = envelope(spacing,block)
            lag = first+burst
            upper = 2+lag//block
            assert upper==5 and 16383+upper<=32765 and upper<=16382
            # Independent recurrence, worst initial ECMP carry, one
            # previous step unserved. Do not count a pulse at the cut.
            rem = UNIT-1
            demand = peak = latest = 0
            for k in range(1,100001):
                extra,rem = divmod(rem+AUTO,UNIT)
                demand+=1+extra
                elapsed = (k-1)*spacing
                delivered = max(0,-((first-elapsed)//block))
                peak = max(peak,1+demand-delivered)
                latest = max(latest,first+(demand-1)*block-elapsed)
            assert latest==lag and peak<=upper
            if interval==40 and not reti:
                # The twentieth booking can already be the second carry.
                assert 19*AUTO<UNIT<20*AUTO
                assert 21*block-19*gap==block+272
                assert (burst,where,stop,lag,lag+block)==(7194,20,21,26779,33701)
            else:
                assert where==1 and burst==block
            width = 34+upper
            row = (interval,spacing,block,burst,where,stop,lag,lag+block,
                   upper,width,empty+(width-1)*block)
            print('INTERVAL_ROW',*row)
            rows.append(row)
    assert rows[-1]==(40,7307,6922,6922,1,10,26507,33429,5,39,281566)
    for spacing in (gap,gap+35):
        try:
            envelope(spacing,43*64+response)
        except ValueError:
            assert spacing*UNIT < (43*64+response)*(UNIT+AUTO)
        else:
            raise AssertionError('I=41 accepted at seven X per E')
    return rows


def run(root,arduino,other):
    sources(root)
    sys.path[:0] = [str(root/x) for x in ('tools/task0034','tools/task0032',
                                          'research/task0044-lookahead')]
    pair = arduino,other
    hashes = inventory.DURABLE
    with patch.object(native.raw,'REV',inventory.BASES[hashes]):
        codes = [native.raw.image(p,(h,*pins[1:]))
                 for p,h,pins in zip(pair,hashes,native.raw.PINS,strict=True)]
    native.linked(*codes)
    assert clocks(codes[0])==clocks(codes[1])
    with patch.object(ss,'BOOK',BASE),patch.object(ss,'NEXT',AFTER):
        assert probes(arduino)==probes(other)==(144,3276,63336,224,10)
    native.age.density.reserve.limits()
    with ZipFile(arduino) as left, ZipFile(other) as right:
        rows = service(*prices(root,left,right))
    sources(root)
    assert tuple(sha256(p.read_bytes()).hexdigest() for p in pair)==hashes
    print('INTERVAL_DONE',BOARD,len(rows),'I=36..40','I=41 outside bound','releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
