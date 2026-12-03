#!/usr/bin/env python3
"""Small continuous one-kink least-squares research kernel (standard library).

A: p = b + q * max(0, x-c), q >= 0.
B: p = b + m*x + q * max(0, x-c), q >= 0.

Increasing x and p must mean increasing compression. No direction or physical
contact is inferred here. The closed q>=0 problem is solved; q=0 has no c.
`status == 'fitted'` identifies a mathematical fit only, never contact safety.

An affine no-kink competitor is reported for A as well as B. For A it is
OUTSIDE the constrained family and does not change `best_fit`; it prevents
calling an ordinary fully loaded straight line an identified contact mark.

Per split, independent line fits give the sole possible interior optimum.
Refitted continuous models at every admissible interval endpoint and the
q=0 boundary complete the constrained search. Coordinates and signals are
centered/scaled; covariance products use math.fsum. This transparent host
implementation is O(N*U), not a measured AVR implementation.
"""

import math
import sys

EPS = sys.float_info.epsilon


def _mean(values):
    return math.fsum(values) / len(values)


def _line(xs, ys):
    xm, ym = _mean(xs), _mean(ys)
    xx = math.fsum((x-xm)**2 for x in xs)
    if xx == 0:
        return ym, 0.0, False
    slope = math.fsum((x-xm)*(y-ym) for x, y in zip(xs, ys)) / xx
    return ym-slope*xm, slope, True


def _loss(xs, ys, b, m, q, c):
    return math.fsum((y - (b + m*x + (q*max(0.0, x-c)
                         if c is not None else 0.0)))**2
                     for x, y in zip(xs, ys))


def _fixed(xs, ys, c, model):
    """Centered scalar solve, independent from the QR test oracle."""
    hs = [max(0.0, x-c) for x in xs]
    ym, hm = _mean(ys), _mean(hs)
    yc = [y-ym for y in ys]
    hc = [h-hm for h in hs]
    hh = math.fsum(h*h for h in hc)
    if model == 'A':
        if hh == 0:
            return None
        q = math.fsum(h*y for h, y in zip(hc, yc)) / hh
        q = max(0.0, q)
        b, m, rank_ratio = ym-q*hm, 0.0, 1.0
    else:
        xm = _mean(xs)
        xc = [x-xm for x in xs]
        xx = math.fsum(x*x for x in xc)
        if xx == 0 or hh == 0:
            return None
        xh = math.fsum(x*h for x, h in zip(xc, hc))
        xy = math.fsum(x*y for x, y in zip(xc, yc))
        hm_slope, ym_slope = xh/xx, xy/xx
        # Residualize both h and p against x before the second scalar solve.
        # This avoids subtracting two almost equal normal-equation products.
        rh = [h-hm_slope*x for x, h in zip(xc, hc)]
        ry = [y-ym_slope*x for x, y in zip(xc, yc)]
        rr = math.fsum(v*v for v in rh)
        if rr == 0:
            return None
        q = max(0.0, math.fsum(h*y for h, y in zip(rh, ry)) / rr)
        m = ym_slope - q*hm_slope
        b = ym-m*xm-q*hm
        rank_ratio = rr/hh
    return {'c': c, 'b': b, 'm': m, 'q': q,
            'sse': _loss(xs, ys, b, m, q, c),
            'kind': 'refitted_boundary', 'rank_ratio': rank_ratio}


