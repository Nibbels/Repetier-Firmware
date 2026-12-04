"""Evaluate sub-100-ms motion demand and rate/burst envelopes of a private slice."""
import argparse
import hashlib
import importlib.util
import json
import struct
from pathlib import Path

import numpy as np

BASE_SCRIPT = 'cf4c5df1dd841a4fb7f02842a4511a712289d7a2d311f48048a21ccd3aaff57b'
PRIVATE_SLICE = '6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326'


def drawup(cumulative, durations, rate):
    """Maximum bytes in excess of R*t between any two fluid segment boundaries."""
    t = np.r_[0., np.cumsum(durations)]
    x = np.r_[0, np.cumsum(cumulative)] - rate * t
    drawups = x - np.minimum.accumulate(x)
    end = int(np.argmax(drawups))
    start = int(np.argmin(x[:end+1]))
    return start, end, float(drawups[end])


def bounds(rows):
    sizes = np.array([r['bytes'][3] for r in rows])
    dt = np.array([r['dt'] for r in rows])
    seconds = np.r_[0., np.cumsum(dt)]
    bytes_ = np.r_[0, np.cumsum(sizes)]
    assert np.all(sizes > 0) and np.all(dt > 0)
    peaks = []
    for ms in (1, 5, 10, 20, 50, 100, 1000):
        w = ms * .001
        cuts = np.unique(np.clip(np.r_[seconds,seconds-w],0,seconds[-1]-w))
        delta = np.interp(cuts+w,seconds,bytes_) - np.interp(cuts,seconds,bytes_)
        high = np.argmax(delta)
        peaks.append(dict(ms=ms,bytes=float(delta[high]),bytesPerSecond=float(delta[high]/w)))
    rate = 20000
    first, end, excess = drawup(sizes, dt, rate)
    q = group_q = peak = group_peak = 0.
    grouped_worst_end = grouped_worst_start = group_start = None
    for i,(size,duration) in enumerate(zip(sizes,dt)):
        # Fluid queue after a segment, discrete queue immediately before the next batch.
        q = max(0., q + size - rate*duration)
        peak = max(peak,q)
        if group_q == 0.: group_start=i
        group_q += size
        if group_q>group_peak:
            group_peak,grouped_worst_end,grouped_worst_start = group_q,i,group_start
        group_q = max(0., group_q-rate*duration)
    assert abs(peak-excess)<1.e-5
    # Independent closed form for discrete batches: B_i - B_j - R*(t_i-t_j).
    x = bytes_[:-1]-rate*seconds[:-1]
    max_batched = np.max(sizes+x-np.minimum.accumulate(x))
    assert abs(group_peak-max_batched)<1.e-5
    return dict(serviceBytesPerSecond=rate,timedGroupCount=len(rows),
        commandedSeconds=float(seconds[-1]),binaryBytesInCore=int(bytes_[-1]),
        rollingPeaks=peaks,fluidExcessBytes=excess,
        fluidExtremal=dict(firstLine=rows[first]['first'],lastLine=rows[end-1]['line'],
            seconds=float(dt[first:end].sum()),bytes=int(sizes[first:end].sum())),
        wholeGroupExcessBytes=float(group_peak),
        groupedExtremal=dict(firstLine=rows[grouped_worst_start]['first'],
            lastLine=rows[grouped_worst_end]['line'],
            seconds=float(dt[grouped_worst_start:grouped_worst_end].sum()),
            bytes=int(sizes[grouped_worst_start:grouped_worst_end+1].sum())))


def analyze(script, source):
    assert hashlib.sha256(script.read_bytes()).hexdigest() == BASE_SCRIPT
    assert hashlib.sha256(source.read_bytes()).hexdigest() == PRIVATE_SLICE
    spec = importlib.util.spec_from_file_location('base_demand', script)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    base.peaks = bounds
    run = base.analyze(source)
    assert run['executableCommands'] == 98191
    return dict(inputSha256=PRIVATE_SLICE,baseScriptSha256=BASE_SCRIPT,
                timedSourceLines=run['timedSourceLines'],**run['windows'], releaseProof=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('baseScript','privateSlice','output'):
        parser.add_argument(field, type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(analyze(args.baseScript,args.privateSlice),indent=2)+'\n')
