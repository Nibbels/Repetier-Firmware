# First exact-current stack/host attempt

Run 47467583523 on archive commit 0cfd2c21386c2a9994aeeb99da23fc63279e976f:
stack job 145508108931 stopped at the missing helper search path
(`ModuleNotFoundError: weak_serial_guard`), not a firmware or stack failure.
M360 passed (5 actual RX bytes, 2292370 clocks between heater grants);
M117 reached the inherited assertion that the entire dispatch must precede
the next heater grant. The renderer now deliberately allows thermal service
during dispatch. The revised observer requires dispatch and grant after fit,
records actual before/during/after relation, and retains every other
ADC, lease, RX, DMS and dispatch assertion. No assumption of the new relation
until the replay runs. Original failed logs retained in Actions.
