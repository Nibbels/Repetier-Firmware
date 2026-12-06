"""Exact-image ECMP float-helper regression with an integer/rational oracle.

This executes the linked AVR conversion, division, scaling and lround
routines, not Python/host binary32 arithmetic. The finite cases corroborate
the reviewed normal-positive guard/sticky rounding contract; they do not
prove all helper inputs or matrix/calibration ownership by sampling.
"""
from fractions import Fraction
import random
import re

U=1<<23
MAX_RELIEF=65535
MAX_LAYER_SPAN=(1<<32)-1
MAX_PRODUCT=20*MAX_RELIEF*MAX_LAYER_SPAN


def nearest_even(q):
    n,r=divmod(q.numerator,q.denominator)
    return n+int(2*r>q.denominator or (2*r==q.denominator and n&1))


def positive_bits(q):
    """Exact nearest-even normal binary32 encoding (or zero)."""
    q=Fraction(q)
    assert q>=0
    if not q:return 0
    exponent=q.numerator.bit_length()-q.denominator.bit_length()
    if q<Fraction(2)**exponent:exponent-=1
    significand=nearest_even(q*Fraction(2)**(23-exponent))
    if significand==1<<24:
        significand>>=1;exponent+=1
    assert -126<=exponent<=127 and U<=significand<2*U
    return ((exponent+127)<<23)|(significand-U)


def positive_value(bits):
    if not bits:return Fraction(0)
    exponent=(bits>>23)-127
    assert -126<=exponent<=127
    return Fraction(U+(bits&(U-1)))*Fraction(2)**(exponent-23)


def foreground_owner(img):
    function="recalculateZCompensation()"
    names=[name for name in img.symbols if name==function or
           re.fullmatch(re.escape(function)+r" \[clone \.part\.\d+\]",name)]
    assert len(names)==1 and img.sizes[names[0]], ("ambiguous or missing ECMP body",names)
    owner=names[0]
    if owner!=function:
        # GCC split off the nonzero-CMP branch at both genuine foreground
        # callsites. Check the linked JMP/CALL target, the preceding guard's
        # register and actual SRAM address (ZMotion::compensationEnabled_).
        assert img.sizes["Printer::zMotion"]==43
        enabled=img.addr("Printer::zMotion")+42
        service=img.find("EepromZones::AvrDevice::service()")
        periodic=img.symbols["Commands::checkForPeriodicalActions(FirmwareState)"]
        expected={address:img.sizes[name] for name,address in img.symbols.items() if address in (service,periodic)}
        seen=[]
        for pc,(size,op,args,_) in img.code.items():
            if op not in ("call","rcall","jmp","rjmp"):continue
            target=pc+size+int(args[0][1:]) if op.startswith("r") else int(args[0],0)
            if target!=img.symbols[owner]:continue
            assert op in ("call","rcall")
            _,load,operands,_=img.code[pc-6]
            assert load=="lds" and int(operands[1],0)==enabled
            assert img.code[pc-2][1:3]==("cpse",(operands[0],"r1"))
            scope=[start for start,length in expected.items() if start<=pc<start+length]
            assert len(scope)==1
            seen.extend(scope)
        assert sorted(seen)==sorted((service,periodic)),("missing or repeated guarded ECMP caller",seen)
    return owner


