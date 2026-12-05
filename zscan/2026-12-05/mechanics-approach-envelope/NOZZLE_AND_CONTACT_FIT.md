# Nozzle loading and force-extrapolated contact: owner discussion, 2026-12-05

This note is an engineering **sensitivity estimate**, not a hardware authorization or force qualification. It supplements the independent ideal-elastic budget witness in this directory.

## Conversion to force is provisional

The three owner trials at a hanging load of 1000 g gave differences of 1439, 1697 and 1689 digits, respectively. If the opposite *upward nozzle* contact direction has equal gain, this gives 146.7–173.0 digits/N (at 9.80665 m/s²). An 8000-digit relative load is **46.2–54.5 N** and 12000 digits is **69.4–81.8 N**. These ranges are conditional: the owner has not measured upward load calibration; the hardware sensitivity can be asymmetric. The existing independent scan guards are relative 8000 digits and absolute corrected-code 10000 digits; a recollection of zero drift at ~12000 is not a certified load-cell failure threshold.

## Volcano nozzle flat contact

E3D Volcano nozzle drawing, Rev 5.2 (2018), shows 0.4 mm bore A and 1.0 mm outer diameter B for the 0400 nozzle: https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2019/03/E3D-Brass-Volcano-Nozzle-Datasheet.pdf . Idealized annulus = pi/4*(1.0² - 0.4²) = 0.65973 mm². Conditional contact mean stress at 8000 digits = 70–83 MPa, at 12000 = 105–124 MPa. This model does not apply the Volcano tip diameter to unverified V6 / other nozzle geometry. First point/tilted contact area can be much smaller than the full flat annulus, and sharp-edge/plastic/hot coating failures are outside uniform compression.

Reference phenolic laminate PF CP 201 compressive strength normal to laminations ~300 MPa at ambient, e.g. https://www.hippe.de/produkte/detail/product/pf-cp-201 . This bulk strength is **not** an indentation safety rating for a nozzle contacting a heated laminate or coated build plate. Do not select a scan force from that bulk figure.

## Compliance and contact-mark implications

Small-deflection ideal series springs: 1/k_effective = 1/k_mount + 1/k_bed; softer bed lowers force per commanded Z displacement but increases displacement in the surface/support. This relaxes the **load peak** premise of the existing historical 131072 digits/mm conversion, without proving surface indentation safety. Genuine bed softness, local plastic indentation, nozzle tip geometry, thermal creep and viscoelastic hysteresis require measurements or dedicated realistic models.

The software should define geometric contact, not use a fixed-force trigger coordinate. In locally linear response, with Z increasing away from contact, z0 = z_loaded + F/k_effective for a sufficiently stable measured local slope; a force-threshold measurement without slope compensation yields surface-dependent Z bias. The beta already fits a loaded/free hinge using multiple loaded and unloaded samples, which is preferable to replacing it with a single threshold. Nonlinear stress–strain, rate dependence, relaxation, adhesion and first-contact geometry limit the simple extrapolation. Verify actual chosen fit across stiff/soft spots before revising it; do not retain parallel production algorithms.

## Decision and qualification needs

1. Keep existing guard ceilings; never raise to 12000 on the basis of missing DMS damage evidence. Numeric guard is not a Newton force guarantee.
2. Measure warm **upward-nozzle** force-vs-digit and force-vs-displacement, preferably at several locations and two surfaces with a mechanical upper load bound independently of firmware.
3. Independently determine temperature-dependent permanent indentation / visible witness at less than proposed scan load; do not deliberately test unqualified force peaks on valuable surfaces.
4. Evaluate stiffness-varying and nonlinear series-compliance traces through the **unchanged** ScanProbe + ADC plant, with explicit peak load, peak surface deflection, retry/refusal and fitted geometric error. Keep failed/rejected scans in denominator.
5. The Task0032 integrated firmware / linked timing / hardware safety qualification remains distinct. No change or integration permission implied here.
