#!/usr/bin/env python3
"""Check SLS zero-force-boundary shift using the repository plant's equations.
Not a simulated contact-fit result and not measured RFx000 compliance.
"""
import json
from math import exp

def free_boundary_shift(overlap_um, relaxed_fraction, tau_ms, dwell_ms):
    # Plant::integrateContact(): q += (d-q)*(1-exp(-t/tau)).
    # Plant::freeSurface(): surface - (1-relaxedFraction)*q.
    q = overlap_um * (1 - exp(-dwell_ms / tau_ms))
    return (1 - relaxed_fraction) * q

def run():
    return [
        {"overlap_um":depth,"relaxed_fraction":f,"tau_ms":tau,
         "dwell_ms":dwell,"zero_force_boundary_shift_um":free_boundary_shift(depth,f,tau,dwell)}
        for depth in (10,20,40,60)
        for f in (0.5,0.65,1.0)
        for tau in (73,211)
        for dwell in (0,100,250,500)
    ]

if __name__=="__main__":
    print(json.dumps({"model":"SLS planted zero-force state, held compression only",
                      "is_geometric_error":False,"rows":run()},indent=2))
