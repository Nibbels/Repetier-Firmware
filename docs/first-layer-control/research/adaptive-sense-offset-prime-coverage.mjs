// Task0043: source-derived ideal M3912 observation budget, not firmware or hardware evidence.
function primeCoverageStudy() {
    // All geometry and controller settings below are pinned to source
    // 3b20c4348a5d789b852b66f1345f26dbc6c5e10c. This is ideal arithmetic,
    // not a linked motion replay, ADC timing measurement or calibration.
    const boards = [
        {board:"RF1000", x:245, offset:0, diagonal:0, eStepsPerMm:280},
        {board:"RF2000", x:180, offset:33.9, diagonal:5, eStepsPerMm:280},
        {board:"RF2000v2", x:170, offset:33.6, diagonal:5, eStepsPerMm:256},
        {board:"RF2000-X44", x:230, offset:0, diagonal:0, eStepsPerMm:280},
    ];
    const round=(x,n=4)=>Number(x.toFixed(n));
    const f=Math.fround;
    const dx=f(.0025);
    let segments=0,last=0;
    for(let p=dx;p<=1;p=f(p+dx)){last=p;++segments;if(segments>401)throw Error("loop");}
    if(segments<399||segments>400)throw Error("unexpected float32 loop");
    const geometry=boards.map(b=>{
        const length=f(f(b.x-30)-f(b.offset));
        const path=Math.hypot(length,b.diagonal)*last;
        const nominalE=.1*length*last;
        return {...b,xSpanMm:round(length),pathPerLineMm:round(path),nominalEMmPerLine:round(nominalE),
            nominalEVmmS:round(nominalE/path*15,6),unbrakedTwoLinesS:round(2*path/15),
            geometricSegmentMm:round(path/segments,6),
            full24SlotTimeAt15S:round(24*path/segments/15,6),
            full24SlotTimeAt17PctS:round(24*path/segments/(15*.17),6),
            nominalE2LinesAtMaximumAmountBrakeMm:round(2*nominalE*.30)};
    });
    const profiles=[
        {name:"two-knots-anchor",factors:[.5,1,.5]},
        {name:"three-knots-anchor",factors:[.5,.75,1,.5]},
        {name:"four-knots-anchor",factors:[.4,.6,.8,1,.4]}
    ];
    const schedules=[];
    // Reserve line 1 entirely for conditioning. This does not certify it
    // was enough. With equal dwell duration, path is allocated proportional
    // to speed factors, preserving E per path. No ramps/travel included.
    for(const g of geometry)for(const speed of [5,15,50])for(const p of [125,150,195])for(const profile of profiles){
        const requiredMs=250+1+5*p; // latest first eligible start; 4 reads
        const sum=profile.factors.reduce((a,b)=>a+b,0);
        const eachMs=1000*g.pathPerLineMm/(speed*sum);
        const idealNeed=speed*sum*requiredMs/1000;
        schedules.push({board:g.board,speed_mm_s:speed,publication_period_ms:p,profile:profile.name,
            plateau_dwell_ms:round(eachMs,1),minimum_ideal_dwell_ms:requiredMs,
            minimum_ideal_path_mm:round(idealNeed,3),unused_ideal_path_mm:round(g.pathPerLineMm-idealNeed,3),
            fits_without_transition:eachMs>=requiredMs,
            fits_with_illustrative_extra_500ms_per_plateau:eachMs>=requiredMs+500,
            fits_with_illustrative_extra_1000ms_per_plateau:eachMs>=requiredMs+1000,
            illustrative_second_line_duration_s:round(eachMs*profile.factors.length/1000,3)});
    }
    const quant=[];
    const cases=[
        {name:"default-unbraked",e:1.5},
        {name:"default-half-speed-only",e:.75},
        {name:"default-midpoint-brake",e:1.5*.65*.585},
        {name:"default-max-combined-brake",e:1.5*.30*.17},
        {name:"minimum-F5-E10-max-brake",e:5*.05*.30*.17},
        {name:"maximum-F50-E30-unbraked",e:50*.15},
    ];
    // Strict 10% is illustrative, not a selected tolerance. Constant
    // ideal step rate; unknown phase, adjacent equal windows, exact time.
    // The aggregate cannot certify continuity; it illustrates granularity.
    for(const S of [256,280])for(const p of [125,150,195])for(const q of cases){
        const x=q.e*S*p/1000;
        let per=0,aggregate=0,zero=0,maxEachError=0,maxAggregateError=0;
        for(let i=0;i<4096;i++){
            const phase=(i+.5)/4096;
            let good=true,total=0,hasZero=false;
            for(let k=0;k<4;k++){
                const n=Math.floor(phase+(k+1)*x)-Math.floor(phase+k*x);
                total+=n;hasZero||=!n;
                const err=Math.abs(n-x)/x;
                maxEachError=Math.max(maxEachError,err);
                if(!n||err>.1+1e-12)good=false;
            }
            if(total!==Math.floor(phase+4*x)-Math.floor(phase))throw Error("sum");
            const err=Math.abs(total-4*x)/(4*x);
            maxAggregateError=Math.max(maxAggregateError,err);
            if(good)++per;
            if(total&&err<=.1+1e-12)++aggregate;
            if(hasZero)++zero;
        }
        quant.push({case:q.name,steps_per_mm:S,period_ms:p,ideal_e_mm_s:round(q.e,6),ideal_pulses_per_window:round(x,4),
            four_window_all_within_10pct_pct:round(100*per/4096,2),aggregate_four_within_10pct_pct:round(100*aggregate/4096,2),
            some_zero_window_pct:round(100*zero/4096,2),
            maximum_individual_relative_error_pct:round(100*maxEachError,2),
            maximum_aggregate_relative_error_pct:round(100*maxAggregateError,2),
            count_resolution_mm_s:round(1000/(S*p),6),
            time_for_10_ideal_pulses_s:round(10/(S*q.e),4)});
    }
    // Constant imposed force, not a closed loop. Source filter initialization,
    // float32 factor interpolation and 0.01 per-update feedrate slew.
    // Normalized tick scheduling only: Timer0 compare B at 256us, flags
    // at 196 and 391 visits. First feature tick at 196*256us.
    const stepForce=[];
    for(const digits of [1000,2250,3000,3750,4500,6000]){
        let sum=0,count=0,filtered=0,feed=f(1),amount=f(1),stableAt=null;
        const trace=[];
        const factor=(m,percent)=>{
            if(m<=1500)return f(1);
            const min=f((100+percent)/100);
            if(m>=4500)return min;
            const goal=f(f(1)+f(f(f(f(.01)*percent)*(m-1500))/3000));
            return Math.max(min,goal);
        };
        for(let k=1;k<=140;k++){
            sum+=digits;count++;
            if(count<4){filtered=digits;feed=f(1);amount=f(1);}
            else{
                filtered=Math.trunc(sum/4);sum-=filtered;--count;
                amount=factor(filtered,-70);
                const goal=factor(filtered,-83);
                if(feed<goal)feed=Math.min(goal,f(feed+f(.010)));
                else if(feed>goal)feed=Math.max(goal,f(feed-f(.010)));
                if(stableAt===null&&feed===goal)stableAt=k;
            }
            const ms=(Math.floor(k/2)*391+(k%2?196:0))*.256;
            if([1,4,10,20,40,60,80,87,100,140].includes(k)){
                trace.push({visit:k,ideal_ms:round(ms,3),filtered,amount:round(amount,6),feed:round(feed,6),
                    ideal_steady_product_if_queue_matched:round(amount*feed,6)});
            }
        }
        if(stableAt===null)throw Error("slew");
        stepForce.push({constant_digits:digits,first_goal_reached_visit:stableAt,
            ideal_time_s:round((Math.floor(stableAt/2)*391+(stableAt%2?196:0))*.000256,4),
            final_amount:round(amount,6),final_feed:round(feed,6),final_product:round(amount*feed,6),trace});
    }
    const filtered=quant.filter(r=>r.case==="default-max-combined-brake"&&r.period_ms===125);
    if(filtered.some(r=>r.four_window_all_within_10pct_pct!==0||r.aggregate_four_within_10pct_pct!==100))throw Error("quantization counterexample");
    if(schedules.filter(r=>r.speed_mm_s===15&&r.profile==="two-knots-anchor").some(r=>!r.fits_with_illustrative_extra_1000ms_per_plateau))throw Error("default schedule");
    if(!schedules.some(r=>r.speed_mm_s===50&&r.profile==="two-knots-anchor"&&!r.fits_without_transition))throw Error("high-speed budget");
    return {scope:"Source-derived nominal geometry, ideal schedule feasibility, ideal pulse quantization, imposed constant-force controller arithmetic. No firmware or real machine trajectory, no stationarity/physical performance/safety claim.",
        source:"3b20c4348a5d789b852b66f1345f26dbc6c5e10c",
        parameters:{default_F:15,default_E:20,default_I:2,queue_capacity:24,progressIncrementFloat32:dx,segments,lastProgressFloat32:last,nominal_period_ms:[125,150,195],settle_ms:250,readings:4,phase_count:4096,relative_error_example:.1},
        geometry,stepForce,schedules,quantization:quant};
}
console.log(JSON.stringify(primeCoverageStudy(), null, 2));
