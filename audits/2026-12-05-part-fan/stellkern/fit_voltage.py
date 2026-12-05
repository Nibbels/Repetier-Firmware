#!/usr/bin/env python3
"""Fit the five part-fan drive points from averaged terminal-voltage readings.

Input CSV columns: q,volts. The first and last readings must be the chosen
running minimum and useful maximum on one physical installation and waveform.
This optional offline fit makes no assumptions about rated fan current.
"""

import argparse
import csv
from math import isfinite


S_KNOTS = (1, 65, 128, 192, 255)


def fit_voltage(samples):
    if len(samples) < 3:
        raise ValueError('include at least one measured interior point')
    previous_q, previous_v = 0, 0.0
    for q, volts in samples:
        if type(q) is not int or not previous_q < q <= 256:
            raise ValueError('q values must increase strictly within 1..256')
        if not isfinite(volts) or volts < previous_v or volts <= 0.0:
            raise ValueError('check repeated readings: voltages must be positive, finite and nondecreasing')
        previous_q, previous_v = q, volts

    low, high = samples[0], samples[-1]
    if high[1] == low[1]:
        raise ValueError('the data show no usable voltage span')
    # Model only the interval covered by the observations. Keep both chosen
    # endpoints even in the presence of a measured plateau.
    estimated = []
    for (q0, v0), (q1, v1) in zip(samples, samples[1:]):
        for q in range(q0, q1):
            v = v0 + (v1 - v0) * (q - q0) / (q1 - q0)
            estimated.append((q, v))
    estimated.append(high)

    anchors = [low[0]]
    for s in S_KNOTS[1:-1]:
        target = low[1] + (high[1] - low[1]) * (s - 1) / 254
        q, _ = min(estimated, key=lambda point: abs(point[1] - target))
        anchors.append(q)
    anchors.append(high[0])
    return anchors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', help='CSV readings from one qualified fan installation')
    args = parser.parse_args()
    with open(args.csv, newline='', encoding='utf-8-sig') as source:
        reader = csv.DictReader(source)
        samples = [(int(row['q']), float(row['volts'])) for row in reader]
    print('q at S=1,65,128,192,255:', *fit_voltage(samples))


if __name__ == '__main__':
    main()
