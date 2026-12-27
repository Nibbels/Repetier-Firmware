"""Timer0 B and overflow on #2995 Solo for positive E intervals >=30.

Same inputs as solo_timer_fences.py. See solo_timer_chunks.md for the
first-short-gap lemma, the boundary cases and scope. No release claim.
"""
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_timer_fences as hold

previous = hold.compare


def structure(root,archive):
    with ZipFile(archive) as z:
        owner = root/'Repetier/PhysicalEClock.h'
        data=z.read(hold.carry.BOARD+'/build/sketch/'+owner.name)
        assert data.split(b'\n',1)[1] == owner.read_bytes()
    # Enumerate both boundaries of takeOffset() for every possible
    # last chunk. Larger waits prepend more full chunks.
    for final in range(1,255):
        remaining=254+final
        for expected in (254,final):
            chunk=min(remaining,254)
            remaining-=chunk
            assert chunk==expected and 2<=chunk+1<=255
        assert remaining==0
    assert 101+64*2+1==230 and 101+64*31+1==2086
    # Counting a carry up to 262 earlier. A new arm may schedule
    # a full chunk even without charging an A body for that sample.
    assert 2*230+(254+1)*64+1>16384+262
    # Solo_pair.linked() checks the full paths without an E rising
    # edge, including the lease cut. Short waits cannot start on STEP.
    assert 202+1<230 and 236+1402+2<2086
    # Initial OCR0B=64 and all following increments are 64. Even
    # immediate visibility at wrap leaves 4032 clocks to the last B.
    assert 64*(256-192)-64==4032


def compare(raw,switched,fg,fragment,prefix,suffix):
    previous(raw,switched,fg,fragment,prefix,suffix)
    cap=lambda b: hold.bounded_returns(raw,b)
    # No third autonomous A inside the old T1 in a direct B window:
    # at most two such A, one new arm, three resumed instructions.
    assert 2*236+fragment[3]<230+2086
    assert 230+101+64*30+1<=2*236+fragment[3]  # 29 fails this sufficient test.
    # One B crossing a fresh gate requires A,B,A in that order.
    # After A2 until RETI at most one arm, no other autonomous A.
    assert prefix[4]+236<2086
    # From A2 until A4, allow one more autonomous A and all arms.
    # Either one last normal/terminal entry or up to two early ones.
    assert cap(0)==2
    assert prefix[4]+2*236+max(max(fg)+404,max(switched)+2*306)<2*2086
    for h,b,bwork,tail,shift in ((4032,0,0,112,0),(8128,1,2092,112,4096),
                                 (16384,4,1402+4*690,74,0)):
        a0=1+(h+262+2086-230)//2086
        assert (h,a0) in ((4032,3),(8128,5),(16384,9))
        fixed=111+6+bwork+tail-shift
        stay=fixed+236*a0+fragment[1+a0+b+2]
        active=fixed+suffix[1+b]+raw[1+b+1+cap(b)+1]+cap(b)*306+404
        rows=[]
        for m in range(1+(b+1)//2):
            # In at most one gate a single B suffices.
            j=cap(b-max(0,2*m-1))
            one=(b==1 and m==1)
            a=3 if one else a0
            kt=1+a+1+m+2+b
            kf=a+6+b-m
            # Mechanical and final terminal selection share the
            # same spacing bound after a new hold. No grant fits.
            ks=a+3+b-m+j
            assert max(kt,kf,ks+2,1+a0+b+2)<=hold.carry.LIMIT
            ko=1 if one else 4 if not b else 1+a+1+b
            starts=400*m
            if m:
                starts+=prefix[4 if one else kt]
            if m==2:
                starts+=prefix[kt//2]
            assert m<=2
            cost=fixed+236*a+suffix[ko]+starts
            rows.append((cost+fg[kf]+404,cost+switched[ks]+306*j))
        bound=max(stay,active,*[x for pair in rows for x in pair])
        print('CHUNK',h,a0,stay,active,rows,bound,'releaseProof=False')
        assert bound == {4032:3946,8128:3817,16384:14779}[h]
        assert bound < (4032 if b<4 else 16384)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    args=tuple(Path(p).resolve() for p in sys.argv[1:])
    structure(*args)
    with patch.object(hold,'compare',compare):
        hold.run(*args)
