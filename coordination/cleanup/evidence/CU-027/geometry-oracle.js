"use strict";

// Standalone Node replay. All synthetic bounds are test inputs.
function run() {
  // CU-027 independent geometry oracle, not production code or a new safety policy.
  // Distances are integer units of 1/128 um (stock 1280 steps/mm -> 100 units).
  // Synthetic margins/uncertainties below are test inputs, not machine limits.
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const eq = (a,b,msg) => assert(JSON.stringify(a)===JSON.stringify(b), msg+" "+JSON.stringify(a)+" != "+JSON.stringify(b));
  const U = 128, step = 100;
  const um = x => Math.round(x*U);
  // h is signed contact motor coordinate relative to the released/retested Z switch.
  // Positive shift s = screw out, earlier trigger, more clearance.
  // lo/hi: extrema of physical contact position for each point and tool over the
  // considered temperature/time/geometry domain, BEFORE mechanical adjustment.
  // scanReach: last admissible loaded sample coordinate magnitude, not merely
  // configured physical overtravel. cmpReach: actual correction travel limit.
  const analytic = (points,c,scanReach,cmpReach) => {
    let lower=-Infinity, upper=Infinity;
    for (const p of points) {
      lower=Math.max(lower,p.hi+c);
      upper=Math.min(upper,p.lo+scanReach-p.probe,p.lo+cmpReach-p.cmp);
    }
    return {lower,upper,choice:lower<=upper?lower:null};
  };
  // Independent pointwise enumerator: no use of analytic extrema algebra.
  function admissible(points,c,scanReach,cmpReach,s) {
    for(const p of points) for(const h of [p.lo,p.hi]) {
      const actualClearance = s-h;
      if(actualClearance<c) return false;
      if(actualClearance+p.probe>scanReach) return false;
      if(actualClearance+p.cmp>cmpReach) return false;
    }
    return true;
  }
  function enumerate(points,c,scanReach,cmpReach,min,max,quantum=1) {
    let first=null,last=null;
    for(let s=min;s<=max;s+=quantum) if(admissible(points,c,scanReach,cmpReach,s)) {
      if(first===null) first=s;
      last=s;
    }
    return {first,last};
  }
  // An output number is not a clearance guarantee absent all provenance/bounds.
  // A bounded-domain math result is still conditional on those input bounds.
  function assess(points,c,scanReach,cmpReach,observed) {
    if(!points.length || !observed.completed || !observed.reference ||
       !observed.temperature || !observed.geometry || !observed.tools ||
       !observed.probeReserve || !observed.cmpReserve)
      return {status:"unknown"};
    if(!Number.isSafeInteger(c)||c<0||!Number.isSafeInteger(scanReach)||scanReach<0||
       !Number.isSafeInteger(cmpReach)||cmpReach<0||
       points.some(p=>![p.lo,p.hi,p.probe,p.cmp].every(Number.isSafeInteger)||
         p.lo>p.hi||p.probe<0||p.cmp<0)) return {status:"unknown"};
    const w=analytic(points,c,scanReach,cmpReach);
    return {...w,status:w.choice===null?"empty":0<w.lower?"too-close":0>w.upper?"too-far":"within-model"};
  }
  const known={completed:true,reference:true,temperature:true,geometry:true,tools:true,probeReserve:true,cmpReserve:true};
  const p=(lo,hi=lo,probe=0,cmp=0)=>({lo,hi,probe,cmp});
  let exhaustive=0;
  // Enumerate all two-point interval and reserve variants in a small integer
  // domain. Brute candidates span all possible analytic endpoints.
  const pool=[];
  for(let lo=-3;lo<=3;++lo) for(let hi=lo;hi<=3;++hi)
    for(let probe=0;probe<=2;++probe) for(let cmp=0;cmp<=1;++cmp)
      pool.push(p(lo,hi,probe,cmp));
  for(const a of pool) for(const b of pool)
    for(let c=0;c<=2;++c) for(let reach=0;reach<=6;++reach) {
      const pts=[a,b], r=analytic(pts,c,reach,reach+1), w=enumerate(pts,c,reach,reach+1,-8,12);
      eq(w.first,r.choice,"minimum");
      eq(w.last,r.choice===null?null:r.upper,"maximum");
      ++exhaustive;
    }
  // Explicit cases: direction and preference for the smallest feasible gap.
  eq(assess([p(100)],50,500,501,known),{lower:150,upper:600,choice:150,status:"too-close"},"bed high");
  eq(assess([p(-600)],50,500,501,known),{lower:-550,upper:-100,choice:-550,status:"too-far"},"bed low");
  eq(assess([p(-50)],50,500,501,known),{lower:0,upper:450,choice:0,status:"within-model"},"zero correction");
  eq(assess([p(-100)],50,500,501,known).choice,-50,"within model, still optimize reserve");
  eq(assess([p(-50),p(-550)],50,500,501,known).status,"empty","relief exceeds reach");
  const thermal=[p(-300,100,20,10),p(-550,-200,20,10)];
  const tw=analytic(thermal,50,1000,1001);
  eq(tw,{lower:150,upper:430,choice:150},"hot nearest / cold deepest");
  eq(analytic(thermal.map(q=>({...q,lo:q.lo+73,hi:q.hi+73})),50,1000,1001),
     {lower:223,upper:503,choice:223},"translation invariance");
  assert(admissible(thermal,50,1000,1001,tw.choice),"minimum fits");
  assert(!admissible(thermal,50,1000,1001,tw.choice-1),"one unit too close");
  assert(!admissible(thermal,50,1000,1001,tw.upper+1),"one unit too far");
  // A synthetic hidden dip disproves global reach with the identical observed nodes.
  const nodes=[p(-100),p(-200)];
  eq(analytic(nodes,50,400,401),{lower:-50,upper:200,choice:-50},"observed grid");
  eq(analytic([...nodes,p(-600)],50,400,401).choice,null,"hidden valley");
  eq(assess(nodes,50,400,401,{...known,geometry:false}).status,"unknown","unknown valley");
  eq(assess(nodes,50,400,401,{...known,tools:false}).status,"unknown","second nozzle unbounded");
  eq(analytic([...nodes,p(350)],50,400,401).choice,null,"other protruding tool");
  for(const key of Object.keys(known))
    eq(assess(nodes,50,400,401,{...known,[key]:false}).status,"unknown","missing "+key);
  for(const bad of [p(2,1),p(0,0,-1),p(0,0,0,-1),p(NaN),p(Infinity)])
    eq(assess([bad],50,400,401,known).status,"unknown","invalid input");
  eq(assess([],50,400,401,known).status,"unknown","flat/empty profile");
  // Mesh normalized shape d_i>=0. Reconstruct physical top from *fresh* local
  // contact plus local depth. Stored reference/manual/fold/learning cannot affect it.
  let referenceCases=0;
  for(const measuredTop of [-900,-50,0,250]) for(const localDepth of [0,20,300,700])
    for(const stored of [-1200,0,500]) for(const manual of [-100,0,75])
      for(const pct of [0,25,50,100]) {
        const measuredLocal=measuredTop-localDepth;
        const oldInterpolated=stored-localDepth;
        const freshTop=measuredLocal+(stored-oldInterpolated);
        const learned=stored+manual+Math.round((measuredTop-stored-manual)*pct/100);
        const folded=stored+manual;
        eq(freshTop,measuredTop,"fresh measurement");
        eq(freshTop,measuredLocal+(folded-(folded-localDepth)),"fold invariance");
        eq(freshTop,measuredLocal+(learned-(learned-localDepth)),"learning invariance");
        if(pct===0 && stored!==measuredTop) assert(stored!==freshTop,"legacy false provenance");
        ++referenceCases;
      }
  // Quantization: choose the *smallest display-grid shift still inside the
  // proven model interval*, not nearest which can round toward collision.
  for(let l=-102;l<=102;++l) for(let u=l-1;u<=l+4;++u) {
    const q=5, x=Math.ceil(l/q)*q;
    const brute=enumerate([p(u-100,l)],0,100,100,-120,120,q);
    eq(brute.first,x<=u?x:null,"outward rounding");
  }
  // Stock limits: 80*16 steps/mm. ScanProbe checks <= -limit before sampling;
  // actual successful loaded coordinate must be >= -limit+1.
  // CMP may reach the physical limit; no guard is changed.
  // Legacy model illustration, cold 20/20 C, hotend reference 260 C, bed
  // reference 120 C; this is NOT a certified bound or a recommended adjustment.
  const thermalRise=um(0.95*(260-20)+1.5*(120-20)+150);
  eq(thermalRise,um(528),"legacy thermal arithmetic");
  const boards=[["RF1000",1024],["RF2000",1664],["RF2000v2",3840],["X44",1664]];
  const summaries=[];
  for(const [name,limit] of boards) {
    const scanReach=(limit-1)*step,cmpReach=limit*step;
    const coldToHot=[p(0,thermalRise)];
    const minimum=analytic(coldToHot,um(50),scanReach,cmpReach);
    eq(minimum.choice,um(578),"legacy conditional minimum "+name);
    const optimistic=scanReach-minimum.choice;
    const deep=[...coldToHot,p(-optimistic-1,-optimistic-1+thermalRise)];
    eq(analytic(deep,um(50),scanReach,cmpReach).choice,null,"unknown deeper point "+name);
    // Distinguish probe and correction endpoints even at exact step equality.
    assert(admissible([p(0)],0,scanReach,cmpReach,scanReach),"one step before limit");
    assert(!admissible([p(0)],0,scanReach,cmpReach,cmpReach),"probe at hard limit");
    summaries.push({board:name,configuredSteps:limit,scanLastLoadedSteps:limit-1,
      optimisticUnallocatedUm:optimistic/U});
  }
  // The actual scan representation also stops at -32768 even when motor
  // overtravel is larger. Test cap independently of any specific calibration.
  for(const n of [1,32767,32768,32769,65535])
    eq(Math.min(n,32768)-1,n<32768?n-1:32767,"signed scan domain");
  return {exhaustive,referenceCases,quantizationCases:205*6,boards:summaries,
    status:"PASS (synthetic geometry only; no physical or linked-image qualification)"};
}

console.log(JSON.stringify(run(), null, 2));
