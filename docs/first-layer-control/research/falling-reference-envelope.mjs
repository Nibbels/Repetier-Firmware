// Task0043: conditional synthetic reference envelope. No firmware or hardware.
function study(){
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
console.log(JSON.stringify(study(),null,2));
