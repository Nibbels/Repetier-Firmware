"use strict";
// CU-027 isolated aligned-step and reporting oracle.
function run() {
  const assert = (ok, msg) => {if(!ok) throw Error(msg);};
  const eq = (a,b,msg) => assert(a===b,msg+": "+String(a)+" vs "+String(b));
  // All distances integer micrometers. This is a geometry/quantization oracle,
  // not a new firmware setting or a proof of any physical error margin.
  // L,U are continuous permitted mechanical shifts. For a nominal action x
  // with an execution interval [x-minus,x+plus], ALL executions must fit.
  // q is an independently supplied feasible adjustment quantum; phase is
  // its offset from current zero, not assumed if current alignment is unknown.
  function choose(L,U,q,phase,minus,plus) {
    if(![L,U,q,phase,minus,plus].every(Number.isSafeInteger)||q<=0||phase<0||
       phase>=q||minus<0||plus<0) return {status:"unknown",shift:null};
    if(L>U)return {status:"empty",shift:null};
    const lower=L+minus,upper=U-plus;
    if(lower>upper)return {status:"execution-uncertain",shift:null};
    const n=Math.ceil((lower-phase)/q);
    const x=phase+n*q;
    if(x>upper)return {status:"no-discrete-setting",shift:null};
    return {status:"feasible",shift:x};
  }
  // Independent exhaustive enumerator; checks actual endpoint placements,
  // without ceil, transformed interval, or candidate solver.
  function enumerate(L,U,q,phase,minus,plus) {
    for(let x=-2000+phase;x<=2000+phase;x+=q) {
      // Only run on q dividing 2000, otherwise find the lattice via modular checks.
      if(x-minus>=L && x+plus<=U)return x;
    }
    return null;
  }
  let cases=0, counts={};
  for(const q of [1,10,50,125,250,500])
   for(const phase of [...new Set([0,Math.floor(q/2),q-1])])
    for(let L=-750;L<=750;L+=25)
     for(const width of [-1,0,1,25,49,50,99,100,249,250,251,500])
      for(const [minus,plus] of [[0,0],[1,1],[0,10],[25,10],[50,50]]) {
        const U=L+width;
        const got=choose(L,U,q,phase,minus,plus);
        const expected=enumerate(L,U,q,phase,minus,plus);
        eq(got.shift,expected,"minimum lattice point");
        if(expected!==null) {
          assert(expected-minus>=L&&expected+plus<=U,"all executions admitted");
          assert(expected-q-minus<L,"previous setting not admitted");
        }
        counts[got.status]=(counts[got.status]||0)+1;
        cases++;
      }
  // Half-turn step (historical RF2000 action quantum, not new protection).
  eq(choose(-200,180,250,0,0,0).shift,0,"no closer aligned step available");
  eq(choose(-300,-100,250,0,0,0).shift,-250,"negative adjustment");
  eq(choose(40,180,250,0,0,0).status,"no-discrete-setting","continuous window but no aligned shift");
  eq(choose(40,250,250,0,0,0).shift,250,"upper endpoint exactly reachable");
  eq(choose(40,249,250,0,0,0).status,"no-discrete-setting","one um outside");
  eq(choose(-251,-250,250,0,0,0).shift,-250,"round away from collision");
  eq(choose(-249,-1,250,0,0,0).status,"no-discrete-setting","negative interval lacks aligned step");
  eq(choose(0,0,1,0,0,0).shift,0,"no motion");
  eq(choose(0,0,1,0,1,0).status,"execution-uncertain","exact bound and application uncertainty");
  eq(choose(0,10,250,0,1,0).status,"no-discrete-setting","nominal zero not robust under declared uncertainty");
  eq(choose(100,50,250,0,0,0).status,"empty","geometric contradiction precedes lattice");
  for(const q of [0,-1,NaN,Infinity,0.5])eq(choose(0,1,q,0,0,0).status,"unknown","invalid quantum");
  eq(choose(0,1,1,1,0,0).status,"unknown","invalid phase");
  eq(choose(0,1,1,0,-1,0).status,"unknown","invalid error interval");
  // Convert the selected physical displacement via one M3 coarse thread model.
  // For a half turn q=250, millimeter and turns text is exact at 0.001/0.1.
  let conversionCases=0;
  for(let n=-40;n<=40;n++){
    const um=n*250,mm=um/1000,turns=um/500;
    eq(Number(mm.toFixed(3))*1000,um,"mm half-turn value");
    eq(Number(turns.toFixed(1))*500,um,"turn half-turn value");
    eq(turns*360,n*180,"angle half-turn value");
    conversionCases++;
  }
  // Old independently rounded 0.1-turn representation is NOT an exact
  // actionable displacement for arbitrary micrometer correction.
  eq(Number((24/500).toFixed(1))*500,0,"24 um rendered as zero turns");
  eq(Number((39/500).toFixed(1))*500,50,"39 um rendered as 50 um");
  eq(Number((-24/500).toFixed(1))*500,-0,"negative zero");
  return {cases,counts,conversionCases,status:"PASS (synthetic conditional geometry, not a physical limit)"};
}
console.log(JSON.stringify(run(), null, 2));
