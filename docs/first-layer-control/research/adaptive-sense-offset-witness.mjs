// Task0043 paired-path response witnesses; diagnostic synthetic model only.
function witnessStudy(){
  const W=100,dt=.125,deltaZ=4,threshold=12, allowance=60;
  const speeds=[10,20,40,80], delays=[.1,.2,.3], regions=[100,40], drifts=[-140,-40,0,40], scenarios=["uniformResponse","ridgeResponse","ridgeNoResponse","flatNoResponse","clogResponse","slipMimic"];
  const configs=["sameDirectionMean","nominalMatch","shiftEnvelope"];
  const round=(x,n=3)=>Number(x.toFixed(n));
  const bump=x=>Math.exp(-.5*((x-45)/10)**2);
  const base=(name,x)=>name==="ridgeResponse"||name==="ridgeNoResponse"?400+1800*bump(x):name==="clogResponse"?1400:400;
  const sensitivity=(name,x)=>name==="uniformResponse"?35:name==="ridgeResponse"?20+20*bump(x):name==="clogResponse"?35:0;
  function lane(name,v,delay,dir,post,drift){
    const out=[];
    const pos=t=>dir===1?v*t:W-v*t;
    for(let end=dt;end<=W/v+1e-8;end+=dt){
      if(end-.425<0)continue;
      let p=0;
      for(let k=0;k<16;k++){
        const x=pos(end-dt+(k+.5)*dt/16-delay);
        p+=(base(name,x)-(post?deltaZ*sensitivity(name,x):0)+(post?drift:0)-(post&&name==="slipMimic"?160:0))/16;
      }
      p+=10*Math.sin(end*31.7+dir*.55+(post?1.2:0));
      out.push({x:pos(end-dt/2-.2),p});
    }
    return out.sort((a,b)=>a.x-b.x);
  }
  function interp(a,x){
    for(let i=1;i<a.length;i++){
      if(a[i-1].x-1e-7<=x&&x<=a[i].x+1e-7){
        const t=(x-a[i-1].x)/(a[i].x-a[i-1].x);
        return a[i-1].p+(a[i].p-a[i-1].p)*t;
      }
    }
    return null;
  }
  function test(name,v,preDelay,postDelay,dir,drift,region,mode){
    const pre=lane(name,v,preDelay,1,false,0), post=lane(name,v,postDelay,dir,true,drift), lo=(W-region)/2,hi=(W+region)/2;
    const maxShift=.2*v;
    const envelope=mode==="shiftEnvelope";
    // Same physical ROI, with enough pre-path support for every shift.
    // The full measurement path is assumed stable; ROI is evidence query only.
    const left=Math.max(lo,pre[0]?.x??Infinity),right=Math.min(hi,pre.at(-1)?.x??-Infinity);
    const shift=envelope?maxShift:0;
    const pairs=post.filter(p=>p.x>=left+shift-1e-7&&p.x<=right-shift+1e-7);
    let status="unknown",drop=null,slope=null;
    if((mode!=="sameDirectionMean"||dir===1)&&pairs.length>=3){
      // For same direction and equal velocity, phase and sampling grids match.
      // An unknown common lag cancels only if the delay is actually unchanged.
      let shifts=[0];
      if(envelope) {
        // Mean of piecewise-linear interpolation is piecewise linear in shift.
        // Its extrema occur at endpoints and pre-sample knot crossings.
        shifts=[-maxShift,maxShift,...pairs.flatMap(b=>pre.map(a=>a.x-b.x)).filter(x=>x>=-maxShift&&x<=maxShift)];
      }
      const drops=shifts.map(s=>pairs.reduce((sum,b)=>{
        const value=interp(pre,b.x+s);
        if(value===null)throw Error("unsupported interpolation");
        return sum+value-b.p;
      },0)/pairs.length);
      drop=Math.min(...drops);
      // Assumed 40-digit bounded interpass drift + 20-digit noise budget.
      // This is not a measured bound or an identifiability proof.
      slope=(drop-(envelope?allowance:0))/deltaZ;
      status=slope>=threshold?"accept":"reject";
    }
    const responsive=["uniformResponse","ridgeResponse","clogResponse"].includes(name);
    return {scenario:name,speed:v,preDelay_s:preDelay,postDelay_s:postDelay,post_dir:dir,drift_digits:drift,roi_mm:region,mode,matched_samples:pairs.length,status,drop_digits:drop===null?null:round(drop),lower_slope_digits_per_um:slope===null?null:round(slope),true_response:responsive};
  }
  const rows=[];
  for(const name of scenarios)for(const v of speeds)for(const a of delays)for(const b of delays)for(const dir of [1,-1])for(const drift of drifts)for(const region of regions)for(const mode of configs)rows.push(test(name,v,a,b,dir,drift,region,mode));
  function summarize(rs){return configs.map(mode=>{
    const a=rs.filter(r=>r.mode===mode), sum=pred=>a.filter(pred).length,acc=r=>r.status==="accept";
    return {mode,cases:a.length,eligible:sum(r=>r.status!=="unknown"),unknown:sum(r=>r.status==="unknown"),accepted_response:sum(r=>r.true_response&&acc(r)),response_cases:sum(r=>r.true_response),false_accept_no_response:sum(r=>!r.true_response&&acc(r)),no_response_cases:sum(r=>!r.true_response),clog_accept:sum(r=>r.scenario==="clogResponse"&&acc(r)),slip_accept:sum(r=>r.scenario==="slipMimic"&&acc(r))};
  });}
  const scoped=rows.filter(r=>r.drift_digits>=-40&&r.scenario!=="slipMimic");
  const high=rows.filter(r=>r.speed===80&&r.roi_mm===100&&r.post_dir===1&&r.scenario==="uniformResponse"&&r.drift_digits===0);
  const out={scope:"paired adjacent-path force-response diagnostic; synthetic 4um already-applied opening; no active controller, no hardware or safety evidence",parameters:{width_mm:W,adc_aperture_s:dt,delta_z_um:deltaZ,threshold_digits_per_um:threshold,assumed_drift_noise_allowance_digits:allowance,hidden_delays_s:delays,nominal_lag_s:.2,min_matched_samples:3,roi_mm:regions},summary:summarize(rows),bounded_non_slip:summarize(scoped),same_direction_fast_uniform:summarize(high),same_direction_fast_local_roi:summarize(rows.filter(r=>r.speed===80&&r.roi_mm===40&&r.post_dir===1&&r.scenario==="uniformResponse"&&r.drift_digits===0)),bounded_by_speed:speeds.map(v=>({speed:v,summary:summarize(scoped.filter(r=>r.speed===v&&r.roi_mm===100))})),violated_bound_no_response:summarize(rows.filter(r=>!r.true_response&&r.drift_digits===-140)),by_scenario:scenarios.map(s=>({scenario:s,summary:summarize(rows.filter(r=>r.scenario===s&&r.drift_digits===0&&r.roi_mm===100))})),rows};
  if(out.same_direction_fast_uniform.find(r=>r.mode==="shiftEnvelope").accepted_response<1)throw Error("high speed witness not recovered");
  return out;
}
const result = witnessStudy();
const compact = {...result, columns:Object.keys(result.rows[0]), rows:result.rows.map(x=>Object.values(x))};
console.log(JSON.stringify({...compact,rows:undefined},null,2).slice(0,-2)+',\n  "rows": [\n'+compact.rows.map(x=>'    '+JSON.stringify(x)).join(',\n')+'\n  ]\n}');