def replay_ecmp_math(mod,img):
    # Check that the actual foreground function reaches the helpers;
    # all four canonical images must contain the reviewed operation
    # order, not an unrelated floating-point library from a host.
    fn=foreground_owner(img)
    start=img.symbols[fn];end=start+img.sizes[fn]
    called=[]
    for pc,(size,op,args,_) in img.code.items():
        if start<=pc<end and op in ("call","rcall"):
            called.append(int(args[0],0) if op=="call" else pc+size+int(args[0][1:]))
    names=("__floatundisf","__floatunsisf","__floatsisf","__divsf3","__mulsf3","lround")
    counts={n:called.count(img.symbols[n]) for n in names}
    assert counts["__floatundisf"]==4 and counts["__divsf3"]==2
    assert counts["__floatunsisf"]>=1 and counts["__floatsisf"]>=1
    assert counts["__mulsf3"]>=1 and counts["lround"]==1
    rng=random.Random(3201703)
    c=mod.CPU(img)
    maxima={n:0 for n in names};calls={n:0 for n in names}
    def invoke(name,value,second=None):
        c.r[:]=bytes(32);c.sreg=0;c.cy=0
        c.timeline=[];c.calls=[];c.edges=[]
        if name=="__floatundisf":
            c.r[18:26]=value.to_bytes(8,"little")
        else:
            c.r[22:26]=value.to_bytes(4,"little")
            if second is not None:c.r[18:22]=second.to_bytes(4,"little")
        result=c.run(img.symbols[name])
        assert c.r[1]==0 and c.sp==0x21ff and not c.return_stack
        maxima[name]=max(maxima[name],c.cy);calls[name]+=1
        return result

    # Conversion across every discarded-bit width in the actual
    # product domain. Include exact halves, guard/sticky neighbors,
    # even/odd significands and carry into the next exponent.
    integers={0,1,U-1,U,U+1,MAX_PRODUCT}
    for shift in range(30):
        residues={0,(1<<shift)-1}
        if shift:residues.update(((1<<(shift-1))-1,1<<(shift-1),(1<<(shift-1))+1))
        for significand in (U,U+1,2*U-2,2*U-1,rng.randrange(U,2*U)):
            for residue in residues:
                x=(significand<<shift)+residue
                if x<=MAX_PRODUCT:integers.add(x)
    for x in sorted(integers):
        expected=positive_bits(x)
        assert invoke("__floatundisf",x)==expected,(img.board,x)
        if x<1<<32:assert invoke("__floatunsisf",x)==expected
        if x<1<<31:assert invoke("__floatsisf",x)==expected

    # Exact geometric ratios in the admitted span/relief domain:
    # ordinary rise/(20R) and both crossing products. These are
    # independent positive integer operands, not a float reference.
    pairs=set()
    for relief in (1,2,3,7,31,255,256,1023,32767,32768,65534,65535):
        for rise in (1,max(1,relief-1),relief):
            pairs.add((rise,20*relief,False))
            for layer in (1,2,65535,(1<<24)-1,1<<24,MAX_LAYER_SPAN):
                for overlap in (1,max(1,layer-1),layer):
                    pairs.add((rise*overlap,20*relief*layer,True))
    for _ in range(128):
        relief=rng.randint(1,MAX_RELIEF);rise=rng.randint(1,relief)
        layer=rng.randint(1,MAX_LAYER_SPAN);overlap=rng.randint(1,layer)
        pairs.add((rise*overlap,20*relief*layer,True))
    maximum=0;witness=None
    for numerator,denominator,wide in sorted(pairs):
        assert 0<20*numerator<=denominator<=MAX_PRODUCT
        a=invoke("__floatundisf" if wide else "__floatsisf",numerator)
        b=invoke("__floatundisf" if wide else "__floatunsisf",denominator)
        assert a==positive_bits(numerator) and b==positive_bits(denominator)
        ratio=invoke("__divsf3",a,b)
        assert ratio==positive_bits(positive_value(a)/positive_value(b)),(img.board,numerator,denominator)
        # Exact power-of-two scale: all positive results stay normal
        # and representable throughout this bounded integer domain.
        scaled=invoke("__mulsf3",ratio,positive_bits(U))
        expected=positive_value(ratio)*U
        assert positive_value(scaled)==expected
        rounded=invoke("lround",scaled)
        floor=expected+Fraction(1,2)
        assert rounded==floor.numerator//floor.denominator<=419430,(img.board,numerator,denominator)
        if rounded>maximum:maximum=rounded;witness=[numerator,denominator,wide]

    # Analytic envelope assuming nearest-even normal conversions and
    # division. Two numerator-side errors (convert/divide), one
    # denominator-side error; scaling by 2^23 adds no rounding error.
    u=Fraction(1,1<<24)
    bound=Fraction(U,20)*(1+u)**2/(1-u)
    assert bound<Fraction(838861,2) and maximum==419430
    return dict(conversionInputs=len(integers),geometryRatioPairs=len(pairs),
        foregroundFunction=fn,foregroundLinkedHelperCalls=counts,helperInvocations=calls,
        maximumObservedHelperCycles=maxima,maximumObservedRatioUnits=maximum,
        witness=witness,conditionalExactUpperQ23=str(bound),
        roundedConditionalUpperUnits=419430,releaseProof=False,
        scope="Linked positive normal arithmetic regression; still requires complete geometry/ownership and helper rounding proof")
