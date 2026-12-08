// Task0043: two-knot weighted mean and nonlinear counterexamples; model only.
function study() {
    // Diagnostic arithmetic only: all times in integer ms, rates in um/s.
    // Two-knot bounded reference with consistent polarity and monotone magnitude.
    const maxWindowMs=2000;
    function evaluate(lo,hi,loDigits,hiDigits,values) {
        if(!(lo>0&&hi>lo&&hi<=65535&&hi-lo<=32767&&
             Math.abs(loDigits)<=Math.abs(hiDigits)&&Math.abs(hiDigits)<=32767&&
             !(loDigits*hiDigits<0)))throw Error("unsupported knots");
        let sumW=0,sumV=0,exactSum=0;
        const span=hi-lo,diff=hiDigits-loDigits;
        for(const [v,w] of values) {
            if(!Number.isInteger(v)||!Number.isInteger(w)||v<lo||v>hi||w<=0)return null;
            sumW+=w;sumV+=v*w;
            if(sumW>maxWindowMs)return null;
            exactSum+=(loDigits*span+diff*(v-lo))*w;
        }
        if(!sumW)return null;
        if(sumV+Math.floor(sumW/2)>0xffffffff)throw Error("accumulator range");
        const meanRate=Math.floor((sumV+Math.floor(sumW/2))/sumW);
        if(meanRate<lo||meanRate>hi)throw Error("mean range");
        const product=diff*(meanRate-lo);
        if(product< -2147483648||product>2147483647)throw Error("interpolation range");
        const estimate=loDigits+Math.trunc(product/span);
        const denom=span*sumW;
        // Independent direct weighted exact sum vs one rational interpolation
        // at the exact weighted mean. Both are integer numerators.
        const exactMean=loDigits*denom+diff*(sumV-lo*sumW);
        if(exactMean!==exactSum)throw Error("affine identity");
        const errorNumerator=Math.abs(estimate*denom-exactSum);
        // Nearest rate quantization <= 0.5 um/s, interpolation truncation <1 digit.
        if(2*errorNumerator>Math.abs(diff)*sumW+2*denom)throw Error("rounding bound");
        return {meanRate,estimate,exact:exactSum/denom,error:errorNumerator/denom,
                bound:Math.abs(diff)/(2*span)+1};
    }
    let seed=0x0432026;
    const random=n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed%n;};
    let cases=0,fixtureMax=0,domainMax=0,domainBoundMax=0;
    for(const sign of [-1,1]) {
        for(let v1=750;v1<=1500;v1+=6)for(let v2=750;v2<=1500;v2+=6)
            for(const [w1,w2] of [[1,1],[125,129],[17,981]]) {
                const z=evaluate(750,1500,600*sign,1000*sign,[[v1,w1],[v2,w2]]);
                if(!z)throw Error("fixture rejection");
                fixtureMax=Math.max(fixtureMax,z.error);cases++;
            }
    }
    const fixtureCases=cases;
    // Explicit extreme rounding control: steep two-point curve, half-rate tie.
    const steep=evaluate(1,2,0,32767,[[1,1],[2,1]]);
    if(steep.estimate!==32767||steep.error!==16383.5)throw Error("steep bound");
    domainMax=steep.error;domainBoundMax=steep.bound;
    for(let i=0;i<50000;i++) {
        const lo=1+random(65534),span=1+random(Math.min(32767,65535-lo)),hi=lo+span;
        const a=random(32768),b=a+random(32768-a),sign=random(2)?-1:1;
        const n=2+random(10),values=[];
        for(let j=0;j<n;j++)values.push([lo+random(span+1),1+random(150)]);
        const z=evaluate(lo,hi,a*sign,b*sign,values);
        if(!z)throw Error("domain rejection");
        domainMax=Math.max(domainMax,z.error);domainBoundMax=Math.max(domainBoundMax,z.bound);cases++;
    }
    const outside=[[500,125],[1750,125]];
    if(evaluate(750,1500,600,1000,outside)!==null)throw Error("unsupported rate averaged into range");
    if(evaluate(750,1500,600,1000,[[750,2001]])!==null||
       evaluate(750,1500,600,1000,[[750,0]])!==null||
       evaluate(750,1500,600,1000,[])!==null)throw Error("time gate");
    // More than two knots: averaging rate across the middle knot is not affine.
    const piecewise={meanRate:1125,referenceAtMean:700,meanReference:(600+1400)/2};
    // min(P,F_ref+allowance) is itself nonlinear even with a linear reference.
    const cap=1500,allowance=500,f1=600,f2=1400,actual=1400;
    const threshold={absolute:cap,allowance,actual,
        meanInstantaneousLimit:(Math.min(cap,f1+allowance)+Math.min(cap,f2+allowance))/2,
        limitAtMean:Math.min(cap,(f1+f2)/2+allowance),
        meanResidual:actual-(f1+f2)/2};
    if(piecewise.meanReference-piecewise.referenceAtMean!==300||
       threshold.limitAtMean-threshold.meanInstantaneousLimit!==200||
       !(threshold.actual>threshold.meanInstantaneousLimit&&threshold.actual<=threshold.limitAtMean))
        throw Error("nonlinearity control");
    return {scope:"synthetic arithmetic of time-weighted two-knot reference; no motion/safety/physical calibration or selected controller",maxWindowMs,fixtureCases,generatedCases:cases-fixtureCases,steepControl:steep,fixtureMaxErrorDigits:fixtureMax,fixtureDerivedBoundDigits:400/(2*750)+1,
            domainMaxErrorDigits:domainMax,domainMaxBoundDigits:domainBoundMax,unsupportedCounterexample:{rates:outside,meanRate:1125,rejected:true},piecewise,threshold};
}
console.log(JSON.stringify(study(),null,2));
