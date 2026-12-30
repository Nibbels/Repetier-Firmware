"""X44 #2995. Insert one positive COMPA service before masked Advance rounding."""
from contextlib import contextmanager
from copy import copy
from unittest.mock import patch

from joint import wait_rxrasterx as r


@contextmanager
def pulse(cpu):
    """Run COMPA at the synthetic last boundary before rounding, outside Timer1 own time."""
    events=[]
    original=cpu.boundary
    def inject(pc):
        if pc==0x312c8:
            assert not events and cpu.flag(7) and cpu.state()[0]==1 and cpu.state()[-1]==7
            # A separate trace and instruction state, shared AVR RAM. The
            # vector gets the same stack pointer. Keep Timer1 costs separate.
            other=copy(cpu)
            for field in ('r','calls','return_stack','edges'):
                setattr(other,field,copy(getattr(cpu,field)))
            for field in ('boundary','read'):
                vars(other).pop(field,None)
            r.service(other)
            assert other.mem is cpu.mem and other.state()==cpu.state() and cpu.state()[0]==0
            events.append(other.cy-2)
        return original(pc)
    with patch.object(cpu,'boundary',inject):
        yield events
