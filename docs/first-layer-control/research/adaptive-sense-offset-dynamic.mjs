// Task0043 model-only dynamic comparison. Deterministic, no dependencies.
// This is an illustrative plant/control experiment, never a shipping or safety model.
function experiment() {
  // Synthetic plant only. Hidden true gap, deposition fraction and clog are never controller inputs.
  const dt=.025, nRows=36, pitch=2.5, width=100, cap=180, targetGap=100, stepUm=1000/1280;
  const speeds=[10,20,40,80];
  const scenarios=["uniform","ridge","thermal","flow","clog","slowSlip","fastSlip","adcGap","modelMismatch"];
  const modes=["off","legacy","time","path","spatial5","spatial10","cap30","witness30"];
  const clamp=(x,lo,hi)=>Math.min(hi,Math.max(lo,x));
  const round=(x,n=2)=>Number(x.toFixed(n));
  const ema=(x,y,k)=>x+(y-x)*(1-Math.exp(-k));
  const reference=(q,T)=>300+250*q*Math.exp(-(T-210)/45)+700*Math.pow(q/2,.7)*Math.exp(-(T-210)/60);
  const gain=(q,T)=>Math.pow(q/2,.7)*Math.exp(-(T-210)/60);
  function plant(caseName,x,y,row,p,t,q,T) {
    let bias=0, slip=1, clog=0, drift=0, actualT=T, modelScale=1;
    switch(caseName) {
      case "uniform": bias=-30;break;
      case "ridge": bias=-48*Math.exp(-.5*((x-45)/13)**2-.5*((y-32)/18)**2);break;
      case "thermal": bias=-35+50*p; drift=250*p;break;
      case "flow": break;
      case "clog": clog=900*clamp((p-.25)/.15,0,1)*clamp((.9-p)/.12,0,1);break;
      case "slowSlip": bias=-35;slip=1-.55*clamp((p-.38)/.35,0,1);break;
      case "fastSlip": bias=-35;slip=p>.48&&p<.72?.10:1;break;
      case "adcGap": bias=-30;break;
      case "modelMismatch": bias=-15;actualT=T-8;modelScale=1.18;drift=200*p;break;
    }
    return {bias,slip,clog,drift,actualT,modelScale};
  }
  function simulate(caseName,v,mode) {
    const grid=mode==="spatial5"?5:mode==="spatial10"?10:0;
    const guarded=mode==="cap30"||mode==="witness30", limit=guarded?30:cap;
    let witness=null, witnessBlocked=false, witnessPassed=0, witnessFailed=0;
    let row=0, x=0, y=5, rowElapsed=0, travel=0, time=0, tick=0, applied=0, global=0, target=0;
    let force=300, adcSum=0, latest=null, seq=0, lastSeq=0, lastRead=-1, legacySum=0, legacyCount=0, legacyPrev=0, lastLegacy=-1;
    let fast=0, medium=0, slow=0, path=0, evidence=0, low=0, lowDist=0, cooldown=0, lastChange=-100, lastEligible=-100;
    let pending=null, context=[], map=new Map(), lane=null, mapReads=0, mapPublishes=0, goodSamples=0, invalidSamples=0;
    let printDist=0, err=0, err2=0, badDist=0, overDist=0, slipClose=0, clogLift=0, peakForce=0, minGap=Infinity, maxOffset=0, maxTarget=0, decrease=0, increased=0, dropped=0, gapResets=0, saturateDist=0, negativeDuringFault=0;
    let lowSlipTarget=0, previousTarget=0;
    function resetEvidence(hard) {fast=0;path=0;evidence=0;low=0;lowDist=0;lastEligible=-100;if(hard){medium=0;slow=0;cooldown=time+1;}}
    const cell=(a,b)=>Math.min(grid-1,Math.floor(a/width*grid))+grid*Math.min(grid-1,Math.floor(b/100*grid));
    function flushLane() {
      if(!lane) return;
      if(lane.n>=2) {
        const old=map.get(lane.cell);
        const estimate=lane.sum/lane.n;
        if(!old) {map.set(lane.cell,{value:estimate,lanes:1,row:lane.row,t:time,q:lane.q});mapPublishes++;}
        else if(old.row!==lane.row) {
          if(time-old.t>45 || Math.abs(lane.q-old.q)>Math.max(.15,.15*old.q)) map.set(lane.cell,{value:estimate,lanes:1,row:lane.row,t:time,q:lane.q});
          else map.set(lane.cell,{value:.65*old.value+.35*estimate,lanes:Math.min(15,old.lanes+1),row:lane.row,t:time,q:lane.q});
          mapPublishes++;
        }
      }
      lane=null;
    }
    function legacyObserve(digits) {
      legacySum+=Math.trunc(digits);if(++legacyCount<10)return;
      const mag=Math.abs(Math.trunc(legacySum/legacyCount));legacySum=Math.trunc(legacySum/2);legacyCount=Math.trunc(legacyCount/2);
      const falling=mag<legacyPrev;legacyPrev=mag;const threshold=1700;
      if(mag<=threshold)return;
      let inc=1;
      if(!falling) {
        if(mag>threshold*1.1) inc+=Math.trunc(Math.min(2,mag/threshold-1)*12);
        const frac=global/cap;if(frac>=.33&&mag<threshold*1.1)return;
        if(frac>=.25) inc-=Math.trunc(frac*(inc-1));
      }
      global=clamp(global+inc,0,cap);
    }
    function processSample(s) {
      if(mode==="off"||mode==="legacy")return;
      if(lastSeq&&s.seq!==lastSeq+1){gapResets++;resetEvidence(true);flushLane();map.clear();}
      lastSeq=s.seq;
      // Coarse timestamp attribution bracket: 100..300 ms process lag plus full aperture.
      // Read-time position alone never supplies spatial attribution.
      const window=context.filter(c=>c.t>=s.end-.425-1e-8&&c.t<=s.end-.10+1e-8);
      const base=window[Math.floor(window.length/2)];
      const valid=base&&window.length>=13&&window.every(c=>c.eligible&&c.row===base.row&&Math.abs(c.q-base.q)<=.12*Math.max(.5,base.q)&&Math.abs(c.T-base.T)<=1)&&base.q>=.45;
      if(!valid){invalidSamples++;if(time-lastEligible>.5)resetEvidence(false);flushLane();return;}
      goodSamples++;
      const q=base.q,T=base.T;
      const r=(s.value-reference(q,T))/Math.max(.35,gain(q,T));
      if(s.value<.40*reference(q,T)||s.value>10000){
        // Plausibility gate is not proof of material delivery. No new active learning on this sample.
        resetEvidence(true);flushLane();return;
      }
      const elapsed=lastEligible<0?.125:Math.min(.125,time-lastEligible);
      lastEligible=time;
      fast=ema(fast,r,elapsed/.5);medium=ema(medium,r,elapsed/3);slow=ema(slow,r,elapsed/15);
      path=ema(path,r,base.v*elapsed/20);evidence++;
      if(fast<medium-450){cooldown=time+2;low=0;lowDist=0;}
      if(fast<-220&&medium<-180&&slow<-60&&time>=cooldown) {low+=elapsed;lowDist+=base.v*elapsed;}else{low=0;lowDist=0;}
      if(grid) {
        const key=cell(base.x,base.y);
        const support=window.every(c=>cell(c.x,c.y)===key&&Math.abs(c.applied-base.applied)<=3);
        if(!support){flushLane();}
        else {
          if(lane&&(lane.cell!==key||lane.row!==base.row))flushLane();
          if(!lane)lane={cell:key,row:base.row,n:0,sum:0,q};
          // Positive excess only: model candidate stores a bounded absolute clearance proposal,
          // not a claim that load uniquely maps to height. Gain is an invented engineering prior.
          // Low observations do not train a negative local correction.
          lane.sum+=clamp(base.applied+Math.max(0,r-160)*.035,0,cap);lane.n++;
        }
      }
      const settled=Math.abs(target-applied)<=1.5&&time-lastChange>=.5;
      if(!settled||evidence<3||target>global+2)return;
      if(mode==="witness30"){
        if(witnessBlocked)return;
        if(witness){
          const elapsedSince=time-witness.t;
          const sameContext=base.row===witness.row&&Math.abs(base.x-witness.x)<=15&&Math.abs(base.q-witness.q)<=.10*witness.q&&Math.abs(base.T-witness.T)<=1;
          const after=window.every(c=>c.applied>=witness.target-1)&&elapsedSince>=.65;
          if(!sameContext||elapsedSince>2){
            witnessBlocked=true;witnessFailed++;return;
          }
          if(!after)return;
          // Independent of true gap: require measured normalized load relief
          // after the prior physically applied upward increment. This is a
          // deliberately strict illustrative witness, not a safety guarantee.
          const observedSlope=(witness.r-r)/Math.max(1,witness.target-witness.before);
          if(observedSlope<12){witnessBlocked=true;witnessFailed++;return;}
          witnessPassed++;witness=null;
        }
      }
      const high=mode==="time"?fast>240&&medium>180:fast>220&&(medium>180||path>240);
      let change=0;
      if(high)change=clamp(Math.round((Math.max(fast,medium)-160)/220),1,4);
      else if(!guarded&&low>=1.5&&(mode==="time"||lowDist>=15)) change=-1;
      if(mode==="witness30"&&change>0)change=4;
      if(change) {
        const next=clamp(global+change,0,limit);
        if(next!==global){
          if(mode==="witness30"&&next>global)witness={r,row:base.row,x:base.x,q:base.q,T:base.T,t:time,before:base.applied,target:next};
          global=next;lastChange=time;low=0;lowDist=0;
        }
      }
    }
    while(row<nRows) {
      const isPrint=travel<=0;
      const p=clamp((row+(row%2?1-x/width:x/width))/nRows,0,1);
      const T=caseName==="flow"?(p<.5?210:218):210;
      const vNow=v;
      // Vary feed independently of XY speed (line width/flow regime), intentionally
      // retain the same commanded q during hidden slip. Not a real slicer or E pulse trace.
      const flowFactor=caseName==="flow"?(row%4<2?.65:1.55):1;
      const q=isPrint?vNow*.05*flowFactor:0;
      const eligible=isPrint&&rowElapsed>=.25&&(row%2?x:width-x)>vNow*.10;
      const hidden=plant(caseName,x,y,row,p,time,q,T);
      // A quantized, rate-limited Z follower. No real Timer1, Digit-Z or ECMP dynamics.
      applied+=clamp(target-applied,-10*dt,25*dt);
      const actual=round(Math.round(applied/stepUm)*stepUm,6);
      const gap=targetGap+hidden.bias+actual;
      const actualQ=q*hidden.slip;
      const tempFree=Math.exp(-(hidden.actualT-210)/45),tempGap=Math.exp(-(hidden.actualT-210)/60);
      const raw=(isPrint?300+250*actualQ*tempFree+700*Math.pow(actualQ/2,.7)*tempGap*Math.pow(100/Math.max(15,gap),2)*hidden.modelScale+hidden.clog:300)+hidden.drift;
      force=ema(force,raw,dt/.20);
      const noisy=force+23*Math.sin(tick*1.618)+11*Math.cos(tick*.37);
      context.push({t:time,row,x,y,q,T,v:vNow,eligible,applied:actual});
      while(context.length>32)context.shift();
      adcSum+=noisy;
      if((tick+1)%5===0) {
        seq++;
        const loss=caseName==="adcGap"&&p>.38&&p<.42;
        if(!loss)pending={seq,value:Math.round(adcSum/5),end:time,read:time+dt};else dropped++;
        adcSum=0;
      }
      if(pending&&time+1e-8>=pending.read) {
        latest=pending;pending=null;lastRead=time;processSample(latest);
      }
      const fresh=latest&&time-lastRead<=.325;
      if(!fresh&&latest&&time-lastRead>.325) {
        if(mode==="legacy"){legacySum=0;legacyCount=0;legacyPrev=0;}
        else if(lastEligible>-50){resetEvidence(true);flushLane();map.clear();}
      }
      if(mode==="legacy"&&time-lastLegacy>.050+1e-8){lastLegacy=time;if(fresh)legacyObserve(latest.value);}
      if(!isPrint)flushLane();
      let nextTarget=global;
      if(grid&&eligible&&fresh) {
        const m=map.get(cell(x,y));
        if(m&&m.lanes>=2&&m.row!==row&&time-m.t<=45&&Math.abs(q-m.q)<=Math.max(.15,.15*m.q)){
          // Overlay is positive only relative to the global target, and all targets
          // remain bounded. Exiting a known cell may return toward global.
          nextTarget=Math.max(global,m.value);if(nextTarget>global+1)mapReads++;
        }
      }
      if(!fresh&&mode!=="legacy"&&mode!=="off")nextTarget=previousTarget; // no change on stale ADC
      nextTarget=clamp(Math.round(nextTarget),0,cap);
      if(nextTarget<previousTarget){decrease+=previousTarget-nextTarget;if(hidden.slip<.9)slipClose+=previousTarget-nextTarget;if(!fresh)negativeDuringFault+=previousTarget-nextTarget;}
      if(nextTarget>previousTarget){increased+=nextTarget-previousTarget;if(hidden.clog>100)clogLift+=nextTarget-previousTarget;}
      previousTarget=target=nextTarget;
      maxTarget=Math.max(maxTarget,target);
      if(isPrint){
        const ds=Math.min(width-(row%2?width-x:x),vNow*dt);
        printDist+=ds;err+=Math.abs(gap-targetGap)*ds;err2+=(gap-targetGap)**2*ds;
        if(gap<80||gap>120)badDist+=ds;if(gap>120)overDist+=ds;if(target>=cap)saturateDist+=ds;
        peakForce=Math.max(peakForce,noisy);minGap=Math.min(minGap,gap);maxOffset=Math.max(maxOffset,actual);
        if(hidden.slip<.9)lowSlipTarget=Math.max(lowSlipTarget,target);
        x+=row%2?-ds:ds;rowElapsed+=dt;
        if(row%2?x<=1e-8:x>=width-1e-8){x=row%2?0:width;travel=.40;flushLane();}
      } else {
        travel-=dt;
        if(travel<=1e-8){row++;y=5+row*pitch;rowElapsed=0;travel=0;}
      }
      time+=dt;tick++;
      if(tick>200000)throw Error("path failed to terminate");
    }
    if(Math.abs(printDist-nRows*width)>1e-4)throw Error("distance accounting");
    if(maxTarget>limit||negativeDuringFault>0&&mode!=="legacy"||guarded&&decrease!==0)throw Error("candidate cap/fault invariant");
    return {case:caseName,speed:v,mode,mae_um:round(err/printDist),rmse_um:round(Math.sqrt(err2/printDist)),outside_20um_pct:round(100*badDist/printDist),too_far_pct:round(100*overDist/printDist),min_gap_um:round(minGap),peak_force_digits:round(peakForce,0),max_offset_um:round(maxOffset),target_lowering_um:round(decrease),lowering_during_slip_um:round(slipClose),raising_during_clog_um:round(clogLift),max_slip_target_um:round(lowSlipTarget),saturation_pct:round(100*saturateDist/printDist),valid_samples:goodSamples,invalid_samples:invalidSamples,dropped_conversions:dropped,sequence_gap_resets:gapResets,spatial_cell_commits:mapPublishes,spatial_overlay_ticks:mapReads,witness_passed:witnessPassed,witness_failed:witnessFailed,witness_pending:!!witness&&!witnessBlocked};
  }
  const rows=[];
  for(const s of scenarios)for(const v of speeds)for(const m of modes)rows.push(simulate(s,v,m));
  const avg=(a,k)=>round(a.reduce((sum,r)=>sum+r[k],0)/a.length);
  const summary=modes.map(mode=>{const a=rows.filter(r=>r.mode===mode), normal=a.filter(r=>["uniform","ridge","thermal","flow","adcGap"].includes(r.case));return {mode,normal_mae_um:avg(normal,"mae_um"),all_mae_um:avg(a,"mae_um"),slip_lowering_total_um:round(a.reduce((sum,r)=>sum+r.lowering_during_slip_um,0)),clog_raising_total_um:round(a.reduce((sum,r)=>sum+r.raising_during_clog_um,0)),worst_min_gap_um:Math.min(...a.map(r=>r.min_gap_um)),map_commits:a.reduce((sum,r)=>sum+r.spatial_cell_commits,0),overlay_ticks:a.reduce((sum,r)=>sum+r.spatial_overlay_ticks,0),witness_passed:a.reduce((sum,r)=>sum+r.witness_passed,0),witness_failed:a.reduce((sum,r)=>sum+r.witness_failed,0)};});
  // Static indistinguishability counterexample with commanded q=2 at T=210:
  // force h=130, delivered fraction=1 equals force at h=70 and some hidden slip fraction.
  const forceAt=(h,f)=>300+250*2*f+700*Math.pow(f,.7)*(100/h)**2;
  const observed=forceAt(130,1);let lo=0,hi=1;
  for(let i=0;i<60;i++){let mid=(lo+hi)/2;if(forceAt(70,mid)<observed)lo=mid;else hi=mid;}
  const ambiguous={commanded_q_mm3_s:2,temperature_c:210,wide_gap_um:130,wide_delivery_fraction:1,narrow_gap_um:70,narrow_delivery_fraction:round((lo+hi)/2,6),same_force_digits:round(observed,3)};
  return {scope:"synthetic deterministic closed loop, approximate legacy observe arithmetic and illustrative control laws, not firmware, material deposition, safety or hardware validation",parameters:{dt,rows:nRows,pitch_mm:pitch,width_mm:width,adc_period_s:.125,force_tau_s:.20,nominal_gap_um:100,cap_um:cap,actuator_rise_um_s:25,actuator_fall_um_s:10,attribution_delay_bracket_s:[.10,.30],legacy_threshold_digits:1700,guarded_candidate_cap_um:30,witness_min_normalized_digits_per_um:12,witness_max_matched_distance_mm:15},summary,ambiguity:ambiguous,rows};
}
console.log(JSON.stringify(experiment(), null, 2));
