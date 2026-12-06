// Task0043 spatial observation experiment. Synthetic only, no production authority.
function spatialStudy(){
  const W=100,dt=.125, speeds=[10,20,40,80], fields=["flat","uniform","ridge","broad","interior","twoZones"], bands=[10,30,70,90], queries=[10.9,30.9,50,70.9,90.9];
  const round=(v,n=2)=>Number(v.toFixed(n)), median=a=>{const b=[...a].sort((a,b)=>a-b);return b.length%2?b[b.length>>1]:(b[b.length/2-1]+b[b.length/2])/2;};
  const f=(name,x,y)=>{
    const g=(a,b,sx,sy)=>Math.exp(-.5*((x-a)/sx)**2-.5*((y-b)/sy)**2);
    return name==="flat"?0:name==="uniform"?1000:name==="ridge"?1800*g(32,31,9,16):name==="broad"?1000*g(50,50,55,60):name==="interior"?1800*g(50,50,10,7):1400*g(24,28,12,16)-1000*g(72,73,11,14);
  };
  const global=t=>500+2.2*t+190*Math.sin(t/23); // unknown additive drift
  const configurations=[
    {name:"raw5",nx:5,ny:5,center:false,capacity:25,both:false},
    {name:"raw5both",nx:5,ny:5,center:false,capacity:25,both:true},
    {name:"center5single",nx:5,ny:5,center:true,capacity:25,both:false},
    {name:"center5",nx:5,ny:5,center:true,capacity:25,both:true},
    {name:"center10",nx:10,ny:10,center:true,capacity:100,both:true},
    {name:"center3x5",nx:3,ny:5,center:true,capacity:15,both:true},
    {name:"sparse16",nx:5,ny:10,center:true,capacity:16,both:true},
    {name:"sparse16wide",nx:3,ny:10,center:true,capacity:16,both:true}
  ];
  function simulate(name,v,delay,drift,config){
    let t0=0, map=new Map(), samples=0, admitted=0, records=0, evictions=0;
    const cx=x=>Math.min(config.nx-1,Math.floor(x/W*config.nx)),cy=y=>Math.min(config.ny-1,Math.floor(y/W*config.ny)),key=(x,y)=>cy(y)*config.nx+cx(x);
    function acquire(y,dir,lane){
      const samples=[];
      for(let end=dt;end<=W/v+1e-8;end+=dt){
        // actual hidden pure lag with rectangular aperture; bound used for admission is 100..300ms
        if(end-dt-delay<0||end-.425<0||end-.1>W/v)continue;
        const pos=t=>dir===1?v*t:W-v*t;
        let signal=0;
        for(let k=0;k<16;k++){
          const ts=end-dt+(k+.5)*dt/16;
          signal+=(f(name,pos(ts-delay),y)+(drift?global(t0+ts):0))/16;
        }
        signal+=18*Math.sin(lane*13.4+end*27.3)+8*Math.cos(end*11+lane);
        const mid=pos(end-(.1+.425)/2),lo=Math.min(pos(end-.425),pos(end-.1)),hi=Math.max(pos(end-.425),pos(end-.1));
        samples.push({x:mid,y,lo,hi,signal,end,dir});
      }
      t0+=W/v+.45;
      return samples;
    }
    function addLane(y,dir,lane){
      const obs=acquire(y,dir,lane), baseline=config.center?median(obs.map(a=>a.signal)):0;
      const bins=new Map();samples+=obs.length;
      for(const s of obs){
        if(cx(s.lo)!==cx(s.hi))continue;
        admitted++;const k=key(s.x,y);
        const b=bins.get(k)||{sum:0,count:0};
        b.sum+=s.signal-baseline;b.count++;bins.set(k,b);
      }
      for(const [k,b] of bins){
        if(b.count<2)continue;
        const old=map.get(k)||{plus:0,minus:0,np:0,nm:0,age:lane};
        const mean=b.sum/b.count;
        if(dir>0){old.plus+=mean;old.np++;}else{old.minus+=mean;old.nm++;}
        old.age=lane;
        map.set(k,old);records++;
        if(map.size>config.capacity){
          // eviction: prefer bidirectional evidence, then amplitude, then recency;
          // only entries actually retained are considered, not an oracle full map.
          const rank=e=>{const a=e[1];return (a.np&&a.nm?10000:0)+Math.abs((a.plus+a.minus)/(a.np+a.nm))+.0001*a.age;};
          const victim=[...map.entries()].sort((a,b)=>rank(a)-rank(b)||a[0]-b[0])[0];
          map.delete(victim[0]);evictions++;
        }
      }
    }
    let lane=0;
    // Each band has four distinct adjacent lanes, 2 in each direction.
    // 50 mm band is entirely held out. No test-path force used by prediction.
    for(const y of bands)for(const [dy,dir] of [[-.9,1],[-.3,-1],[.3,1],[.6,-1]])addLane(y+dy,dir,lane++);
    const evalRows=[];
    for(const y of queries){
      const center=median(Array.from({length:200},(_,i)=>f(name,(i+.5)*.5,y)));
      for(let x=2.5;x<100;x+=5){
        const truth=f(name,x,y)-center,absTruth=f(name,x,y),e=map.get(key(x,y));
        let p=null, disagreement=null;
        if(e&&(!config.both||e.np&&e.nm)){
          const plus=e.np?e.plus/e.np:0,minus=e.nm?e.minus/e.nm:0;
          disagreement=e.np&&e.nm?Math.abs(plus-minus):null;
          if(!config.both||disagreement<=300)p=config.both?(plus+minus)/2:(e.plus+e.minus)/(e.np+e.nm);
        }
        evalRows.push({x,y,truth,absTruth,p,disagreement});
      }
    }
    const a=evalRows.filter(x=>x.p!==null), u=evalRows.filter(x=>x.y===50&&x.p!==null);
    const flagged=a.filter(x=>x.p>300),trueHigh=evalRows.filter(x=>x.truth>300);
    return {field:name,speed:v,delay_s:delay,drift,mode:config.name,query_count:evalRows.length,predicted:a.length,coverage_pct:a.length,interior_predictions:u.length,admitted_pct:round(100*admitted/samples),retained:map.size,records,evictions,
      mae_relative:a.length?round(a.reduce((s,x)=>s+Math.abs(x.p-x.truth),0)/a.length):null,
      mae_absolute:a.length?round(a.reduce((s,x)=>s+Math.abs(x.p-x.absTruth),0)/a.length):null,
      // Unknown is not treated as normal: recall denominator includes all true local highs.
      true_high:trueHigh.length,true_flagged:flagged.filter(x=>x.truth>300).length,false_flagged:flagged.filter(x=>x.truth<=300).length,
      high_uncovered:trueHigh.filter(x=>x.p===null).length,unknown_abs_peak:round(Math.max(0,...evalRows.filter(x=>x.p===null).map(x=>x.absTruth)))};
  }
  const rows=[];
  for(const name of fields)for(const v of speeds)for(const delay of [.1,.2,.3])for(const drift of [false,true])for(const config of configurations)rows.push(simulate(name,v,delay,drift,config));
  if(rows.some(r=>r.interior_predictions!==0))throw Error("held-out band extrapolation");
  const summarize=rows=>configurations.map(c=>{
    const a=rows.filter(r=>r.mode===c.name),sum=k=>a.reduce((s,r)=>s+r[k],0), covered=sum("predicted");
    return {mode:c.name,rows:a.length,coverage_pct:round(100*covered/sum("query_count")),admitted_pct:round(a.reduce((s,r)=>s+r.admitted_pct,0)/a.length),mae_relative:covered?round(a.reduce((s,r)=>s+(r.mae_relative||0)*r.predicted,0)/covered):null,true_high_recall_pct:round(100*sum("true_flagged")/Math.max(1,sum("true_high"))),false_high:sum("false_flagged"),true_high:sum("true_flagged"),unknown_high:sum("high_uncovered"),heldout_predictions:sum("interior_predictions"),evictions:sum("evictions"),mae_absolute:covered?round(a.reduce((s,r)=>s+(r.mae_absolute||0)*r.predicted,0)/covered):null};
  });
  const result={scope:"offline observation only; synthetic normalized force field and additive drift; completed training-lane median; no Z changes, actual motion or safety claims",parameters:{width_mm:W,adc_aperture_s:dt,attribution_bracket_s:[.1,.425],hidden_delays_s:[.1,.2,.3],training_bands_mm:bands,held_out_y_mm:50,min_samples_per_cell_lane:2,max_opposite_direction_disagreement_digits:300,high_threshold_digits:300},configurations,summary:summarize(rows),drift_flat:summarize(rows.filter(r=>r.field==="flat"&&r.drift)),uniform:summarize(rows.filter(r=>r.field==="uniform"&&!r.drift)),broad:summarize(rows.filter(r=>r.field==="broad")),by_speed:speeds.map(v=>({speed:v,summary:summarize(rows.filter(r=>r.speed===v))})),rows};
  return result;
}
console.log(JSON.stringify(spatialStudy(), null, 2));
