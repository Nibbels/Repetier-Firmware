// Task0043 operator-selected force envelope vs ideal bead geometry; illustrative only.
function envelopeStudy(){
  // Illustrative feasibility, not measured material laws or recommended settings.
  // q is commanded volumetric rate relative to a material-specific reference.
  const materials=[
    {name:"Flex",P:900,Ffree:650,K:100},
    {name:"PLA",P:1500,Ffree:850,K:350},
    {name:"PETG",P:3300,Ffree:2200,K:500}
  ];
  const pitch=.4,A0=.04,hManual=.07,hRef=.1;
  const c=1-Math.PI/4,round=(v,n=2)=>Number(v.toFixed(n));
  const closure=(A)=>{
    // On the wide-bead branch w=A/h+c*h >= pitch; require h<=pitch and w>=h.
    const d=pitch*pitch-4*c*A;
    if(d<0)return null;
    return (2*A)/(pitch+Math.sqrt(d));
  };
  const rows=[];
  for(const m of materials)for(const pScale of [1,1.5])for(const q of [.5,1,1.5,2])for(const delivery of [1,.6]){
    const Q=q*delivery,P=m.P*pScale,free=m.Ffree*Q,K=m.K*Math.pow(Q,.7);
    const F=h=>free+K*Math.pow(hRef/h,2);
    const minH=P>free?hRef*Math.sqrt(K/(P-free)):null;
    const maxH=closure(A0*delivery);
    const need=minH===null?null:Math.max(hManual,minH);
    const status=minH===null?"free_force_above_limit":need>maxH?"no_positive_z_solution":"compatible";
    const w=A0*delivery/hManual+c*hManual;
    rows.push({material:m.name,limit_digits:P,relative_commanded_flow:q,hidden_delivery_fraction:delivery,force_at_manual_gap_digits:round(F(hManual),1),free_force_digits:round(free,1),minimum_gap_for_force_um:minH===null?null:round(minH*1000),maximum_gap_for_ideal_closure_um:round(maxH*1000),bead_width_at_manual_gap_mm:round(w,4),requested_manual_gap_um:hManual*1000,minimum_positive_correction_um:need===null?null:round((need-hManual)*1000),status});
  }
  const tests=[
    {name:"higher ceiling preserves intentional squeeze",a:rows.find(r=>r.material==="PLA"&&r.limit_digits===1500&&r.relative_commanded_flow===1&&r.hidden_delivery_fraction===1),b:rows.find(r=>r.material==="PLA"&&r.limit_digits===2250&&r.relative_commanded_flow===1&&r.hidden_delivery_fraction===1)},
    {name:"flex free load infeasible",a:rows.find(r=>r.material==="Flex"&&r.limit_digits===900&&r.relative_commanded_flow===1.5&&r.hidden_delivery_fraction===1)},
    {name:"low force with underextrusion",a:rows.find(r=>r.material==="Flex"&&r.limit_digits===900&&r.relative_commanded_flow===1&&r.hidden_delivery_fraction===.6)}
  ];
  if(tests[0].a.minimum_positive_correction_um<=tests[0].b.minimum_positive_correction_um||tests[1].a.status!=="free_force_above_limit"||tests[2].a.force_at_manual_gap_digits>=900||tests[2].a.status!=="no_positive_z_solution")throw Error("counterexample invariant");
  return {scope:"synthetic analytic force/ideal bead width compatibility only; parameters invented; no physical material calibration, safety or settings recommendation",parameters:{pitch_mm:pitch,commanded_area_mm2:A0,manual_gap_mm:hManual,reference_gap_mm:hRef,materials},tests,rows};
}
console.log(JSON.stringify(envelopeStudy(), null, 2));
