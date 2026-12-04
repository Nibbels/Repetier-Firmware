# Finite pressure-tracking envelopes

Inputs are fixed, signed changes of the physical target at their actual atomic publication cycles. The initial pending balance and direction are both zero. Traces include physical pulses so their observed error can be checked independently. No toolpath coordinates are included.

`eligibility.py` uses a single bound on the maximum time to one physical pulse while debt of a fixed sign has magnitude at least two. Its window formula permits an opposing singleton to remain stationary.

`directed_service.py` tracks every possible pair of debt and last commanded direction at each target publication. Signed debt between publications can only move toward zero. An eligible first pulse must occur within the aligned or reversing deadline, depending on the active direction. A first pulse leaves the direction matching all remaining debt, including a singleton. The algorithm counts only strictly earlier deadlines and allows more early pulses and direction flips than the physical firmware. It restarts its deadlines at each publication. The 4,536 independent tick-by-tick tests cover sign, delay, singleton and coincident-edge cases.

For the 60-command timeline, even an equal 53,872-clock deadline for both directions gives a signed bound of [−2,+2] steps. At 53,873 clocks this enclosure widens to [−2,+3]. For the 32-command stream the equal-deadline threshold is 10,363 clocks. The real image must satisfy the separate response, exclusive ownership, stable calibration and no-inhibit assumptions for these deadlines. A new schedule, calibration, power fault or print sequence requires its own analysis.

```sh
python directed_service.py trace-32.json trace-60.json
```
