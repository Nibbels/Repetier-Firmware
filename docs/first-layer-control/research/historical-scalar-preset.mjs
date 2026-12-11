// Task0043: historical scalar preset rate sensitivity. No material model,
// no production defaults or protection thresholds. All reported digits are
// preserved; absolute levels/ratios depend on the historical zero convention.
// Usage: node historical-scalar-preset.mjs <historical_vf_clean.csv>
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
function audit(csv) {
    const lines=csv.trimEnd().split(/\r?\n/);
    const expected="run,source,label,E_mm_s,digits_reported,actual_temperature_C,nominal_temperature_label_C,digits_minus_idle_reported,time_s_since_midnight";
    if(lines.shift()!==expected)throw Error("CSV schema changed");
    const runs=new Map();
    for(const line of lines) {
        const p=line.split(",");
        if(p.length!==9||line.includes('"')||!p[0]||!p[3]||!p[4])throw Error("CSV field");
        const [id,source,label]=p,rate=Math.round(Number(p[3])*1000),digits=Number(p[4]);
        if(!Number.isFinite(rate)||!Number.isInteger(digits)||Math.abs(rate/1000-Number(p[3]))>1e-8)throw Error("rate/digits");
        if(!runs.has(id))runs.set(id,{id,source,label,points:new Map()});
        const run=runs.get(id);
        if(run.source!==source||run.label!==label||run.points.has(rate))throw Error("ambiguous point");
        run.points.set(rate,digits);
    }
    if(runs.size!==33||lines.length!==1930)throw Error("unexpected population");
    const round=n=>Math.round(n*100)/100;
    const median=xs=>{const a=[...xs].sort((a,b)=>a-b);return(a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2};
    const summarize=xs=>({n:xs.length,meanAbs:round(xs.reduce((s,x)=>s+Math.abs(x),0)/xs.length),min:Math.min(...xs),max:Math.max(...xs),absoluteAbove500:xs.filter(x=>Math.abs(x)>500).length});
    function evaluate(rates) {
        const supported=[...runs.values()].filter(r=>rates.every(v=>r.points.has(v)));
        const omitted=[...runs.keys()].filter(id=>!supported.some(r=>r.id===id));
        const spans=supported.map(r=>Math.max(...rates.map(v=>r.points.get(v)))-Math.min(...rates.map(v=>r.points.get(v))));
        const monotone=supported.filter(r=>rates.every((v,i)=>!i||r.points.get(v)>=r.points.get(rates[i-1]))).length;
        const anchors=rates.map(anchor=>{
            const error=[],addMargin=[],relativeMargin=[],relativeError=[];
            for(const r of supported)for(const v of rates) {
                const f=r.points.get(v),a=r.points.get(anchor);
                error.push(a-f);
                addMargin.push(a+500-f);
                relativeMargin.push(Math.floor(a*1.5)-f);
                relativeError.push(Math.floor(a*1.5)-Math.floor(f*1.5));
            }
            return {anchor,forceError:summarize(error),
                add500:{marginMin:Math.min(...addMargin),marginMax:Math.max(...addMargin),noHeadroom:addMargin.filter(x=>x<=0).length,above1000:addMargin.filter(x=>x>1000).length},
                relative150:{marginMin:Math.min(...relativeMargin),marginMax:Math.max(...relativeMargin),noHeadroom:relativeMargin.filter(x=>x<=0).length,thresholdError:summarize(relativeError)}};
        });
        // For any constant c and two observed forces lo/hi, at least
        // (hi-lo)/2 worst-case error is unavoidable. The integer midpoint
        // attains ceil(span/2); brute checking its neighbors is independent.
        const lower=spans.map(s=>Math.ceil(s/2));
        for(const r of supported) {
            const values=rates.map(v=>r.points.get(v)),lo=Math.min(...values),hi=Math.max(...values);
            const c=Math.floor((lo+hi)/2),worst=t=>Math.max(...values.map(v=>Math.abs(v-t)));
            if(worst(c)!==Math.ceil((hi-lo)/2)||worst(c-1)<worst(c)||worst(c+1)<worst(c))throw Error("minimax");
        }
        return {rates,supported:supported.length,omitted,monotone,span:{min:Math.min(...spans),median:median(spans),max:Math.max(...spans)},bestPossibleIntegerWorstError:{min:Math.min(...lower),median:median(lower),max:Math.max(...lower),curvesAbove500:lower.filter(x=>x>500).length},anchors};
    }
    return {runs:runs.size,points:lines.length,wide:evaluate([1000,1250,1500,1750,2000]),narrow:evaluate([1250,1500,1750])};
}
const raw=readFileSync(process.argv[2]);
if(createHash("sha256").update(raw).digest("hex")!=="247ca34d2d2808b721c4ba409fb42f6f3ef936226193d5ca384e3521741a48b9")throw Error("unexpected historical CSV identity");
console.log(JSON.stringify(audit(raw.toString("utf8")),null,2));
