// Task0043: bounded Andruck allowance vs outlet resistance and closure.
// Usage: node adaptive-sense-offset-andruck.mjs <adaptive-sense-offset-envelope.json>
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
function study(p) {
    // Same analytic thin-gap/ideal closure model as the existing envelope
    // study, extending its comparison geometry and Andruck choices.
    const {materials,pitch_mm:pitch,commanded_area_mm2:A0,manual_gap_mm:hManual,reference_gap_mm:hRef}=p;
    const hPrime=.35,delta=500;
    const c=1-Math.PI/4,round=(x,n=3)=>x===null?null:Number(x.toFixed(n));
    const close=A=> {
        const d=pitch*pitch-4*c*A;
        if(d<0)throw Error("unsupported closure branch");
        return 2*A/(pitch+Math.sqrt(d));
    };
    const reference=(m,q)=>m.Ffree*q+m.K*Math.pow(q,.7)*(hRef/hPrime)**2;
    const policies=["absolute","add500","relative150","relativeMatched"];
    const rows=[];
    for(const m of materials)for(const q of [.5,1,1.5,2])
    for(const areaScale of [1,1.25])for(const outlet of [.5,1,2])
    for(const delivery of [1,.6])for(const clog of [0,500]){
        const ref=reference(m,q),refNominal=reference(m,1);
        // An above-ceiling reference is not safely acquirable in this
        // illustrative plant, and no dynamic extrapolation is supplied.
        const supported=ref<m.P;
        const actual=q*delivery,free=m.Ffree*actual+clog,K=m.K*Math.pow(actual,.7)*outlet;
        const force=h=>free+K*(hRef/h)**2;
        const maxH=close(A0*areaScale*delivery);
        const candidates=policies.map(policy=>{
            let limit=m.P;
            if(supported){
                if(policy==="add500")limit=Math.min(limit,ref+delta);
                if(policy==="relative150")limit=Math.min(limit,1.5*ref);
                if(policy==="relativeMatched")limit=Math.min(limit,ref*(1+delta/refNominal));
            }
            if(!(limit>0&&limit<=m.P))throw Error("absolute ceiling");
            const minH=limit>free?hRef*Math.sqrt(K/(limit-free)):null;
            const need=minH===null?null:Math.max(hManual,minH);
            const status=need===null?"free_at_or_above_limit":need>maxH+1e-12?"closure_conflict":"compatible";
            if(need!==null&&(need<hManual||force(need)>limit+1e-8))throw Error("solution");
            if(status==="compatible"&&(A0*areaScale*delivery/need+c*need<pitch-1e-10||need>pitch))throw Error("closure");
            return {policy,limit,need,status};
        });
        if(!supported&&candidates.some(z=>z.limit!==m.P))throw Error("fallback");
        if(q===1&&Math.abs(candidates[1].limit-candidates[3].limit)>1e-8)throw Error("matched policy");
        // Lower target force cannot decrease the required positive opening.
        for(const z of candidates.slice(1)){
            const a=candidates[0];
            if(z.need!==null&&(a.need===null||z.need<a.need-1e-10))throw Error("monotonic lift");
        }
        for(const z of candidates) rows.push([m.name,q,areaScale,outlet,delivery,clog,z.policy,supported,
            round(ref),m.P,round(z.limit),round(force(hManual)),round(free),round(maxH*1000),
            z.need===null?null:round((z.need-hManual)*1000),z.status]);
    }
    const columns=["materialModel","relativeCommandedFlow","areaScale","outletScale","hiddenDeliveryFraction","clogDigits","policy","referenceBelowCeiling","referenceDigits","absoluteCeiling","effectiveLimit","forceAtManual","freePlusClog","maxClosureGapUm","requiredPositiveOpeningUm","status"];
    const summary=[];
    for(const m of materials)for(const policy of policies)for(const subset of ["normal","hiddenSlipOrClog"]){
        const a=rows.filter(z=>z[0]===m.name&&z[6]===policy&&((z[4]===1&&z[5]===0)===(subset==="normal")));
        const count=s=>a.filter(z=>z[15]===s).length;
        const compatible=count("compatible"),closureConflict=count("closure_conflict"),noFinite=count("free_at_or_above_limit");
        if(a.length!==compatible+closureConflict+noFinite)throw Error("partition");
        const finite=a.filter(z=>z[14]!==null);
        summary.push({material:m.name,policy,subset,cases:a.length,compatible,closureConflict,noFinite,
            noReference:a.filter(z=>!z[7]).length,positiveLift:finite.filter(z=>z[14]>0).length,
            maxRequiredLiftUm:finite.length?Math.max(...finite.map(z=>z[14])):null});
    }
    // Explicit independent counterexamples and paired reference-matched tests.
    const find=(m,q,area,o,d,clog,p)=>rows.find(z=>z[0]===m&&z[1]===q&&z[2]===area&&z[3]===o&&z[4]===d&&z[5]===clog&&z[6]===p);
    const flex=find("Flex",1.5,1,1,1,0,"add500");
    const slip=find("Flex",1,1,1,.6,0,"absolute");
    const a=find("PETG",1,1,.5,1,0,"add500"),b=find("PETG",1,1,2,1,0,"add500");
    if(flex[7]||flex[15]!=="free_at_or_above_limit")throw Error("Flex infeasible control");
    if(slip[11]>=slip[9]||slip[15]!=="closure_conflict")throw Error("slip control");
    if(a[8]!==b[8]||a[10]!==b[10]||!(a[14]<b[14]))throw Error("same reference different outlet control");
    return {scope:"synthetic analytic force ceiling / ideal closure feasibility; not material calibration or closed-loop/prime safety test",parameters:{...p,hPrime,delta,outletScales:[.5,1,2],areaScales:[1,1.25],clogDigits:[0,500],relativeMatched:"1+500/F_ref(1)"},columns,summary,controls:{flex,slip,sameReferenceDifferentOutlet:[a,b]},rows};
}
const raw=readFileSync(process.argv[2]);
if(createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex")!=="1bafc08ed817b90a2dd979f43638ad09f1c07ec6")throw Error("pinned envelope input changed");
console.log(JSON.stringify(study(JSON.parse(raw.toString("utf8")).parameters),null,2));
