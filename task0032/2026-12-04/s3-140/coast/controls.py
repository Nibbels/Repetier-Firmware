"""Independent small-n slot bounds, strict-order and unknown-geometry controls."""
from math import isqrt
from census import ACC,CLOCK,RATE,classify,period_sum
for n in range(1,73):
    for axis,a in enumerate(ACC):
        for entry in (False,True):
            for exit_rest in (False,True):
                def root(k):
                    limits=[RATE**2]
                    if entry:limits.append(2*a*k)
                    if exit_rest:limits.append(2*a*(n-k))
                    return isqrt(min(limits))
                reference=sum(-(-(2*CLOCK)//max(isqrt(a),root(k)+root(k+1))) for k in range(1,n))
                got=period_sum(n,axis,entry,exit_rest)
                assert (n-1)*512<=got<=reference
                if n<=32:assert got==reference
assert classify([(1,2,[(1,0)])],0)['qualify']==0
duration=period_sum(37,0,True,True)
assert classify([(1,2,[(37,0)])],duration)['qualify']==0
assert classify([(1,2,[(37,0)])],duration-1)['qualify']==1
assert classify([(1,2,[None,(1,0),None])],0)['qualify']==0
print('864 profile cases plus equality/unknown-segment controls passed')
