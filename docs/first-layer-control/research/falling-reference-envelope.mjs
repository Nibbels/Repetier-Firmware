// Task0043: conditional synthetic reference envelope. No firmware or hardware.
function study(previous=null){
    const P=1500,A=500,dt=125,window=500,end=6000;
    const modes=["raw","apertureMax","fall500","fall1000","fall2000","fall4000","matchedOracle"];
    const taus=[200,800,1600,3200];
    const scenarios=["down","downNear","upDown","alternating","downThenExcess","stableExcess","absolute"];
    const assert=(x,s)=>{if(!x)throw Error(s)};
    const spec=(name,phase)=>{
        const at=500+phase;
        let initial=1000,events=[[at,600]],extra=300,extraAt=null,extraAfter=600;
        if(name==="downNear")extra=490;
        if(name==="upDown"){initial=600;events=[[at,1000],[at+500,600]];}
        if(name==="alternating"){initial=600;events=Array.from({length:8},(_,i)=>[at+i*375,i%2?600:1000]);}
        if(name==="downThenExcess")extraAt=at+1250;
        if(name==="stableExcess"){initial=600;events=[];extraAt=at;}
        if(name==="absolute")extra=1000;
        return {initial,events,extra,extraAt,extraAfter};
    };
    // Exact continuous first-order model in each piecewise-constant
    // input interval, analytically integrated over the ADC boxcar.
    // The outlet excess is a synthetic additive signal, not lagged.
    function apertures(s,tau,bias=0,initialState=s.initial){
        const {initial,events,extra,extraAt,extraAfter}=s;
        let input=initial,x=initialState,ix=0,t=0;
        const out=[];
        while(t<end){
            const stop=t+dt;
            let fsum=0,baseSum=0,rsum=0,maximum=-Infinity;
            while(t<stop){
                while(ix<events.length&&events[ix][0]===t){input=events[ix][1];++ix;}
                const next=Math.min(stop,ix<events.length?events[ix][0]:stop,
                    extraAt!==null&&t<extraAt?extraAt:stop);
                const n=next-t;
                assert(n>0,"duration");
                const exp=Math.exp(-n/tau);
                const integral=input*n+(x-input)*tau*(1-exp);
                baseSum+=integral;
                fsum+=integral+n*(extraAt!==null&&t>=extraAt?extraAfter:extra);
                rsum+=n*(input+bias);maximum=Math.max(maximum,input+bias);
                x=input+(x-input)*exp;t=next;
            }
            out.push({end:stop,force:Math.round(fsum/dt),base:baseSum/dt,
                raw:rsum/dt,max:maximum,actualEnd:x});
        }
        return out;
    }
    function evaluate(s,trace,mode,majority,initialEnvelope=s.initial){
        const tau=mode.startsWith("fall")?Number(mode.slice(4)):0;
        let state=initialEnvelope*256,sumF=0,sumR=0,above=0,n=0,first=null,falseBefore=0,absolute=0,additional=0;
        for(const z of trace){
            let R;
            if(mode==="raw")R=z.raw;
            else if(mode==="apertureMax")R=z.max;
            else if(mode==="matchedOracle")R=z.base;
            else{
                // Compare with pre-decay upper envelope, not end state.
                const peak=Math.max(state,z.max*256);
                assert(Number.isInteger(peak)&&peak>=0&&peak<=32767*256,"reference range");
                R=peak/256;
                const diff=peak-z.max*256;
                // Directed rounding: drop <= ideal implicit-Euler drop.
                // Product fits signed32 for magnitude<=32767, dt<=200ms.
                assert(diff*dt<=2147483647,"integer bound");
                state=peak-Math.floor(diff*dt/(tau+dt));
                assert(state>=z.max*256&&state<=peak,"release");
            }
            sumF+=z.force;sumR+=R;above+=Number(z.force>R+A);++n;
            if(n!==window/dt)continue;
            const abs=sumF>P*n;
            const adj=sumF-sumR>A*n && (!majority||above>n/2);
            const additionalOnly=!abs&&adj;
            absolute+=Number(abs);additional+=Number(additionalOnly);
            if(additionalOnly){
                if(s.extraAt===null||z.end<=s.extraAt)falseBefore++;
                else if(first===null)first=z.end-s.extraAt;
            }
            sumF=sumR=above=n=0;
        }
        return {absolute,additional,falseBefore,first};
    }
    if(previous!==null)return transitionStudy(spec,apertures,evaluate,previous);
    const data=[];
    let upperChecks=0;
    for(const name of scenarios)for(const plantTau of taus){
        const totals=Object.fromEntries(modes.flatMap(mode=>[false,true].map(majority=>[`${mode}:${Number(majority)}`,{
            mode,majority,cases:0,absoluteCases:0,absoluteBlocks:0,extraCases:0,falseCases:0,genuineHits:0,maxDelay:null,delaySum:0
        }])));
        for(let phase=0;phase<500;++phase){
            const s=spec(name,phase),trace=apertures(s,plantTau);
            // Independently check the claimed envelope bound in this
            // particular plant when its prerequisites are actually true.
            for(const filterTau of [500,1000,2000,4000]){
                if(filterTau<plantTau)continue;
                let R=s.initial*256;
                for(const z of trace){
                    const peak=Math.max(R,z.max*256);
                    assert(peak/256+1e-8>=z.base,"aperture bound");
                    R=peak-Math.floor((peak-z.max*256)*dt/(filterTau+dt));
                    assert(R/256+1e-8>=z.actualEnd,"end-state bound");
                    upperChecks+=2;
                }
            }
            let absExpected=0;
            for(let i=0;i<trace.length;i+=4)absExpected+=Number(trace.slice(i,i+4).reduce((a,z)=>a+z.force,0)>4*P);
            for(const k of Object.keys(totals)){
                const d=totals[k],z=evaluate(s,trace,d.mode,d.majority);
                assert(z.absolute===absExpected,"absolute invariant");
                if(d.mode==="matchedOracle"&&s.extraAt===null&&name!=="absolute")assert(!z.additional,"oracle false");
                d.cases++;d.absoluteCases+=Number(z.absolute>0);d.absoluteBlocks+=z.absolute;
                d.extraCases+=Number(z.additional>0);d.falseCases+=Number(z.falseBefore>0);
                if(z.first!==null){d.genuineHits++;d.maxDelay=Math.max(d.maxDelay??0,z.first);d.delaySum+=z.first;}
            }
        }
        for(const v of Object.values(totals)){
            const {delaySum,...row}=v;
            data.push({scenario:name,plantTau,...row,meanDelay:v.genuineHits?Number((delaySum/v.genuineHits).toFixed(3)):null});
        }
    }
    // Even a mathematically conservative decay cannot correct a wrong
    // reference, or unknown initial pressure. Separate adversarial controls.
    const near=spec("downNear",0);
    const biased=evaluate(near,apertures(near,800,-50),"fall2000",true,950);
    assert(biased.falseBefore>0,"reference error control");
    const unknown={initial:600,events:[],extra:300,extraAt:null,extraAfter:600};
    const unknownTrace=apertures(unknown,1600,0,1000);
    const underInit=evaluate(unknown,unknownTrace,"fall2000",true,600);
    const maxInit=evaluate(unknown,unknownTrace,"fall2000",true,1000);
    assert(underInit.falseBefore>0&&!maxInit.falseBefore,"initial state control");
    const stable=spec("stableExcess",0),stableTrace=apertures(stable,800);
    for(const mode of modes)for(const majority of [false,true])assert(evaluate(stable,stableTrace,mode,majority).first!==null,"steady genuine control");
    return {scope:"Synthetic exact first-order reference plant and aperture-integral diagnostics only; no physical material, firmware, timing or protection qualification",
        config:{P,A,dt,window,end,taus,modes,scenarios,phases:500},
        cases:scenarios.length*taus.length*500,policyCases:data.length*500,upperChecks,
        controls:{negative50DigitReferenceBias:biased,unknownInitialPressure:underInit,knownUpperInitialPressure:maxInit,steadyGenuine:"all policies detect"},
        data};
}
// Transition study reuses the same exact analytic model and verifies
// preserved comparator rows against the pinned original result.
function transitionStudy(spec,apertures,evaluate,previous){
    // Reuse the exact prior analytic plant and old policy comparator.
    const dt=125,P=1500,A=500,block=4,phases=500;
    const taus=[200,800,1600,3200];
    const names=["down","downNear","upDown","alternating","downThenExcess","stableExcess","absolute","alternatingExcess"];
    const modes=["raw","fall1000","fall2000","fall4000","hold500","hold1000","hold2000","hold4000"];
    const check=(v,s)=>{if(!v)throw Error(s)};
    function hold(s,trace,delay,initialHold=false) {
        // Ideal witness for each commanded transition, independent of
        // physical force. A transition at the publication boundary also
        // revokes adaptive admission; the old absolute block is untouched.
        let last=initialHold?0:-Infinity,ix=0,all=true,n=0,f=0,r=0,above=0;
        let absolute=0,additional=0,falseBefore=0,first=null,admitted=0,blocks=0,blocked=0;
        for(const z of trace) {
            while(ix<s.events.length&&s.events[ix][0]<=z.end)last=s.events[ix++][0];
            const valid=z.end-dt-last>=delay;
            // Each constituent aperture must be outside the hold; do
            // not re-admit a partially suspended block after timeout.
            all=all&&valid;n++;f+=z.force;r+=z.raw;above+=Number(z.force>z.raw+A);
            if(n!==block)continue;
            const abs=f>n*P;
            const add=!abs&&all&&f-r>n*A&&2*above>n;
            absolute+=Number(abs);additional+=Number(add);blocks++;
            admitted+=Number(all);blocked+=Number(!all);
            if(add){
                if(s.extraAt===null||z.end<=s.extraAt)falseBefore++;
                else if(first===null)first=z.end-s.extraAt;
            }
            n=f=r=above=0;all=true;
        }
        check(!n&&admitted+blocked===blocks,"coverage ledger");
        return {absolute,additional,falseBefore,first,admitted,blocks};
    }
    const data=[];
    let baselineChecks=0;
    for(const name of names)for(const tau of taus){
        const agg=Object.fromEntries(modes.map(mode=>[mode,{mode,absoluteBlocks:0,additionalCases:0,falseCases:0,genuineHits:0,maxDelay:null,delaySum:0,admitted:0,blocks:0}]));
        for(let phase=0;phase<phases;phase++){
            const s=spec(name==="alternatingExcess"?"alternating":name,phase);
            if(name==="alternatingExcess")s.extraAt=1500+phase;
            const trace=apertures(s,tau);
            let abs=0;for(let i=0;i<trace.length;i+=block)abs+=Number(trace.slice(i,i+block).reduce((a,z)=>a+z.force,0)>P*block);
            for(const mode of modes){
                const result=mode.startsWith("hold")?hold(s,trace,Number(mode.slice(4))):evaluate(s,trace,mode,true);
                check(result.absolute===abs,"absolute block invariant");
                const z=agg[mode];z.absoluteBlocks+=result.absolute;z.additionalCases+=Number(result.additional>0);
                z.falseCases+=Number(result.falseBefore>0);
                z.admitted+=result.admitted??trace.length/block;z.blocks+=trace.length/block;
                if(result.first!==null){z.genuineHits++;z.maxDelay=Math.max(z.maxDelay??0,result.first);z.delaySum+=result.first;}
            }
        }
        for(const z of Object.values(agg)){
            const row={scenario:name,plantTau:tau,mode:z.mode,phases,absoluteBlocks:z.absoluteBlocks,additionalCases:z.additionalCases,falseCases:z.falseCases,genuineHits:z.genuineHits,maxDelay:z.maxDelay,meanDelay:z.genuineHits?Number((z.delaySum/z.genuineHits).toFixed(3)):null,eligibleBlocks:z.admitted,allBlocks:z.blocks};
            if(name!=="alternatingExcess"&&!z.mode.startsWith("hold")){
                const expected=previous.data.find(x=>x.scenario===name&&x.plantTau===tau&&x.mode===z.mode&&x.majority);
                check(expected&&expected.absoluteBlocks===row.absoluteBlocks&&expected.extraCases===row.additionalCases&&expected.falseCases===row.falseCases&&expected.genuineHits===row.genuineHits&&expected.maxDelay===row.maxDelay&&expected.meanDelay===row.meanDelay,"previous oracle drift");
                baselineChecks++;
            }
            data.push(row);
        }
    }
    // Independent hand control: last transition at 500, 500ms hold.
    // 0..500 block revoked at boundary; 500..1000 held; 1000..1500 valid.
    const simple={initial:600,events:[[500,600]],extra:600,extraAt:0,extraAfter:600};
    const synthetic=Array.from({length:12},(_,i)=>({end:(i+1)*125,force:1200,raw:600}));
    const z=hold(simple,synthetic,500);
    check(z.admitted===1&&z.additional===1&&z.first===1500&&!z.absolute,"boundary hand oracle");
    const unknown={initial:600,events:[],extra:300,extraAt:null,extraAfter:600};
    const unknownTrace=apertures(unknown,1600,0,1000);
    const unknownNoHold=hold(unknown,unknownTrace,1000,false),unknownHold=hold(unknown,unknownTrace,1000,true);
    check(unknownNoHold.falseBefore>0,"unknown initial control");
    // A very small margin requires long settling even in first-order plant.
    const theoreticalMs=3200*Math.log(400/(500-490));
    check(theoreticalMs>10000,"near-threshold derived duration");
    return {scope:"Synthetic same-input transition hold comparison; exact command event oracle, no measured rate/plant or selected setting",config:{dt,P,A,block,phases,taus,names,modes},cases:names.length*taus.length*phases,policyCases:data.length*phases,baselineChecks,controls:{boundary:z,unknownInitialWithoutHold:unknownNoHold,unknownInitialWithHold:unknownHold,nearThresholdResidualSettleMs:theoreticalMs},data};
}
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
let prior=null;
if(process.argv.length===3){
    const raw=readFileSync(process.argv[2]);
    if(createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex")!=="3db0e343b7b225ca142d1ce509595b6778e88df6")throw Error("pinned original result changed");
    prior=JSON.parse(raw.toString("utf8"));
}else if(process.argv.length!==2)throw Error("optional original result JSON");
console.log(JSON.stringify(study(prior),null,2));
