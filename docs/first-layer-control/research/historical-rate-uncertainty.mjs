// Task0043: historical two-knot interpolation and rate-error sensitivity.
// Usage: node historical-rate-uncertainty.mjs <historical_vf_clean.csv>
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
function audit(csv) {
    // All values are historical reported digits. Within-curve absolute
    // interpolation error is invariant to a constant zero offset.
    const lines=csv.trimEnd().split(/\r?\n/);
    const expected="run,source,label,E_mm_s,digits_reported,actual_temperature_C,nominal_temperature_label_C,digits_minus_idle_reported,time_s_since_midnight";
    if(lines.shift()!==expected)throw Error("CSV schema changed");
    const runs=new Map();
    for(const line of lines){
        const p=line.split(",");
        if(p.length!==9||line.includes('"')||!p[0]||!p[3]||!p[4])throw Error("CSV field");
        const [id,source,label]=p,rate=Math.round(Number(p[3])*100),digits=Number(p[4]);
        if(!Number.isFinite(rate)||!Number.isFinite(digits)||Math.abs(rate/100-Number(p[3]))>1e-8)throw Error("rate/digits");
        if(!runs.has(id))runs.set(id,{id,source,label,points:new Map()});
        const run=runs.get(id);
        if(run.source!==source||run.label!==label||run.points.has(rate))throw Error("ambiguous point");
        run.points.set(rate,digits);
    }
    if(runs.size!==33||lines.length!==1930)throw Error("unexpected population");
    const round=n=>Math.round(n*100)/100;
    const summarize=xs=>{
        if(!xs.length)return {n:0,mae:null,p95:null,max:null,ge500:0};
        const a=[...xs].sort((a,b)=>a-b);
        return {n:a.length,mae:round(a.reduce((s,v)=>s+v,0)/a.length),p95:round(a[Math.ceil(.95*a.length)-1]),max:round(a[a.length-1]),ge500:a.filter(v=>v>=500-1e-8).length};
    };
    const linear=(v,lo,hi,a,b)=>a+(b-a)*(v-lo)/(hi-lo);
    const supported=(v,lo,hi,a,b)=>v>=lo-1e-9&&v<=hi+1e-9?linear(v,lo,hi,a,b):null;
    function evaluate(points,lo,hi,u) {
        const a=points.get(lo),b=points.get(hi);
        if(a===undefined||b===undefined)return {state:"missing"};
        if(b<a)return {state:"decreasing"};
        let held=0,unsupported=0;
        const nominal=[],worst=[],rateOnly=[];
        for(const [v,y] of points){
            if(v<=lo||v>=hi)continue; // independent held-out point, never fitted
            held++;
            const v0=v*(1-u),v1=v*(1+u);
            const f0=supported(v0,lo,hi,a,b),f1=supported(v1,lo,hi,a,b),f=supported(v,lo,hi,a,b);
            if(f0===null||f1===null){unsupported++;continue}
            // Since the candidate line is monotone, the worst absolute
            // prediction error over the full interval occurs at an endpoint.
            const n=Math.abs(f-y),w=Math.max(Math.abs(f0-y),Math.abs(f1-y));
            if(w+1e-8<n)throw Error("enclosure");
            nominal.push(n);worst.push(w);rateOnly.push(Math.max(Math.abs(f0-f),Math.abs(f1-f)));
        }
        return {state:"eligible",held,unsupported,nominal,worst,rateOnly};
    }
    // Independent hand controls: exact linear curve with 0.1 rate
    // uncertainty, out-of-support and decreasing endpoint controls.
    const control=new Map([[100,1000],[110,1100],[150,1500],[190,1900],[200,2000]]);
    const z=evaluate(control,100,200,.1);
    if(z.held!==3||z.unsupported!==2||z.nominal[0]!==0||Math.abs(z.worst[0]-150)>1e-8||Math.abs(z.rateOnly[0]-150)>1e-8)throw Error("linear control");
    if(evaluate(new Map([[100,2000],[200,1000]]),100,200,0).state!=="decreasing")throw Error("decreasing control");
    if(evaluate(control,90,200,0).state!=="missing")throw Error("missing control");
    if(supported(99,100,200,1000,2000)!==null||supported(201,100,200,1000,2000)!==null)throw Error("support control");
    // Intervals are probes. 0.75/1.5 is the current fixture; later rate
    // pairs are historical sensitivity controls, not proposed prime settings.
    const rows=[];
    for(const [lo,hi] of [[75,150],[100,150],[100,200],[100,250]]){
        for(const u of [0,.05,.10]){
            const eligible=[],missing=[],decreasing=[];
            const nominal=[],worst=[],rateOnly=[];
            let held=0,unsupported=0;
            for(const run of runs.values()){
                const row=evaluate(run.points,lo,hi,u);
                if(row.state==="missing"){missing.push(run.id);continue}
                if(row.state==="decreasing"){decreasing.push(run.id);continue}
                eligible.push(run.id);held+=row.held;unsupported+=row.unsupported;
                nominal.push(...row.nominal);worst.push(...row.worst);rateOnly.push(...row.rateOnly);
            }
            if(eligible.length+missing.length+decreasing.length!==runs.size||nominal.length+unsupported!==held)throw Error("population accounting");
            rows.push({lo:lo/100,hi:hi/100,rateUncertaintyPct:u*100,eligible:eligible.length,missing,decreasing,held,unsupported,nominal:summarize(nominal),worst:summarize(worst),rateOnly:summarize(rateOnly)});
        }
    }
    return {scope:"2017 historical within-run two-knot interpolation and hypothetical executed-rate uncertainty; no current calibration or physical pressure/control claim",csvBlob:"a4fb9869f5423b20107cf599477dba19e3ad0f3a",runs:runs.size,points:lines.length,rows};
}
const raw=readFileSync(process.argv[2]);
if(createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex")!=="a4fb9869f5423b20107cf599477dba19e3ad0f3a")throw Error("CSV blob mismatch");
console.log(JSON.stringify(audit(raw.toString("utf8")),null,2));
