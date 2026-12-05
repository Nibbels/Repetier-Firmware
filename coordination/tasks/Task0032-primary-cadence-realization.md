# Physical primary edge cadence realization

The nominal integer arm periods are not the achieved physical rate.
Current Timer1 anchors the next full period after the old primary edge,
without repaying the next vector's prefix. This is safe against early
edges but may be unnecessarily slow. Quantify before considering a
different compare chronology. The existing serial and nested X/E
fixtures already observe each linked X rise; retain those timestamps
and compare each destination slot's armed period with the actual
consecutive edge gap. In this fixed X-primary scope the prior anchor
follows the prior rise and the next compare cannot precede its full
period, so assert no shortening. Report aggregate actual and requested
cycles, min/max excess and mean rate separately for all gaps and for
nominal maximum-period gaps. Exclude initial activation and all final E
settlement/idle. No observed gap becomes a future arrival bound.

Prior #1754 dense nested Advance test (3x192, 5000 primary slots/s,
419430 Q23, deferSregRestore=false): independently calculated sum of
all 576 arm periods 2641706 clocks. Reported complete-chain elapsed
3152593/3144011/3119440/3151505 clocks (RF1000/RF2000/RF2000v2/X44).
Ratio of nominal sum to whole-chain elapsed 83.79/84.02/84.69/83.82%;
not physical plateau speed or isolated prefix cost because these
elapsed times include initial activation, retries and final E tail.
The new diagnostic separates the relevant physical edge intervals.

Preserve no-early-edge, compare-tail, long-wait, CMP, direct/guarded,
stop, heater and E service contracts. No repayment, production change,
new speed tolerance, rate/group selection or release proof in this
commit. Hosted exact-image measurements pending. FLASH FORBIDDEN.
