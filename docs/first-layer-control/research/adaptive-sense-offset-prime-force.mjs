// Model only, no material or hardware calibration.
function study(){
 const round=(n,p=3)=>Number(n.toFixed(p));
 const geometries=[.25,.4,.6,.8].flatMap(d=>[25,50,75,100,150,200,350].map(h=>({d_mm:d,h_um:h,nozzle_area_mm2:round(Math.PI*d*d/4,6),ring_area_mm2:round(Math.PI*d*h/1000,6),ring_to_nozzle:round(4*h/1000/d,6),equal_area_gap_um:250*d})));
 const powers=[1.6,2,3], gaps=[100,90,75,50,40,25];
 const sensitivity=powers.flatMap(m=>gaps.map(h=>({exponent:m,gap_um:h,relative_spalt_load:round((100/h)**m,6),five_um_closer_relative_increase_pct:round(100*((h/(h-5))**m-1)),local_normalized_slope_per_um:round(m*(100/h)**m/h,6)})));
 const area=Math.PI*1.75**2/4*20/200;
 const speed=15;
 const prime=[[1,1],[.5,1],[.17,1],[.17,.30],[.051,1]].map(([v,e])=>({speed_factor:v,e_amount_factor:e,xy_mm_s:round(speed*v,6),e_volume_per_path_mm2:round(area*e,6),volume_mm3_s:round(area*e*speed*v,6),relative_throughput:round(v*e,6)}));
 if(geometries.find(r=>r.d_mm===.4&&r.h_um===100).ring_to_nozzle!==1||prime[3].volume_mm3_s!==prime[4].volume_mm3_s)throw Error("invariant");
 return {scope:"geometry and hypothetical normalized thin-gap scaling; not measured hotend force, material law, control or hardware qualification",geometries,sensitivity,prime_assumptions:{filament_diameter_mm:1.75,nominal_speed_mm_s:15,M3912_E:20,diagonal_tool_path_ignored:true,ECMP_and_advance_and_user_overrides_ignored:true},prime};
}
console.log(JSON.stringify(study(), null, 2));
