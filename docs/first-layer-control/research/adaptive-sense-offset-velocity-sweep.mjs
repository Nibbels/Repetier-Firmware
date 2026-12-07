// Synthetic model only; no production motion authorization.
function sweepStudy(){
 const dt=.125, rates=[.2,.4,.6,.8,1,1.4,1.8], ePerPath=.1, area=Math.PI*1.75**2/4;
 const materials=[{name:"Flex-like",B:220,K:780,n:.9,P:900},{name:"PLA-like",B:240,K:850,n:.8,P:1500},{name:"PETG-like",B:350,K:1750,n:.8,P:3300}];
 const round=(x,n=3)=>Number(x.toFixed(n)), cases=[];
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 for(const m of materials)for(const tau of [.125,.35,.8])for(const dwell of [.5,1,2])for(const condition of ["steady","drift","slip"]){
   const f=v=>m.B+m.K*Math.pow(v,m.n);
   let t=0,path=0,force=f(rates[0]), stopped=false, maxReading=force, samples=0, asc=[],desc=[];
   function plateau(v){
     let a=[],cross=false;
     for(let i=0;i<Math.round(dwell/dt);i++){
       let sum=0;
       for(let j=0;j<8;j++){
         const sub=dt/8;
         // Hidden mechanical feed loss, not directly visible from the E command.
         const actual=condition==="slip"&&v>=.8?v*.55:v;
         const target=f(actual)+(condition==="drift"?18*t:0);
         force+=(target-force)*(1-Math.exp(-sub/tau));t+=sub;path+=v/ePerPath*sub;sum+=force;
       }
       const measurement=sum/8+10*Math.sin(samples*1.618)+5*Math.cos(samples*.37);samples++;
       a.push(measurement);maxReading=Math.max(maxReading,measurement);
       if(measurement>m.P){cross=true;stopped=true;break;}
     }
     const tail=a.slice(-4),value=mean(tail),range=Math.max(...tail)-Math.min(...tail);
     const stable=!cross&&tail.length===4&&range<=Math.max(30,.025*value);
     return {v,value:round(value),range:round(range),stable,cross,samples:tail.length,actual_time:round(t)};
   }
   for(const v of rates){const p=plateau(v);asc.push(p);if(p.cross)break;}
   // If the synthetic ceiling was crossed, no extra sweep is authorized.
   // Return sweep here is offline comparator only for complete non-crossing prefixes.
   const completed=asc.filter(p=>!p.cross);
   if(!stopped)for(const v of [...completed].reverse().map(p=>p.v)){const p=plateau(v);desc.push(p);if(p.cross)break;}
   const candidates=completed.filter(p=>p.stable);
   const paired=candidates.filter(p=>desc.some(q=>q.v===p.v&&q.stable&&Math.abs(q.value-p.value)<=Math.max(40,.04*p.value)));
   function metrics(points){
     let errors=[],unknown=0;
     for(let i=1;i<rates.length;i++){
       const v=(rates[i-1]+rates[i])/2;
       // No interpolation across an unobserved knot or outside admitted domain.
       const l=points.find(p=>p.v===rates[i-1]),h=points.find(p=>p.v===rates[i]);
       if(!l||!h||h.value<l.value){unknown++;continue;}
       errors.push(Math.abs((l.value+h.value)/2-f(v)));
     }
     return {knots:points.length,predictions:errors.length,unknown,mae:errors.length?round(mean(errors)):null,max_error:errors.length?round(Math.max(...errors)):null};
   }
   cases.push({material:m.name,tau,dwell,condition,ceiling:m.P,ceiling_crossed:stopped,peak:round(maxReading),elapsed_s:round(t),path_mm:round(path),ascending:asc,descending:desc,all_tail:metrics(completed),stable_tail:metrics(candidates),paired:metrics(paired)});
 }
 const sum=(rs,mode)=>{
   let n=0,err=0,maxErr=0;for(const r of rs){const q=r[mode];n+=q.predictions;err+=(q.mae||0)*q.predictions;maxErr=Math.max(maxErr,q.max_error||0);}
   return {predictions:n,possible:rs.length*6,coverage_pct:round(100*n/(rs.length*6),1),mae_digits:n?round(err/n,1):null,max_error_digits:n?round(maxErr,1):null};
 };
 const summarize=rs=>({cases:rs.length,ceiling_crossings:rs.filter(r=>r.ceiling_crossed).length,all_tail:sum(rs,"all_tail"),stable_tail:sum(rs,"stable_tail"),paired:sum(rs,"paired")});
 return {scope:"synthetic E-velocity plateaus, first-order process response, deterministic noise and hypothetical ceiling; no physical material law, hard-limit proof or new motion authorization",parameters:{e_rates_mm_s:rates,filament_diameter_mm:1.75,nominal_e_per_xy_mm:ePerPath,volumetric_rates_mm3_s:rates.map(v=>round(area*v)),adc_period_s:dt,tail_samples:4,materials},steady:summarize(cases.filter(r=>r.condition==="steady")),by_condition:["steady","drift","slip"].map(c=>({condition:c,...summarize(cases.filter(r=>r.condition===c))})),by_dwell:[.5,1,2].map(d=>({dwell:d,...summarize(cases.filter(r=>r.condition==="steady"&&r.dwell===d))})),cases};
}
console.log(JSON.stringify(sweepStudy(), null, 2));
