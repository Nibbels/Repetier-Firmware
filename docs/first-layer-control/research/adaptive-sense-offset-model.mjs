// Task0043 model-only first experiment, deterministic, no dependencies.
// Run with Node.js. Never a production regulator or safety qualification.
function experiment() {
  const dt=0.125, width=20, amplitude=2000;
  const speeds=[10,20,40,80];
  const round=(x,n=3)=>Number(x.toFixed(n));
  const stepResponse=speeds.map(v=>({
    speed_mm_s:v,samples_in_20mm:width/v/dt,
    travel_per_conversion_mm:v*dt,
    temporal_tau_0_5_peak_pct:round(100*(1-Math.exp(-width/v/0.5)),1),
    temporal_tau_3_peak_pct:round(100*(1-Math.exp(-width/v/3)),1),
    path_lambda_20_peak_pct:round(100*(1-Math.exp(-width/20)),1)
  }));
  function locate(v,dir) {
    const delay=.25,readLatency=.015, length=200, center=100,sigma=10;
    const pos=t=>dir===1?v*t:length-v*t;
    const field=x=>amplitude*Math.exp(-0.5*((x-center)/sigma)**2);
    let s=0,read=0,mid=0,aligned=0;
    for(let start=0; start+dt+readLatency<=length/v;start+=dt){
      let force=0;
      for(let k=0;k<32;k++) force+=field(pos(start+(k+.5)*dt/32-delay))/32;
      s+=force;read+=force*pos(start+dt+readLatency);mid+=force*pos(start+dt/2);aligned+=force*pos(start+dt/2-delay);
    }
    return {speed_mm_s:v,direction:dir,read_bias_mm:round(read/s-center),midpoint_bias_mm:round(mid/s-center),known_delay_bias_mm:round(aligned/s-center)};
  }
  const localization=speeds.flatMap(v=>[locate(v,1),locate(v,-1)]);
  const n=10, q0=3, normal=q=>1500+250*(q-q0);
  const fields={
    uniform:(x,y)=>500,
    edge:(x,y)=>1800*Math.exp(-((x-20)**2+(y-5)**2)/(2*12**2)),
    interior:(x,y)=>1800*Math.exp(-((x-50)**2+(y-50)**2)/(2*10**2)),
    flat:(x,y)=>0
  };
  const cells=Array.from({length:n*n},(_,i)=>({x:5+10*(i%n),y:5+10*Math.floor(i/n)}));
  const brim=cells.filter(({x,y})=>x===5||x===95||y===5||y===95);
  const stats=(values)=>({mae:round(values.reduce((s,x)=>s+Math.abs(x),0)/values.length,1),rmse:round(Math.sqrt(values.reduce((s,x)=>s+x*x,0)/values.length),1)});
  const spatial=Object.entries(fields).map(([name,f])=>{
    const rows=brim.map(({x,y})=>{const q=x<50?2:6;const raw=normal(q)+f(x,y);return {x,y,q,raw,residual:raw-normal(q)}});
    const mean=rows.reduce((s,r)=>s+r.residual,0)/rows.length;
    const rawMean=rows.reduce((s,r)=>s+r.raw-normal(q0),0)/rows.length;
    const hold=rows.filter(r=>r.y===5);
    const train=rows.filter(r=>r.y!==5);
    const available=rows.map(r=>`${r.x},${r.y}`);
    const covered=cells.filter(c=>available.includes(`${c.x},${c.y}`));
    const unobserved=cells.filter(c=>!available.includes(`${c.x},${c.y}`));
    return {field:name,brim_samples:rows.length,covered_cells:covered.length,total_cells:cells.length,global_residual:round(mean,1),global_raw_minus_reference:round(rawMean,1),global_unseen_mae:stats(unobserved.map(c=>mean-f(c.x,c.y))).mae,unseen_peak_true:round(Math.max(...unobserved.map(c=>f(c.x,c.y))),1),max_abs_observed_residual:round(Math.max(...rows.map(r=>Math.abs(r.residual))),1),held_out_edge_cells:hold.length,held_out_supported:hold.filter(r=>train.some(q=>q.x===r.x&&q.y===r.y)).length};
  });
  const result={scope:"analytic ideal rectangular step; synthetic aperture boxcar + known transport delay; noiseless oracle flow normalization; no firmware or hardware validation",parameters:{dt_s:dt,width_mm:width,amplitude_digits:amplitude,transport_delay_s:.25,read_latency_s:.015,spatial_grid:"10x10 over 100x100 mm, samples at perimeter cell centers, exact-cell support only"},stepResponse,localization,spatial};
  if(stepResponse.some(r=>r.path_lambda_20_peak_pct!==63.2)) throw Error("distance response");
  for(const a of localization) if(Math.abs(a.known_delay_bias_mm)>.1)throw Error("aligned centroid");
  if(spatial.some(r=>r.covered_cells!==36||r.held_out_supported!==0))throw Error("coverage");
  return result;
}
console.log(JSON.stringify(experiment(), null, 2));
