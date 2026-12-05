#!/usr/bin/env python3
"""Check calibration bounds, exact linear identity and recovered midpoints."""

from fit_voltage import S_KNOTS, fit_voltage
from compare_models import Load, curve


def main():
    assert fit_voltage([(1, 1), (24, 24), (255, 255)]) == list(S_KNOTS)
    for points in ([(3, 3), (5, 5), (6, 5)], [(8, 5), (9, 6), (10, 22)],
                   [(33, 3), (80, 3), (100, 18), (150, 18)]):
        anchors = fit_voltage(points)
        assert anchors == sorted(anchors)
        assert (anchors[0], anchors[-1]) == (points[0][0], points[-1][0])
    for bad in ([(1, 12), (2, 8), (3, 13)], [(1, 11), (2, 11), (3, 11)],
                [(1, 1), (23, float('inf')), (24, 23)], [(3, 3), (5, 5)],
                [(0, 1), (1, 3), (2, 5)], [(1, 1), (8, 2), (8, 5)]):
        try:
            fit_voltage(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    # Use dense synthetic observations to check the inverse fitter at the three
    # interior voltage targets independently of any sparse-curve approximation.
    means = curve(Load('R', 200, 1, 220, 3), 'PWM')
    points = list(enumerate(means))[1:160]
    anchors = fit_voltage(points)
    for s, q in zip(S_KNOTS, anchors):
        target = means[1] + (means[159] - means[1]) * (s - 1) / 254
        assert abs(means[q] - target) <= min(abs(v - target) for _, v in points) + 1e-12
    print('voltage fit: identity, plateaus, endpoints, input rejection, nearest five observed voltage points PASS')


if __name__ == '__main__':
    main()
