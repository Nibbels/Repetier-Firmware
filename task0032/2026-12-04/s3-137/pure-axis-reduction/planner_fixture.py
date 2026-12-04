"""Finite pure-axis profile ceiling witnesses on the actual loaded AVR."""
import struct

def f32(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]

def measure(c,snap,axis,steps,configured):
    # A free queue slot and a separate, unused slot hold component inputs.
    # Mirrors PrintLine::setAxisSteps on a positive pure-axis step vector.
    slot=c.img.addr('PrintLine::queue')
    distances=slot+93
    c.mem[slot:slot+93]=bytes(93)
    c.mem[distances:distances+16]=bytes(16)
    c.put(slot+3,17<<axis)
    c.put(slot+4+4*axis,steps,4)
    unit=snap.fget(c,'Printer::axisMMPerSteps_',axis)
    requested_distance=f32(f32(steps)*unit)
    c.mem[distances+axis*4:distances+axis*4+4]=struct.pack('<f',requested_distance)
    c.setpair(24,slot)
    c.setpair(22,distances)
    c.r[20]=1
    snap.run_call(c,'PrintLine::setSegmentGeometry(float const*, bool)')
    assert c.get(slot+88,4)==steps and c.get(slot+2)==axis
    c.setpair(24,slot)
    c.setpair(22,distances)
    c.r[18:22]=struct.pack('<f',configured*2)
    c.r[16]=24
    c.r[14]=1
    c.setpair(12,0)
    demand=distances+16
    c.mem[demand:demand+4]=struct.pack('<f',float(steps) if axis==3 else 0.0)
    c.setpair(10,demand)
    signature='MotionPlanner::prepareCheckedMove(PrintLine&, float const*, float, unsigned char, bool, unsigned int, float const*)'
    start=c.img.symbols[signature]
    end=start+c.img.sizes[signature]
    div=c.img.symbols['__divmodsi4']
    returns={pc+width for pc,(width,op,args,_) in c.img.code.items()
             if start<=pc<end and op=='call' and int(args[0],0)==div}
    assert returns
    orig=c.pushreturn
    periods=[]
    def observe(return_pc):
        if return_pc in returns and int.from_bytes(c.r[22:26],'little')==16_000_000:
            periods.append(int.from_bytes(c.r[18:22],'little'))
        orig(return_pc)
    c.pushreturn=observe
    try:
        snap.run_call(c,signature)
    finally:
        c.pushreturn=orig
    assert c.r[24]==1,(c.img.board,axis,steps,c.r[24])
    cap=snap.fget(c,'Printer::maxFeedrate_',axis)
    ticks=f32(f32(requested_distance*f32(16_000_000/f32(steps)))/cap)
    period=max(512,int(ticks))
    actual=c.get(slot+80,2)
    expected=16_000_000//period
    assert periods==[period],(c.img.board,axis,steps,periods,period)
    assert actual==expected,(c.img.board,axis,steps,actual,expected)
    return dict(primarySteps=steps,modelAxisIntervalBeforeTruncation=ticks,linkedFinalInterval=periods[0],period=period,linkedVMax=actual)