def fit_hinge(observations, model='A', min_distinct_per_side=3,
              min_left_distinct=None):
    """Fit A or B to equal-weight (x,p) tuples and return JSON-safe diagnostics.

    Duplicated x coordinates remain separate observations but count once in
    spatial support. Allowed splits place at least `min_distinct_per_side`
    distinct coordinates on each disjoint side. A declared A-only sensitivity
    may override the left support to one or two distinct coordinates: a
    constant level does not require a spatial slope. This weaker support does
    not establish robustness or a physically free plateau. Their intervals form
    the admissible c domain. A point at c is not independent loaded evidence;
    the strict below/at/above counts are reported separately.

    Numerical tolerances are floating-point diagnostics, not calibrated
    pressure, contact, fit-residual or physical-confidence thresholds.
    """
    if model not in ('A', 'B'):
        raise ValueError('model must be A or B')
    if (isinstance(min_distinct_per_side, bool)
            or not isinstance(min_distinct_per_side, int)
            or min_distinct_per_side < 3):
        raise ValueError('min_distinct_per_side must be an integer >=3')
    left_required = (min_distinct_per_side if min_left_distinct is None
                     else min_left_distinct)
    if (isinstance(left_required, bool) or not isinstance(left_required, int)
            or left_required < (1 if model == 'A' else 3)):
        raise ValueError('left support must be >=1 for A or >=3 for B')
    right_required = min_distinct_per_side
    pairs = [(float(x), float(p)) for x, p in observations]
    if any(not (math.isfinite(x) and math.isfinite(p)) for x, p in pairs):
        raise ValueError('all coordinates and observations must be finite')
    ordered = sorted(pairs)
    unique = sorted(set(x for x, _ in ordered))
    result = {'schema': 'scan-hinge-fit-v1', 'model': model,
              'status': 'insufficient_support', 'c': None, 'b': None,
              'm': None, 'q': None, 'sse': None, 'best_fit': None,
              'null_sse': None, 'affine_sse': None,
              'count': len(pairs), 'distinct_x': len(unique),
              'required_distinct_per_side': min_distinct_per_side,
              'required_left_distinct': left_required,
              'required_right_distinct': right_required,
              'left_support_override': min_left_distinct,
              'candidate_count': 0, 'admissible_c_interval': None,
              'support': None, 'numerical_minimizer_c_values': [],
              'numerically_unique': False, 'contact_qualified': False,
              'physical_positive_loaded_slope': None}
    if len(unique) < left_required+right_required:
        return result
    xlo, xhi = unique[0], unique[-1]
    span = xhi-xlo
    if not math.isfinite(span) or span <= 0:
        raise ValueError('coordinate span is nonfinite or zero')
    xcenter = xlo + span/2
    xscale = span/2
    # Subtract one observation before fsum to avoid overflow in a large offset.
    panchor = ordered[0][1]
    pcenter = panchor + _mean([p-panchor for _, p in ordered])
    pscale = max(abs(p-pcenter) for _, p in ordered) or 1.0
    if not math.isfinite(pcenter) or not math.isfinite(pscale):
        raise ValueError('signal range cannot be represented')
    xs = [(x-xcenter)/xscale for x, _ in ordered]
    ys = [(p-pcenter)/pscale for _, p in ordered]
    u = [(x-xcenter)/xscale for x in unique]
    domain = (u[left_required-1], u[-right_required])
    result['admissible_c_interval'] = [unique[left_required-1], unique[-right_required]]

    affine_b, affine_m, _ = _line(xs, ys)
    affine_loss = _loss(xs, ys, affine_b, affine_m, 0.0, None)
    null_b, null_m = ((_mean(ys), 0.0) if model == 'A'
                       else (affine_b, affine_m))
    null_loss = _loss(xs, ys, null_b, null_m, 0.0, None)
    candidates = [{'c': None, 'b': null_b, 'm': null_m, 'q': 0.0,
                   'sse': null_loss, 'kind': 'no_kink', 'rank_ratio': None}]
    unresolved_boundaries = []
    for c in u[left_required-1:len(u)-right_required+1]:
        fit = _fixed(xs, ys, c, model)
        if fit is None:
            unresolved_boundaries.append(c)
        else:
            candidates.append(fit)

    # Independent least-squares fits on both sides are possible interior
    # optima only when their intersection lies in this split's interval.
    for split in range(left_required, len(u)-right_required+1):
        left_max, right_min = u[split-1], u[split]
        left = [(x, y) for x, y in zip(xs, ys) if x <= left_max]
        right = [(x, y) for x, y in zip(xs, ys) if x >= right_min]
        lx, ly = zip(*left)
        rx, ry = zip(*right)
        if model == 'A':
            lb, lm = _mean(ly), 0.0
        else:
            lb, lm, _ = _line(lx, ly)
        rb, rm, _ = _line(rx, ry)
        q = rm-lm
        if q <= 0:
            continue
        c = (lb-rb)/q
        if not (math.isfinite(c) and left_max <= c <= right_min):
            continue  # NEVER clamp an intersection without refitting.
        candidates.append({'c': c, 'b': lb, 'm': lm, 'q': q,
                           'sse': _loss(xs, ys, lb, lm, q, c),
                           'kind': 'independent_lines_interior',
                           'rank_ratio': None})

    best = min(candidates, key=lambda fit: fit['sse'])
    normalized_energy = math.fsum(y*y for y in ys)
    loss_tol = 128*EPS*max(1.0, normalized_energy)
    coordinate_tol = 128*EPS*max(1.0, abs(domain[0]), abs(domain[1]))
    tied = [fit for fit in candidates
            if fit['sse'] <= best['sse']+loss_tol]
    c_values = sorted(fit['c'] for fit in tied
                      if fit['c'] is not None and fit['q'] > 0)
    distinct_c = []
    for c in c_values:
        if not distinct_c or abs(c-distinct_c[-1]) > coordinate_tol:
            distinct_c.append(c)
    unique_min = (best['c'] is not None and len(distinct_c) == 1
                  and all(fit['q'] > 0 for fit in tied))

    def unpack(fit):
        slope = pscale/xscale
        m, q = fit['m']*slope, fit['q']*slope
        c = None if fit['c'] is None else xcenter+xscale*fit['c']
        return {'c': c, 'b': pcenter+pscale*fit['b']-m*xcenter,
                'm': m, 'q': q, 'lower_slope': m, 'upper_slope': m+q,
                'sse': fit['sse']*pscale*pscale, 'kind': fit['kind'],
                'rank_ratio': fit['rank_ratio'],
                'centered': {'x_origin': xcenter,
                             'intercept': pcenter+pscale*fit['b'],
                             'm': m, 'q': q, 'c': c}}

    raw = unpack(best)
    result.update(best_fit=raw, candidate_count=len(candidates),
                  null_sse=null_loss*pscale*pscale,
                  affine_sse=affine_loss*pscale*pscale,
                  null_model='constant' if model == 'A' else 'affine',
                  affine_competitor_outside_model=(model == 'A'),
                  improvement_over_affine=(affine_loss-best['sse'])*pscale*pscale,
                  numerical_loss_tolerance=loss_tol*pscale*pscale,
                  numerical_coordinate_tolerance=coordinate_tol*xscale,
                  numerical_minimizer_c_values=[xcenter+xscale*c for c in distinct_c],
                  numerically_unique=unique_min,
                  unresolved_boundary_count=len(unresolved_boundaries),
                  physical_positive_loaded_slope=(raw['upper_slope'] > 0),
                  sse=raw['sse'])
    if best['c'] is not None:
        c = best['c']
        below = [x for x in u if x < c-coordinate_tol]
        at = [x for x in u if abs(x-c) <= coordinate_tol]
        above = [x for x in u if x > c+coordinate_tol]
        result['support'] = {
            'distinct_strictly_below_c': len(below),
            'distinct_at_c': len(at), 'distinct_strictly_above_c': len(above),
            'below_span': (max(below)-min(below))*xscale if len(below)>1 else 0.0,
            'above_span': (max(above)-min(above))*xscale if len(above)>1 else 0.0,
            'at_c_is_not_an_independent_loaded_point': True}

    if best['q'] == 0 or null_loss <= best['sse']+loss_tol:
        result['status'] = 'no_positive_kink'
    elif affine_loss <= best['sse']+loss_tol:
        result['status'] = 'affine_explains_as_well'
    elif unresolved_boundaries:
        result['status'] = 'numerically_unresolved'
    elif not unique_min:
        result['status'] = 'ambiguous_minimum'
    else:
        result['status'] = 'fitted'
        result.update(c=raw['c'], b=raw['b'], m=raw['m'], q=raw['q'])
    return result


def predict(fit, x):
    """Evaluate best_fit with centered arithmetic, even if not identified."""
    best = fit['best_fit'] if 'best_fit' in fit else fit
    if best is None:
        raise ValueError('no supported fit')
    p = best['centered']
    return (p['intercept'] + p['m']*(x-p['x_origin'])
            + (p['q']*max(0.0, x-p['c']) if p['c'] is not None else 0.0))
