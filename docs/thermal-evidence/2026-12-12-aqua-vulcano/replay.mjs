// Offline diagnostic, not firmware or a release test.
// From the evidence directory: node replay.mjs
import { readFileSync } from 'node:fs';
function study(csv, eventCsv) {
  const lines=csv.trim().split(/\r?\n/);
  const names=lines.shift().split(",");
  const rows=lines.map(l=>Object.fromEntries(l.split(",").map((v,i)=>[names[i],v])));
  const events=eventCsv.trim().split(/\r?\n/).slice(1).map(l=>l.split(","));
  const tm=s=>Math.round(s.split(":").reduce((v,x)=>v*60+Number(x),0)*1000);
  const require=(ok,msg)=>{if(!ok)throw Error(msg);};
  require(rows.length===820,"unexpected measurement count");
  for(const [p,n] of [["Aqua",393],["Vulcano",427]]){
    require(rows.filter(r=>r.printer===p).length===n,"printer count");
  }
  for(const r of rows){
    require(Number.isFinite(tm(r.time_recv)),"bad timestamp");
    for(const h of ["hotend","bed"]){
      require(Number.isFinite(+r[h+"_C"])&&+r[h+"_C"]>=0&&+r[h+"_C"]<=300,"temperature range");
      require([0,100,122,250].includes(+r[h+"_target_C"]),"target domain");
      require(Number.isInteger(+r[h+"_PWM_255"])&&+r[h+"_PWM_255"]>=0&&+r[h+"_PWM_255"]<=255,"duty domain");
    }
  }
  const groups=[];
  for(const p of ["Aqua","Vulcano"]){
    let seg=[];
    for(const a of rows.filter(r=>r.printer===p)){
      if(seg.length&&tm(a.time_recv)-tm(seg[seg.length-1].time_recv)>3000){groups.push({p,rows:seg});seg=[];}
      seg.push(a);
    }
    if(seg.length)groups.push({p,rows:seg});
  }
  const specs=[
    {name:"RFx000",kind:"rf",period:[12000,12000],hold:20},
    {name:"RFx000 gap-only candidate",kind:"rf",period:[12000,12000],hold:20,gap:true},
    {name:"Repetier 1.0.4 sample PID",kind:"rf",period:[30000,300000],hold:20,old:true},
    {name:"Repetier V2 configured example",kind:"v2",period:[12000,12000],hold:20},
    {name:"Marlin pinned defaults",kind:"marlin",period:[40000,60000],hold:[4,2],holdTime:[40000,20000]},
    {name:"Klipper defaults",kind:"klipper",period:[20000,60000],hold:5}
  ];
  function channel(g,h){
    const n=h?"bed":"hotend";
    return g.rows.map(r=>({t:tm(r.time_recv),x:+r[n+"_C"],target:+r[n+"_target_C"],power:+r[n+"_PWM_255"],stamp:r.time_recv}));
  }
  function samples(g,h,step,offset){
    const a=channel(g,h);
    const ev=events.filter(r=>r[0]===g.p&&r[2].startsWith(h?"TargetBed:":"TargetExtr0:")).map(r=>({t:tm(r[1]),target:+r[2].split(":")[1]}));
    let out=[],i=0;
    for(let t=a[0].t+offset;t<=a[a.length-1].t;t+=step){
      while(i+1<a.length&&a[i+1].t<=t)i++;
      const l=a[i],r=a[i+1]||l;
      let target=l.target;
      for(const e of ev)if(e.t>l.t&&e.t<=t&&e.t<=r.t)target=e.target;
      let x=l.x+(r.t===l.t?0:(r.x-l.x)*(t-l.t)/(r.t-l.t));
      out.push({t,x,target,power:l.power});
    }
    return out;
  }
  function monitor(spec,h,data){
    let mode="none", lastTarget=NaN,last=0,base=0,start=0,watch=null,stable=false,lowSince=null,approach=false,starting=false,goal=0,deadline=0,err=0,nRise=0,minRise=null,nHold=0,failed=null;
    const period=spec.period[h],hold=Array.isArray(spec.hold)?spec.hold[h]:spec.hold;
    const reject=(s,why)=>{failed={t:s.t,why,temp:+s.x.toFixed(3),target:s.target};};
    const rise=(s,b,minimum)=>{let d=s.x-b;nRise++;minRise=minRise===null?d:Math.min(minRise,d);if(d+1e-8<minimum)reject(s,"rise");};
    for(const s of data){
      const {t,x,target,power}=s,e=target-x,changed=target!==lastTarget;
      if(spec.kind==="klipper"){
        if(target<=0||x>=target-hold){
          approach=starting=false;
          if(x<=target+hold)err=0;
        }else{
          err+=target-hold-x;
          if(!approach){
            if(changed){approach=starting=true;goal=x+2;deadline=t+period;}
            else if(err>=120)reject(s,"deficit");
          }else if(x>=goal){
            nRise++;starting=false;err=0;goal=x+2;deadline=t+period;
          }else if(t>=deadline){approach=false;}
          else if(starting){goal=Math.min(goal,x+2);}
        }
      }else if(target<=0){
        mode="none";watch=null;stable=false;lowSince=null;
      }else if(spec.kind==="marlin"){
        const arm=()=>{watch=Math.trunc(x)<target-hold?{goal:Math.min(Math.trunc(x)+2,target-hold),end:t+period,base:Math.trunc(x)}:null;};
        if(changed){stable=false;lowSince=null;arm();}
        if(watch&&t>=watch.end){nRise++;let d=Math.trunc(x)-watch.base;minRise=minRise===null?d:Math.min(minRise,d);if(Math.trunc(x)<watch.goal)reject(s,"waypoint");else arm();}
        if(x>=target-hold){stable=true;lowSince=null;}
        else if(stable){nHold++;if(lowSince===null)lowSince=t;if(t-lowSince>=spec.holdTime[h])reject(s,"runaway");}
      }else if(spec.kind==="v2"){
        if(changed){mode=Math.abs(e)<hold/2?"hold":e<0?"cool":"full";last=t;base=start=x;}
        if(mode==="full"&&t-last>period){rise(s,base,1);last=t;base=x;}
        if(mode==="hold"){nHold++;if(Math.abs(e)>hold)reject(s,"hold");}
        if(Math.abs(e)<hold&&(mode==="cool"||(mode==="full"&&x>start+1))){mode="hold";last=t;}
        // V2 configurable example: assume non-full-range PID control, 20 C
        // range. These are comparison parameters, not a V2 universal default.
        if(e>20&&mode!=="full"){mode="full";last=t;base=start=x;}
        else if(e< -20)mode="cool";
      }else{
        if(changed)mode="none";
        if(mode!=="none"&&t-last>period){
          if(mode==="full"){rise(s,base,1);if(!failed){last=t;base=x;}}
          else{nHold++;if(Math.abs(e)>hold)reject(s,"hold");else last=t-period+1000;}
        }
        let enterFull=spec.old?e>20:(mode!=="hold"&&e>(spec.gap?19:20)&&power>0);
        if(enterFull){if(mode!=="full"){mode="full";last=t;base=x;}}
        else if(Math.abs(e)<=19&&mode!=="hold"){mode="hold";last=t;}
      }
      lastTarget=target;
      if(failed)break;
    }
    return {failed,nRise,minRise,nHold};
  }
  // Reject an accidental channel/target/PWM transposition before analysis.
  const aq=groups.find(g=>g.p==="Aqua");
  require(channel(aq,0).some(s=>s.target===250&&s.x===19.8&&s.power===255),"cold hotend control");
  require(channel(aq,1).some(s=>s.target===122&&s.x===20.1&&s.power===255),"bed retarget control");
  const results=[];
  for(const spec of specs)for(const h of [0,1])for(const p of ["Aqua","Vulcano"]){
    const step=spec.kind==="klipper"?1000:100;
    let runs=0, fails=[],minRise=null,riseChecks=0,holdChecks=0;
    for(const g of groups.filter(g=>g.p===p))for(let k=0;k<10;k++){
      const v=monitor(spec,h,samples(g,h,step,k*step/10));
      runs++;if(v.failed)fails.push(v.failed);
      if(v.minRise!==null)minRise=minRise===null?v.minRise:Math.min(minRise,v.minRise);
      riseChecks+=v.nRise;holdChecks+=v.nHold;
    }
    results.push({policy:spec.name,printer:p,heater:h?"bed":"hotend",runs,failed:fails.length,firstFailure:fails[0]||null,riseChecks,minRise:minRise===null?null:+minRise.toFixed(3),holdChecks});
  }
  let gains=[];
  for(const g of groups)for(const h of [0,1]){
    let a=channel(g,h),windows=[];
    for(let i=0;i<a.length;i++){
      let j=i;while(j<a.length&&a[j].t<a[i].t+12000)j++;
      if(j>=a.length||j===i)continue;
      if(a[i].target<=0||!a.slice(i,j+1).every(s=>s.power===255&&s.target===a[i].target))continue;
      const r=a[j],l=a[j-1];const x=l.x+(r.x-l.x)*(a[i].t+12000-l.t)/(r.t-l.t);
      windows.push({gain:x-a[i].x,start:a[i].stamp,temp:a[i].x});
    }
    if(windows.length){windows.sort((a,b)=>a.gain-b.gain);gains.push({printer:g.p,heater:h?"bed":"hotend",windows:windows.length,minGain:+windows[0].gain.toFixed(3),start:windows[0].start,temp:windows[0].temp});}
  }
  let dips=[];
  for(const [delta,seconds] of [[3,120],[6,60],[10,10],[12,20],[15,20],[21,5],[21,60]]){
    let outcomes={};
    for(const spec of specs.filter(s=>["RFx000","Marlin pinned defaults","Klipper defaults"].includes(s.name))){
      const step=spec.kind==="klipper"?1000:100;
      let data=[];for(let t=0;t<20000+(seconds+2)*1000;t+=step)data.push({t,x:250-(t>=20000&&t<20000+seconds*1000?delta:0),target:250,power:120});
      const v=monitor(spec,0,data);
      outcomes[spec.name]=v.failed?`${((v.failed.t-20000)/1000).toFixed(1)} s first violated check`:"none";
    }
    dips.push({delta,seconds,...outcomes});
  }
  // Synthetic stationary cold, mid-gap, and near-target plateaus. 
  let stalled=[];
  for(const temp of [20,230.5,238,247]){
    let outcomes={};
    for(const spec of specs){
      const step=spec.kind==="klipper"?1000:100;
      let data=[];for(let t=0;t<=360000;t+=step)data.push({t,x:temp,target:250,power:255});
      const v=monitor(spec,0,data);
      outcomes[spec.name]=v.failed?`${(v.failed.t/1000).toFixed(1)} s first violated check`:"none in 360 s";
    }
    stalled.push({temp,...outcomes});
  }
  return {groups:groups.map(g=>({printer:g.p,rows:g.rows.length,from:g.rows[0].time_recv,to:g.rows[g.rows.length-1].time_recv})),results,gains,dips,stalled};
}
console.log(JSON.stringify(study(readFileSync(new URL('m105.csv',import.meta.url),'utf8'),readFileSync(new URL('target-events.csv',import.meta.url),'utf8')),null,2));
