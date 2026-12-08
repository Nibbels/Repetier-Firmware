// Task0043: synthetic slow Andruck comparison; not firmware.
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
function study(p) {
    // All coefficients are invented probes inherited from the analytic
    // envelope; no real material identification, protection or firmware.
    const dt=.025,N=5,rows=8,length=100,travel=16,cap=30,step=4,settle=10;
    const modes=["absolute","add500","relative150","relativeMatched","addClipped"];
    const speeds=[10,40,80],windows=[500,1000,2000],lags=[.2,.8];
    const cases=["uniform","variable","ridge","outlet","clog","slip","drop","unsupported","referenceLost"];
    const assert=(x,s)=>{if(!x)throw Error(s)};
    const rnd=x=>Number(x.toFixed(3));
    const ref=(m,q)=>m.Ffree*q+m.K*Math.pow(q,.7)*(p.reference_gap_mm/p.hPrime)**2;
    const knot=(m,q)=>ref(m,.5)+2*(q-.5)*(ref(m,1)-ref(m,.5));
    const empty=()=>({n:0,f:0,r:0,c:0,support:true});
    function decision(m,w,mode){
        assert(w.n>0,"empty");
        const f=w.f/w.n,r=w.r/w.n;let limit=m.P;
        if(w.support&&mode!=="absolute"){
            if(mode==="add500")limit=Math.min(limit,r+p.delta);
            if(mode==="relative150")limit=Math.min(limit,1.5*r);
            if(mode==="relativeMatched")limit=Math.min(limit,r*(1+p.delta/ref(m,1)));
            if(mode==="addClipped")limit=w.c/w.n;
        }
        assert(limit>0&&limit<=m.P+1e-8,"ceiling");
        return {limit,raise:f>limit,adapted:w.support&&mode!=="absolute"};
    }
    function make(m,mode,ms){
        let w=empty(),last=0,epoch=-1;
        const n=ms/125,state={blocks:0,wouldRaise:0,fallback:0,gaps:0,duplicates:0,invalid:0};
        return {state,reset(){w=empty();},visit(s,currentEpoch,canAct){
            if(s.seq===last){state.duplicates++;return null;}
            if(last&&s.seq!==last+1){state.gaps++;w=empty();}
            last=s.seq;
            if(epoch!==currentEpoch){w=empty();epoch=currentEpoch;}
            if(!s.eligible||s.epoch!==currentEpoch||!canAct){state.invalid++;w=empty();return null;}
            w.n++;w.f+=s.f;w.r+=s.r;w.c+=s.c;w.support=w.support&&s.support;
            if(w.n<n)return null;
            assert(w.n===n,"block length");
            const z=decision(m,w,mode);w=empty();state.blocks++;
            state.wouldRaise+=Number(z.raise);state.fallback+=Number(mode!=="absolute"&&!z.adapted);
            return z;
        }};
    }
    const m=p.materials[1],s=(seq,f=1400,r=600,eligible=true,support=true,epoch=1)=>({seq,f,r,c:Math.min(m.P,r+p.delta),eligible,support,epoch});
    let ctl=make(m,"add500",500),z;
    assert(ctl.visit(s(1),1,true)===null,"first");assert(ctl.visit(s(1),1,true)===null,"duplicate");
    assert(ctl.visit(s(2),1,true)===null,"second");assert(ctl.visit(s(4),1,true)===null,"gap");
    assert(ctl.visit(s(5,1400,600,false),1,true)===null,"invalid");
    assert(ctl.visit(s(6),1,false)===null,"unsettled");
    assert(ctl.visit(s(7),2,true)===null,"epoch");
    for(let i=8;i<12;i++)z=ctl.visit(s(i,1400,600,true,true,2),2,true);
    assert(z.raise&&z.limit===1100&&ctl.state.duplicates===1&&ctl.state.gaps===1,"positive");
    ctl=make(m,"add500",500);
    for(let i=1;i<=4;i++)z=ctl.visit(s(i,1400,600,true,i!==2),1,true);
    assert(!z.raise&&!z.adapted&&z.limit===1500,"fallback");
    const a=decision(m,{n:2,f:2800,r:2000,c:2600,support:true},"add500"),b=decision(m,{n:2,f:2800,r:2000,c:2600,support:true},"addClipped");
    assert(!a.raise&&b.raise&&a.limit===1500&&b.limit===1300,"clipping order");
    function run(m,scenario,v,tau,ms,mode) {
        const open=mode==="open", cs=open?modes.map(k=>make(m,k,ms)):[make(m,mode,ms)];
        let row=0,x=0,wait=0,tick=0,epoch=1,seq=0,live=true,force=ref(m,.75);
        let target=0,applied=0,stable=0,ap=empty(),eligibleAll=true,apEpoch=epoch,pending=null;
        let dist=0,over=0,excess=0,unclosed=0,lift=0,clogLift=0,slipLift=0;
        const reset=()=>{epoch++;for(const c of cs)c.reset();};
        const alpha=1-Math.exp(-dt/tau);
        while(row<rows){
            const printing=wait===0;
            if(scenario==="referenceLost"&&row>=4&&live){live=false;reset();}
            let q=printing?.75:0,area=1,outlet=1,bias=0,delivery=1,clog=0,extra=0;
            if(scenario==="variable"&&printing){q=Math.floor(x/8)%2?1:.5;area=row%2?1.25:1;}
            if(scenario==="unsupported"&&printing)q=Math.floor(x/8)%2?1.25:.75;
            if(scenario==="ridge")bias=-15*Math.exp(-.5*((x-45)/12)**2);
            if(scenario==="outlet"){outlet=row<4?.5:2;area=row<4?1:1.25;}
            if(scenario==="clog"&&row>=2&&row<6)clog=500;
            if(scenario==="slip"&&row>=2&&row<6)delivery=.6;
            if(!live)extra=200;
            applied=Math.min(target,applied+25*dt);
            const actual=Math.round(applied*1.28)/1.28;
            stable=Math.abs(target-actual)<=.78125?stable+1:0;
            const gap=p.manual_gap_mm+(actual+bias)/1000,Q=q*delivery;
            const raw=printing?m.Ffree*Q+m.K*Math.pow(Q,.7)*outlet*(p.reference_gap_mm/gap)**2+clog+extra:0;
            force+=(raw-force)*alpha;
            const eligible=printing&&x>=v*.25&&stable>=settle;
            const support=live&&printing&&q>=.5&&q<=1&&ref(m,1)<m.P;
            if(!ap.n)apEpoch=epoch;
            ap.n++;ap.f+=force+10*Math.sin(tick*1.618)+5*Math.cos(tick*.37);
            ap.support=ap.support&&support;
            eligibleAll=eligibleAll&&eligible&&apEpoch===epoch;
            if(support){const f=knot(m,q);ap.r+=f;ap.c+=Math.min(m.P,f+p.delta);}
            if(ap.n===N){
                seq++;
                if(!(scenario==="drop"&&row>=2&&row<5&&seq%5===0)){
                    assert(!pending,"pending");
                    pending={due:tick+1,seq,f:ap.f/N,r:ap.r/N,c:ap.c/N,support:ap.support,eligible:eligibleAll,epoch:apEpoch};
                }
                ap=empty();eligibleAll=true;
            }
            if(pending&&pending.due===tick){
                const canAct=eligible&&pending.epoch===epoch;
                for(const c of cs){
                    const d=c.visit(pending,epoch,canAct);
                    if(!open&&d?.raise){
                        const next=Math.min(cap,target+step);
                        assert(next>=target&&next<=cap&&canAct,"positive cap");
                        if(next>target){if(clog)clogLift+=next-target;if(delivery<1)slipLift+=next-target;target=next;stable=0;}
                    }
                }
                pending=null;
            }
            if(printing){
                const ds=Math.min(v*dt,length-x),width=p.commanded_area_mm2*area*delivery/gap+(1-Math.PI/4)*gap;
                dist+=ds;over+=Number(force>m.P)*ds;excess+=Math.max(0,force-m.P)*ds;
                unclosed+=Number(width<p.pitch_mm||width<gap)*ds;lift+=actual*ds;
                x+=ds;if(x>=length-1e-8){x=length;wait=travel;reset();}
            }else if(--wait===0){row++;x=0;reset();}
            assert(++tick<100000,"termination");
        }
        assert(Math.abs(dist-rows*length)<1e-6,"distance");
        if(open){assert(cs.every(c=>c.state.blocks===cs[0].state.blocks),"matched evidence");return cs.map(c=>[c.state.blocks,c.state.wouldRaise,c.state.fallback]);}
        return [rnd(100*over/dist),rnd(excess/dist),rnd(100*unclosed/dist),rnd(lift/dist),target,clogLift,slipLift,cs[0].state.blocks,cs[0].state.fallback];
    }
    const data=[],common=[];
    for(const m of p.materials)for(const scenario of cases)for(const v of speeds)for(const tau of lags)for(const ms of windows){
        for(const mode of modes)data.push([m.name,scenario,v,tau,ms,mode,...run(m,scenario,v,tau,ms,mode)]);
        common.push([m.name,scenario,v,tau,ms,run(m,scenario,v,tau,ms,"open")]);
    }
    const summary=[];
    for(const mode of modes)for(const ms of windows)for(const subset of ["normal","all"]){
        const d=data.filter(a=>a[5]===mode&&a[4]===ms&&(subset==="all"||["uniform","variable","ridge","outlet"].includes(a[1])));
        const avg=i=>rnd(d.reduce((n,a)=>n+a[i],0)/d.length);
        summary.push({mode,ms,subset,n:d.length,over:avg(6),excess:avg(7),unclosed:avg(8),lift:avg(9),noDecision:d.filter(a=>!a[13]).length});
    }
    const commonSummary=[];
    for(const [i,mode] of modes.entries())for(const ms of windows){
        const d=common.filter(a=>a[4]===ms).map(a=>a[5][i]);
        commonSummary.push({mode,ms,blocks:d.reduce((n,a)=>n+a[0],0),wouldRaise:d.reduce((n,a)=>n+a[1],0),fallback:d.reduce((n,a)=>n+a[2],0)});
    }
    return {scope:"Synthetic closed-loop and identical open-loop observations; no physical material, firmware, or safety proof",config:{dt,N,rows,length,travel,cap,step,settle,modes,speeds,windows,lags,cases,parameters:p},controls:"duplicate/gap/invalid/epoch/unsettled reset, supported positive request, unsupported fallback, clipping-order counterexample PASS",columns:["material","scenario","speed","lag","windowMs","mode","overPct","excessDigits","unclosedPct","meanLiftUm","targetUm","clogLiftUm","slipLiftUm","blocks","fallback"],summary,commonSummary,data,common};
}
const raw=readFileSync(process.argv[2]);
if(createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex")!=="7b0a6ba74713c246ac1a8e537a65d36d05d908a8")throw Error("pinned Andruck input changed");
console.log(JSON.stringify(study(JSON.parse(raw.toString("utf8")).parameters)));
