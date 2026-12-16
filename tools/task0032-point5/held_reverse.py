"""Reproduce the two #2935 final-balance failures without a synthetic STEP.

The regular G1 test and its zero-debt condition remain in their own file.
This negative diagnostic is only for a named command count and arrival.
Check the opposite predicate on those exact inputs, preserve both physical
and pending counts verbatim. It cannot certify an empty extrusion queue.
"""
from hashlib import sha256
from pathlib import Path
import inspect
import g1_stream_linked as stream

# board, original G1 count, first frame completion: base, ECMP, physical
EXPECTED = {
    ('RF2000-X44',32,6422282): (115,4,120),
    ('RF2000v2',32,6258575): (116,4,121),
}


def negative_trial(key):
    assert key in EXPECTED
    assert sha256(Path(stream.__file__).read_bytes()).hexdigest()=='23bf38173b083dcddce0db5470788582c81e22403b122750e86a5b9bb26c243a'
    source = inspect.getsource(stream.trial)
    end = '    assert issued==nominal_e+extra_e==physical_e and not c.symget(OUTPUT,2,signed=True)'
    fields = 'finalPending=0,finalLead=0'
    assert source.count(end)==source.count(fields)==1
    # Observe the closed time window. No stimulus, register, memory,
    # modeled time or execution changes. TIMSK0 bit 1 must be clear.
    observe = """
    assert image.board==expected_key[0]
    assert (nominal_e,extra_e,physical_e)==expected_result
    assert issued==nominal_e+extra_e==physical_e-1
    assert not lead and pending==c.symget(OUTPUT,2,signed=True)==-1
    assert c.symget(OUTPUT,1,13,signed=True)==1
    assert not c.mem[0x6e]&2 and clock.due is None
    assert e_publications[-1]['kind']=='lead' and e_publications[-1]['delta']==-1
    assert e_pulses[-1]['cycle'] < e_publications[-1]['cycle']
    assert now-e_publications[-1]['cycle']>3000000
    print('HELD', expected_key, 'last publication',e_publications[-1],
          'end',now,'physical',physical_e,'pending',pending,'releaseProof=False',flush=True)
"""
    instrumented=source.replace(end,observe).replace(fields,'finalPending=pending,finalLead=lead')
    scope=dict(vars(stream),expected_key=key,expected_result=EXPECTED[key])
    exec(compile(instrumented,'negative-held-reverse.py','exec'),scope)
    return scope['trial']
