#!/usr/bin/env python3
"""Synthetic timing comparison of PressureMeasurement's full vs early reject.
No firmware mutation, motor control, or hardware timing claim."""
from itertools import product
from statistics import mean


def run(n, cadence, phase, until, pattern, early):
    start = phase
    next_at = 15
    attempts = count = 0
    low, high = 32767, -32768
    reads = 0
    while start < 60000:
        read = start + cadence
        if start >= next_at:
            if start < until:
                sample = (100 if (start // cadence) % 2 else -100) if pattern == 'alternating' else (100 if (start // cadence) % 3 == 0 else 0)
            else:
                sample = 0
            low, high = min(low, sample), max(high, sample)
            count += 1
            reads += 1
            failed = high-low >= 15
            if count == n or (early and failed):
                if not failed:
                    return True, read, reads
                attempts += 1
                if attempts == 5:
                    return False, read, reads
                next_at = read + 100 + 15
                count, low, high = 0, 32767, -32768
            else:
                next_at = start + 15
        start += cadence
    raise AssertionError('unbounded model')


def main():
    print('readings,cases,both_stable,old_only,new_only,both_failed,mean_ms_gain_both_stable,mean_reads_gain_all')
    for n in (3, 5, 8):
        rows = []
        for cadence, pattern, phase, until in product((125,154,190), ('alternating','sparse'), range(0,125,25), range(0,5001,25)):
            old = run(n,cadence,phase,until,pattern,False)
            new = run(n,cadence,phase,until,pattern,True)
            rows.append((old,new))
        both = [(a,b) for a,b in rows if a[0] and b[0]]
        print(n,len(rows),len(both),sum(a[0] and not b[0] for a,b in rows),sum(b[0] and not a[0] for a,b in rows),sum(not a[0] and not b[0] for a,b in rows),round(mean(a[1]-b[1] for a,b in both),2),round(mean(a[2]-b[2] for a,b in rows),2),sep=',')
    print('example',run(3,154,0,2400,'alternating',False),run(3,154,0,2400,'alternating',True))


if __name__ == '__main__':
    main()
