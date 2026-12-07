// Task0043: synthetic inverse-gap observability, never active motion.
function gapStudy(){
 const round=(v,n=2)=>Number(v.toFixed(n));
 const hs=[50,75,100,150,200], ms=[1.6,2,3], gains=[100,400,1000], ds=[4,10,20], Hs=[320,350,380], biases=[-80,0,80,180], noise=[[-10,10,-10],[0,0,0],[10,-10,10]];
 const targets=[100,200], candidates={};
 for(const d of ds){
   candidates[d]=Array.from({length:85},(_,i)=>40+2.5*i).map(h=>{
     const ratios=[];
     for(let j=0;j<=7;j++){
       const m=1.6+j*.2;
       for(const H of Hs){
         const f=(x)=>Math.pow(100/x,m);
         ratios.push((f(h)-f(h+d))/(f(h)-f(H)));
       }
     }
     return {h,lo:Math.min(...ratios),hi:Math.max(...ratios)};
   });
 }
 const rows=[];
 for(const h of hs)for(const m of ms)for(const A of gains)for(const d of ds)for(const H of Hs)for(const bias of biases)for(let ni=0;ni<noise.length;ni++){
   const [e1,e2,ep]=noise[ni], B=1500;
   const f=x=>B+A*Math.pow(100/x,m);
   const y1=f(h)+e1,y2=f(h+d)+e2,prime=f(H)+bias+ep;
   const R=y1-prime,D=y1-y2;
   let naive=null;
   if(R>D&&D>0)naive=d/(Math.pow(R/(R-D),1/2.3)-1);
   const Rlo=R-100,Rhi=R+100,Dlo=D-20,Dhi=D+20;
   // Conservative pair-difference interval within this *discrete* family;
   // not a continuous-parameter confidence interval or safety guarantee.
   const qlo=Rhi>0?Math.max(0,Dlo)/Rhi:Infinity;
   const qhi=Rlo>0?Dhi/Rlo:Infinity;
   const supported=Dhi>0&&Rhi>0?candidates[d].filter(c=>c.hi>=qlo-1e-10&&c.lo<=qhi+1e-10):[];
   const lo=supported[0]?.h??null,hi=supported.at(-1)?.h??null;
   const width=lo===null?null:hi-lo;
   const actionable=width!==null&&width<=20&&D>20;
   const bounded=bias<=80;
   if(bounded&&!(lo!==null&&lo<=h&&h<=hi))throw Error("bounded true hypothesis lost");
   rows.push({h,m,A,d,H,bias,noise:ni,excess:round(R),drop:round(D),naive:naive===null?null:round(naive),lo,hi,width,actionable,bounded,contains:lo!==null&&lo<=h&&h<=hi,naive_false_approach:targets.filter(t=>h<t&&naive!==null&&naive>t).length,interval_false_approach:targets.filter(t=>h<t&&actionable&&lo>t).length});
 }
 function summarize(rs){const na=rs.filter(r=>r.naive!==null),a=rs.filter(r=>r.actionable),withRange=rs.filter(r=>r.width!==null);return {cases:rs.length,naive_valid:na.length,naive_mae_um:round(na.reduce((s,r)=>s+Math.abs(r.naive-r.h),0)/Math.max(1,na.length)),naive_false_approach:rs.reduce((s,r)=>s+r.naive_false_approach,0),range_available:withRange.length,range_contains:rs.filter(r=>r.contains).length,mean_range_width_um:round(withRange.reduce((s,r)=>s+r.width,0)/Math.max(1,withRange.length)),narrow_evidence:a.length,narrow_evidence_pct:round(100*a.length/rs.length),interval_false_approach:rs.reduce((s,r)=>s+r.interval_false_approach,0)}}
 const bounded=rows.filter(r=>r.bounded),violated=rows.filter(r=>!r.bounded);
 const out={scope:"discrete synthetic inverse problem, known opening increment; same Q, synthetic prime reference with bounded additive mismatch; no physical calibration or motion authorization",parameters:{h_um:hs,power:ms,gain_digits_at_100um:gains,opening_um:ds,prime_gap_um:Hs,prime_bias_digits:biases,noise_digits:noise,assumed_reference_bias_bound_digits:80,assumed_each_read_error_digits:10,assumed_exponent_grid:[1.6,1.8,2,2.2,2.4,2.6,2.8,3],candidate_gap_grid_um:[40,250,2.5],illustrative_target_gaps_um:targets,narrow_width_um:20},bounded:summarize(bounded),out_of_bound:summarize(violated),by_opening:ds.map(d=>({d,...summarize(bounded.filter(r=>r.d===d))})),by_gap:hs.map(h=>({h,...summarize(bounded.filter(r=>r.h===h))})),example:rows.find(r=>r.h===100&&r.m===2&&r.A===400&&r.d===4&&r.H===350&&r.bias===0&&r.noise===1),rows};
 return out;
}
const result=gapStudy();
const compact={...result,columns:Object.keys(result.rows[0]),rows:result.rows.map(x=>Object.values(x))};
console.log(JSON.stringify({...compact,rows:undefined},null,2).slice(0,-2)+',\n  "rows": [\n'+compact.rows.map(x=>'    '+JSON.stringify(x)).join(',\n')+'\n  ]\n}');
