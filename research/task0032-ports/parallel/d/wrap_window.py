"""Timer0 overflow on normal I=36 paths, with no bound on UART demand."""
from parallel.d.wrap import GRID, PREFIX


def carry_cost(b, heavy, ordinary):
    # Before the physical wrap, B(-4032) has been selected, for at
    # least this long if still running. No lower ISR can then be active.
    paid = GRID-64-(3708-PREFIX)
    assert paid == 436
    plain = 111+heavy+(b-1)*ordinary
    earlier = heavy+b*ordinary-paid
    return max(plain, earlier)


def reserve(old, fresh, budget, last):
    # A returning old T1 and a passing regular T1 spend a single pool
    # of open instructions. A full pass has at least three. A last
    # incomplete T1 is charged independently with 404 clocks.
    return max(old[k]+fresh[budget-k] for k in range(min(last, budget-3)+1))


def window(proof, b, heavy, ordinary):
    if b not in (1, 2, 3) or not 0 < ordinary <= heavy <= 1402:
        raise ValueError('At most one complete new Timer1 through the gate')
    fg, fragment, prefix, suffix = proof
    horizon = 64+b*GRID
    a = 1+(horizon+262)//2470
    # Retain exactly one in-flight instruction and the visibility/ack
    # charges even when they could overlap a service.
    common = 6+64+10+carry_cost(b, heavy, ordinary)+a*236
    assert 236+heavy+2 < 2470
    stays = common+fragment[1+a+b+2]
    leaves = common+suffix[1+a+b+1]+fg[a+6+b]+404
    outcomes = [stays, leaves]
    if b >= 2:
        kt = 1 + (a+1+1+2) + b
        kf = a+6+b-1
        assert max(kt, kf) <= 23
        charge = reserve(suffix, prefix, kt, 1+a+b+1)
        outcomes.append(common+charge+400+fg[kf]+404)
    return dict(horizon=horizon, autonomous=a, bounds=outcomes,
                strict=max(outcomes)<horizon)


def check(curves):
    proof = curves[2:]  # raw and switch-conditioned foreground are unused
    wide = window(proof, 3, 1402, 690)
    warm = window(proof, 2, 850, 467)
    assert wide['strict'] and max(wide['bounds']) == 10076
    assert warm['strict'] and max(warm['bounds']) == 7982
    for b, heavy, light in ((2, 1402, 690), (1, 850, 467)):
        assert not window(proof, b, heavy, light)['strict']
    return dict(regular=wide, warm=warm)
