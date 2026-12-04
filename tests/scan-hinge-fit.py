#!/usr/bin/env python3
"""Independent QR/dense-search checks for the host-only hinge research kernel.

No plant, firmware ADC, movement, sensor calibration or physical acceptance
is exercised. The oracle never calls the kernel's helpers: it solves fixed-c
least squares by reorthogonalized QR and scans a uniform dense c grid plus
all allowed observed-coordinate boundaries.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def qr(columns, y):
    n, d = len(y), len(columns)
    Q, R = [], [[0.0]*d for _ in range(d)]
    for j in range(d):
        v = list(columns[j])
        # A second orthogonalization pass avoids the normal equations used
        # by the implementation. Columns have the same normalized x scale.
        for _ in range(2):
            for i, q in enumerate(Q):
                projection = math.fsum(q[k]*v[k] for k in range(n))
                R[i][j] += projection
                v = [v[k]-projection*q[k] for k in range(n)]
        norm = math.sqrt(math.fsum(t*t for t in v))
        if norm == 0:
            raise ArithmeticError('rank-deficient oracle design')
        R[j][j] = norm
        Q.append([t/norm for t in v])
    rhs = [math.fsum(q[k]*y[k] for k in range(n)) for q in Q]
    coefficients = [0.0]*d
    for i in reversed(range(d)):
        coefficients[i] = (rhs[i]-math.fsum(R[i][j]*coefficients[j]
                             for j in range(i+1, d)))/R[i][i]
    return coefficients


def fixed_oracle(xs, ys, c, model):
    n = len(xs)
    cols = [[1.0]*n]
    if model == 'B':
        cols.append(xs)
    if c is not None:
        cols.append([max(0.0, x-c) for x in xs])
    beta = qr(cols, ys)
    if c is not None and beta[-1] < 0:
        cols = cols[:-1]
        beta = qr(cols, ys)
    predictions = [math.fsum(beta[j]*cols[j][i] for j in range(len(cols)))
                   for i in range(n)]
    sse = math.fsum((y-p)**2 for y, p in zip(ys, predictions))
    return sse


def normalized(data):
    xs0, ys0 = zip(*data)
    center_x = min(xs0)+(max(xs0)-min(xs0))/2
    scale_x = (max(xs0)-min(xs0))/2
    anchor = ys0[0]
    center_y = anchor+math.fsum(y-anchor for y in ys0)/len(ys0)
    scale_y = max(abs(y-center_y) for y in ys0) or 1.0
    return ([(x-center_x)/scale_x for x in xs0],
            [(y-center_y)/scale_y for y in ys0],
            center_x, scale_x, center_y, scale_y)


def dense_oracle(data, model, grid_points, minimum=3, left_minimum=None):
    xs, ys, xc, xscl, yc, yscl = normalized(data)
    unique = sorted(set(xs))
    left_minimum = minimum if left_minimum is None else left_minimum
    lo, hi = unique[left_minimum-1], unique[-minimum]
    grid = {lo+(hi-lo)*i/(grid_points-1) for i in range(grid_points)}
    grid.update(x for x in unique if lo <= x <= hi)
    best_c, best_sse = None, fixed_oracle(xs, ys, None, model)
    for c in sorted(grid):
        sse = fixed_oracle(xs, ys, c, model)
        if sse < best_sse:
            best_c, best_sse = c, sse
    return {'sse': best_sse*yscl*yscl,
            'c': None if best_c is None else xc+xscl*best_c,
            'grid_spacing': (hi-lo)*xscl/(grid_points-1),
            'grid_candidates': len(grid),
            'normalization': (xs, ys, xc, xscl, yc, yscl)}


def rounded(t, width):
    if t <= -width:
        return 0.0
    if t >= width:
        return t
    return (t+width)**2/(4*width)


def fixtures():
    rows = []
    def add(name, xs, ys, **extra):
        rows.append({'name': name, 'data': list(zip(xs, ys)), **extra})
    for n in (8, 12, 20):
        xs = [-30+60*i/(n-1) for i in range(n)]
        add(f'exact_hinge_{n}', xs, [500+12*max(0, x-2.75) for x in xs],
            true_c=2.75, exact_for=['A', 'B'])
        add(f'rounded_{n}', xs, [500+12*rounded(x-2.75, 9.0) for x in xs])
    xs = [-50, -36, -21, -19, -6, -2, 1, 4, 17, 26, 31, 80]
    add('unequal_spacing', xs, [750+31*max(0, x-2.1) for x in xs],
        true_c=2.1, exact_for=['A', 'B'])
    xs = list(range(-5, 7))
    exact = [700+17*max(0, x-.3) for x in xs]
    add('offset_scale', xs, [1e9+2.5*y for y in exact],
        true_c=.3, exact_for=['A', 'B'], c_tolerance=1e-7)
    add('affine_baseline', xs, [y+2.2*x-3000 for x, y in zip(xs, exact)],
        true_c=.3, exact_for=['B'])
    add('uniform_time_drift', xs, [y+.12*(10+25*i) for i, y in enumerate(exact)],
        true_c=.3, exact_for=['B'])
    times = [0, 25, 50, 75, 100, 125, 475, 500, 525, 550, 575, 600]
    add('nonuniform_time_drift', xs, [y+.12*t for y, t in zip(exact, times)])
    add('one_outlier', xs, [y+(140 if i == 3 else 0) for i, y in enumerate(exact)])
    add('correlated_noise', xs, [y+(-6 if i//3 % 2 == 0 else 7)
                                 for i, y in enumerate(exact)])
    add('flat', xs, [777.0]*len(xs), must_not_identify=['A', 'B'])
    add('affine', xs, [777+17*x for x in xs], must_not_identify=['A', 'B'])
    add('negative_affine', xs, [777-17*x for x in xs], must_not_identify=['A', 'B'])
    add('kink_before_window', xs, [777+17*max(0, x+20) for x in xs],
        must_not_identify=['A', 'B'])
    add('kink_after_window', xs, [777+17*max(0, x-20) for x in xs],
        must_not_identify=['A', 'B'])
    add('negative_kink', xs, [777-17*max(0, x-.3) for x in xs],
        must_not_identify=['A', 'B'])
    add('near_parallel_resolved', xs, [7+2*x+.001*max(0, x-.3) for x in xs],
        true_c=.3, exact_for=['B'], c_tolerance=1e-8)
    add('near_parallel_unresolved', xs, [7+2*x+1e-10*max(0, x-.3) for x in xs],
        must_not_identify=['B'])
    add('positive_kink_negative_upper_slope', xs,
        [7-3*x+max(0, x-.3) for x in xs], true_c=.3, exact_for=['B'],
        upper_slope_negative_for='B')
    boundary_a = [1.8163814978700685,4.088250430222686,3.518699103646527,
        4.815287209228149,2.572329757037369,1.4971065101072671,
        5.320434010239348,7.288626965123663,8.163973903502296,
        9.630803458194515,14.452853972302767,14.275189209274867]
    boundary_b = [4.637922503141695,2.3547095021556816,4.986104782162053,
        2.6413012272713012,1.1657188547415709,3.702855507281249,
        5.768030584040065,8.478758344485927,10.420773104874268,
        9.930168598009878,14.302881397055561,13.583703850763586]
    add('refit_boundary_A', xs, boundary_a, boundary_for='A', boundary_c=0.0)
    add('refit_boundary_B', xs, boundary_b, boundary_for='B', boundary_c=-1.0)
    add('duplicate_x', [x for x in xs for _ in range(2)],
        [y+d for y in exact for d in (-1.0,1.0)], true_c=.3,
        exact_for=['A', 'B'], nonzero_residual=True)
    add('large_coordinate_offset', [1e6+x for x in xs], exact,
        true_c=1e6+.3, exact_for=['A', 'B'], c_tolerance=1e-8)
    quantized_x = [i*.78125 for i in range(-5,7)]
    add('step_adc_quantization', quantized_x,
        [round(500+65.536*max(0, x-.37)) for x in quantized_x])
    # A pure time-dependent signal produces a perfect apparent kink on x(t).
    # This is deliberately contactless: mathematical identification is not
    # a force witness. Both candidates see the same observed tuples.
    x8 = [-3,-2,-1,0,1,2,3,4]
    add('contactless_time_kink', x8, [500+2*max(0,x) for x in x8],
        true_c=0.0, exact_for=['A', 'B'], physical_contact=False)
    return rows


def run(module, grid_points):
    records = []
    max_fixed_gap, max_grid_excess_ratio, max_c_grid_distance = 0.0, 0.0, 0.0
    for case in fixtures():
        for model in ('A','B'):
            data = case['data']
            fit = module.fit_hinge(data, model)
            assert fit['best_fit'] is not None, (case['name'], model)
            reference = dense_oracle(data, model, grid_points)
            xx, yy, xc, xscale, yc, yscale = reference.pop('normalization')
            raw = fit['best_fit']
            c0 = None if raw['c'] is None else (raw['c']-xc)/xscale
            independent_fixed = fixed_oracle(xx, yy, c0, model)*yscale*yscale
            numeric_tolerance = 1e-10*max(1.0, math.fsum((y-yc)**2 for _,y in data))
            fixed_gap = abs(independent_fixed-raw['sse'])
            assert fixed_gap <= numeric_tolerance, (case['name'], model, fixed_gap)
            assert raw['sse'] <= reference['sse']+numeric_tolerance, (case['name'], model)
            # At an interior optimal intersection, derivative in c is zero.
            # A nearest grid/boundary candidate within the same split has
            # held-coefficient SSE excess <= N*q^2*(grid_step/2)^2; refitting
            # can only decrease it. All data boundaries are in the oracle.
            bound = len(data)*raw['q']**2*(reference['grid_spacing']/2)**2
            excess = reference['sse']-raw['sse']
            assert excess <= bound+numeric_tolerance, (case['name'], model, excess, bound)
            if model in case.get('exact_for', []):
                assert fit['status'] == 'fitted', (case['name'], model, fit['status'])
                assert abs(fit['c']-case['true_c']) <= case.get('c_tolerance',1e-10), (
                    case['name'], model, fit['c'])
                if not case.get('nonzero_residual'):
                    assert raw['sse'] <= numeric_tolerance, (case['name'], model, raw['sse'])
            if model in case.get('must_not_identify', []):
                assert fit['c'] is None and fit['status'] != 'fitted', (case['name'], model)
            if case.get('upper_slope_negative_for') == model:
                assert fit['best_fit']['upper_slope'] < 0
                assert fit['physical_positive_loaded_slope'] is False
            if case.get('boundary_for') == model:
                assert raw['kind'] == 'refitted_boundary'
                assert raw['c'] == case['boundary_c']
                assert fit['support']['distinct_at_c'] == 1
            assert fit['contact_qualified'] is False
            predicted_sse = math.fsum((y-module.predict(fit,x))**2 for x,y in data)
            assert abs(predicted_sse-raw['sse']) <= numeric_tolerance
            c_distance = (None if raw['c'] is None or reference['c'] is None
                          else abs(raw['c']-reference['c']))
            if c_distance is not None and fit['status']=='fitted':
                max_c_grid_distance = max(max_c_grid_distance,c_distance)
            max_fixed_gap = max(max_fixed_gap,fixed_gap)
            if bound > numeric_tolerance:
                max_grid_excess_ratio = max(max_grid_excess_ratio,max(0,excess)/bound)
            records.append({'case':case['name'],'model':model,'input':data,
                'fixture_metadata':{k:v for k,v in case.items() if k not in ('name','data')},
                'fit':fit,'dense_qr_reference':reference,
                'independent_fixed_c_sse':independent_fixed,
                'fixed_c_sse_difference':fixed_gap,'dense_sse_excess':excess,
                'dense_sse_excess_bound':bound,'numeric_check_tolerance':numeric_tolerance,
                'distance_to_dense_argmin':c_distance})

    # Metamorphic checks evaluate the entire constrained minimum, not only
    # one expected synthetic parameter. Preserve duplicate weighting.
    base = [(x, 13+4*rounded(x-.4,1.2)+(-.3 if i%3==0 else .2))
            for i,x in enumerate(range(-5,7))]
    invariances = []
    for model in ('A','B'):
        f = module.fit_hinge(base,model)
        assert f['status']=='fitted'
        for offset,gain in ((7000,2.5),(-7300,.25),(0,12.0)):
            g=module.fit_hinge([(x,offset+gain*y) for x,y in base],model)
            assert g['status']=='fitted'
            delta=abs(f['c']-g['c'])
            assert delta < 1e-9
            assert abs(g['sse']-gain*gain*f['sse']) < 1e-8
            invariances.append({'model':model,'transform':'offset_gain','offset':offset,
                'gain':gain,'c_difference':delta,'sse_scale_difference':g['sse']-gain*gain*f['sse']})
        if model=='B':
            for offset,trend in ((7000,2.5),(-7300,-3.0),(0,12.0)):
                g=module.fit_hinge([(x,y+offset+trend*x) for x,y in base],model)
                assert g['status']=='fitted'
                assert abs(f['c']-g['c']) < 1e-9
                assert abs(g['sse']-f['sse']) < 1e-8
                invariances.append({'model':model,'transform':'affine_signal','offset':offset,
                    'trend':trend,'c_difference':abs(f['c']-g['c']),
                    'sse_difference':g['sse']-f['sse']})
        reversed_fit=module.fit_hinge(list(reversed(base)),model)
        assert reversed_fit==f
    invalid = []
    for data in ([],[(1,2)],[(x,7+2*max(0,x)) for x in (-2,-1,0,1,2)],
                 [(x,y) for x,y in [(-1,0),(0,0),(1,3)] for _ in range(10)]):
        for model in ('A','B'):
            f=module.fit_hinge(data,model)
            assert f['status']=='insufficient_support' and f['best_fit'] is None
            invalid.append({'model':model,'count':len(data),'distinct':f['distinct_x'],
                            'status':f['status']})
    sensitivity=[]
    for left_required in (1,2):
        for label,xs,ys,expected_c in (
            ('exact', [-2,-1,1,2,3,4], [500+12*max(0,x-.25) for x in [-2,-1,1,2,3,4]], .25),
            ('noisy', [-2,-1,1,2,3,4], [501,499,510,522,535,545], None),
            ('affine', [-2,-1,1,2,3,4], [500+12*x for x in [-2,-1,1,2,3,4]], None)):
            data=list(zip(xs,ys))
            fit=module.fit_hinge(data,'A',min_left_distinct=left_required)
            reference=dense_oracle(data,'A',grid_points,left_minimum=left_required)
            xx, yy, xc, xscale, yc, yscale = reference.pop('normalization')
            raw=fit['best_fit']
            independent=fixed_oracle(xx,yy,None if raw['c'] is None else
                (raw['c']-xc)/xscale,'A')*yscale*yscale
            tol=1e-8
            assert abs(raw['sse']-independent)<tol
            assert raw['sse']<=reference['sse']+tol
            if expected_c is not None:
                assert fit['status']=='fitted' and abs(fit['c']-expected_c)<1e-10
            if label=='affine':
                assert fit['c'] is None and fit['status']!='fitted'
            assert fit['required_left_distinct']==left_required
            assert fit['required_right_distinct']==3
            sensitivity.append({'case':label,'support':[left_required,3],
                'data':data,'fit':fit,'dense_qr_reference':reference,
                'independent_fixed_c_sse':independent})
    # One unloaded coordinate plus three loaded coordinates is identifiable
    # in A's exact family. It is not claimed to be a robust measured plateau.
    sparse=[(-1,500),(1,509),(2,521),(3,533)]
    sparse_fit=module.fit_hinge(sparse,'A',min_left_distinct=1)
    assert sparse_fit['status']=='fitted' and abs(sparse_fit['c']-.25)<1e-10
    assert module.fit_hinge(sparse,'A')['status']=='insufficient_support'
    assert module.fit_hinge(sparse,'B')['status']=='insufficient_support'
    sensitivity.append({'case':'one_free_three_loaded','support':[1,3],
        'data':sparse,'fit':sparse_fit})
    for data,kwargs in (([(0,float('nan'))],{}), ([(float('inf'),0)],{}),
                        (base,{'model':'C'}), (base,{'min_distinct_per_side':2}),
                        (base,{'model':'B','min_left_distinct':1}),
                        (base,{'model':'A','min_left_distinct':0})):
        try:
            module.fit_hinge(data,**kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid input was accepted')
    return {'schema':'scan-hinge-fit-math-tests-v1','passed':True,
        'claim':'Host arithmetic and fixed-observation research only; no physical contact qualification',
        'grid_points_requested':grid_points,'fit_reference_comparisons':len(records),
        'metamorphic_checks':len(invariances),'insufficient_support_checks':len(invalid),
        'maximum_fixed_c_sse_difference':max_fixed_gap,
        'maximum_dense_excess_fraction_of_bound':max_grid_excess_ratio,
        'maximum_identified_c_distance_to_dense_grid':max_c_grid_distance,
        'declared_A_left_support_sensitivities':len(sensitivity),
        'results':records,'invariances':invariances,'unsupported':invalid,
        'A_left_support_sensitivity':sensitivity}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module',type=Path,default=Path(__file__).resolve().parents[1]/'tools/scan-hinge-fit.py')
    parser.add_argument('--output',type=Path,
                        help='Optional detailed research output; canonical discovery needs no arguments')
    parser.add_argument('--grid-points',type=int,default=4001)
    args=parser.parse_args()
    if args.grid_points < 2001:
        raise ValueError('independent reference requires at least 2001 grid points')
    spec=importlib.util.spec_from_file_location('scan_hinge_math',args.module.resolve())
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result=run(module,args.grid_points)
    result['provenance']={'source_commit':os.environ.get('GITHUB_SHA'),
        'module_sha256':hashlib.sha256(args.module.read_bytes()).hexdigest(),
        'test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'python':sys.version,'standard_library_only':True}
    if args.output is not None:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in
        ('results','invariances','unsupported','provenance','A_left_support_sensitivity')},indent=2))


if __name__=='__main__':
    main()
