"""Small bounded counterexamples, additional to the 3732 paired schedules."""
import subprocess as sp
from policies import POLICIES
from replay import decode, stimulus


def witnesses(directory):
    def measure(case,p):
        data,env=stimulus(case)
        raw=sp.check_output([directory/(p+'.elf'),'trace'],input=data,env=env)
        return decode(raw,case[3],p),raw

    t=('exact',.05,.001,20,.375,1850,0)
    for n in (95,273):
        for profile in ('absolute','jitter','irregular','burst','foreground','overflow','timer'):
            case=('extra',profile,t,n,128000,20)
            (c,_,r),control=measure(case,'stock')
            assert r['windows']==0 and r['uses']==0
            assert all(measure(case,p)[1]==control for p in POLICIES[1:])
            if profile=='absolute':
                assert (c[:45,2]<32).all() and c[45,2]==32
                assert (c[3:5,5]==[1,0]).all()
    print('14 native-clock prefix controls with unchanged outputs and no complete windows')
    case=('shallow','irregular',('angle-0',.05,0,20,.375,1100,32000),300,128000,20)
    for p,depth,rate,idle,end in [('stock',11,9142,0,7979991),('fine',0,154,9481,10273843),
                                  ('endpoints',0,154,9481,10273843)]:
        (c,_,r),_=measure(case,p)
        assert tuple(c[250,:4])==(6619520,6619520,depth,rate)
        assert r['idle']==idle and r['ticks']==end
        print(p,'251..254 q/vmax',c[250:254,2:4].tolist(),'reverse',r['rev'])
    # The worst irregular eight-command spread regression. Fixed admissions,
    # no change of primary, compare trims to distinguish phase from amplitude.
    import math
    import numpy as np
    case=('axis','irregular',('angle-0',.05,0,20,.375,6250,0),500,128000,20)
    for p in ('stock','fine','endpoints','backstop'):
        (c,_,r),_=measure(case,p)
        assert np.array_equal(c[:,0],c[:,1])
        assert r['samples']==60
        low=np.flatnonzero(c[:,2]<=5)+1
        windows=np.ones(8)
        v=np.convolve(c[:,9],windows,'valid')*16000000/(np.convolve(c[:,11],windows,'valid')
                                                      *float(np.float32(152.38)))
        def span(trim):
            a=v[trim:len(v)-trim]
            return 100*(a.max()-a.min())/(a.max()+a.min())
        assert math.isclose(span(100),r['spread'],abs_tol=1e-5)
        print(p,'q<=5 after G1 80',low[low>80], 'spreads at 10/15/20/25/30% trim',
              [round(float(span(t)),4) for t in (50,75,100,125,150)],'total absolute error',r['absErr'])
