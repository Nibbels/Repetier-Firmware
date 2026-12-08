"use strict";
// CU-027 source-derived scan-distance oracle, not production code.
// ScanProbe.cpp 5ffea5bbdcb8cfbf3c58e357baeec6b47f21767e; ScanApproachBudget.h
// dddce9aeafb44fda77d51a5b3c208fcddb2582bb; ScanSettings.cpp 9c83b242cf171534a2d012b798dec075d0b4283e.
function run() {
  // CU-027 independent bounded scan-distance arithmetic. Distances in steps.
  // Source-derived constants: actual ScanSettings and ScanApproachBudget.
  // A fixed unloaded reading, same calibration, same XY, and all guard checks
  // admitted are explicit assumptions. This is NOT a full scan/runtime replay.
  const assert = (ok,msg)=>{if(!ok)throw Error(msg);};
  const eq=(x,y,msg)=>assert(x===y,msg+": "+x+" != "+y);
  const F=Math.fround;
  const trunc=Math.trunc;
  function unloadedCap(scale,idle) {
    const requested=-3*trunc(F(F(scale)*F(-0.02)));
    const remaining=Math.min(8000,10000-Math.abs(idle))-512;
    return Math.min(requested,trunc(F(F(scale)*F(remaining/131072))));
  }
  // Independent integer oracle for tested integer scales and constant idle.
  function exactCap(scale,idle) {
    const requested=3*Math.floor(scale/50);
    const raw=10000-Math.abs(idle);
    const remaining=(raw<8000?raw:8000)-512;
    return Math.min(requested,Math.floor(scale*remaining/131072));
  }
  // Count commands issued from still unloaded sample positions, including
  // the one which first crosses geometric contact. Strict crossing because
  // at exact contact the synthetic load is zero.
  function enumeratedCrossing(start,contact,cap,limit){
    assert(start>=contact&&cap>0,"invalid free approach");
    let z=start,n=0;
    while(z>=contact) {
      if(z<=-limit)return {n,z,exhausted:true};
      z=Math.max(z-cap,-limit);
      n++;
    }
    return {n,z,exhausted:z<=-limit};
  }
  const scales=[640,1280,1600,3200,12000,21000];
  const idles=[-7500,-6000,-2000,0,2000,6000,7500];
  const shifts=[1,5,16,64,128,320];
  const boards=[["RF1000",0.8],["RF2000",1.3],["RF2000v2",3.0],["X44",1.3]];
  let capCases=0,absoluteCases=0,relativeCases=0,limitCases=0;
  for(const scale of scales)for(const idle of idles){
    const c=unloadedCap(scale,idle);
    eq(c,exactCap(scale,idle),"constant unloaded cap");
    capCases++;
    for(const [board,mm] of boards){
      const limit=Math.min(32768,trunc(F(F(scale)*F(mm))));
      const start=scale; // synthetic 1 mm start lift, source default
      for(const shift of shifts){
        // Keep both geometries on the same safe side of the loaded limit.
        // Shift positive makes contact more negative; closer setup reduces
        // the absolute approach by shift. Sweep all cap residue classes
        // using a small representative interval (integer positions).
        const origin=-Math.floor(limit/2);
        for(let phase=0;phase<Math.min(c,64);phase++){
          const contact=origin-phase;
          const farther=contact-shift;
          if(farther-c<=-limit)continue;
          const a=enumeratedCrossing(start,contact,c,limit);
          const b=enumeratedCrossing(start,farther,c,limit);
          assert(!a.exhausted&&!b.exhausted,"free crossing before guard");
          eq(a.n,Math.floor((start-contact)/c)+1,"near crossing count");
          eq(b.n,Math.floor((start-farther)/c)+1,"far crossing count");
          const diff=b.n-a.n;
          assert(diff===Math.floor(shift/c)||diff===Math.ceil(shift/c),"count delta bound");
          absoluteCases++;
          // A normal subsequent point inherits a previous free position +
          // relative clearance. Translate both that start and next contact,
          // without changing their difference or applying absolute clipping.
          const localStart=contact+2*c+phase;
          const r0=enumeratedCrossing(localStart,contact,c,limit);
          const r1=enumeratedCrossing(localStart-shift,farther,c,limit);
          eq(r0.n,r1.n,"translated relative approach count");
          eq(r0.z-shift,r1.z,"translated crossing position");
          assert(!r0.exhausted&&!r1.exhausted,"translated guards admitted");
          relativeCases++;
        }
      }
      // A deliberately unknown/deep contact: moving the screw out does not
      // guarantee reach. Equality at the limit is rejected by approachLimit.
      const bad=enumeratedCrossing(start,-limit,c,limit);
      assert(bad.exhausted&&bad.z===-limit,"unreachable contact");
      limitCases++;
    }
  }
  eq(unloadedCap(1280,0),73,"stock idle zero cap");
  eq(unloadedCap(1280,7500),19,"stock extreme idle cap");
  const examples=[];
  for(const idle of [0,7500]){
    const c=unloadedCap(1280,idle);
    for(const [um,shift] of [[50,64],[250,320]]){
      const observed=new Set();
      for(let phase=0;phase<c;phase++){
        const a=enumeratedCrossing(1280,-100-phase,c,1664);
        const b=enumeratedCrossing(1280,-100-phase-shift,c,1664);
        observed.add(b.n-a.n);
      }
      const range=[...observed].sort((a,b)=>a-b);
      eq(range[0],Math.floor(shift/c),"min delta");
      eq(range[range.length-1],Math.ceil(shift/c),"max delta");
      examples.push({idle,capSteps:c,shiftUm:um,savedUnloadedApproachCommands:range});
    }
  }
  return {capCases,absoluteCases,relativeCases,limitCases,examples,status:"PASS (conditional arithmetic; no linked timing or physical claims)"};
}
console.log(JSON.stringify(run(), null, 2));
