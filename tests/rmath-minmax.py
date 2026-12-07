#!/usr/bin/env python3
"""Check the retained RMath overloads against their pre-CU-042 semantics."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"
COMMON = r'''
#include <stdint.h>
// A core or embedding header may have defined these macros before RMath.
#define min(a,b) macro_min_must_not_expand(a,b)
#define max(a,b) macro_max_must_not_expand(a,b)
#include "RMath.h"
#if defined(min) || defined(max)
#error RMath must still remove the conflicting macros
#endif

// Frozen pre-cleanup overload set and operand ordering. The old long square
// exists only here as an oracle, never in the firmware candidate.
namespace Old {
#define OVERLOAD(T) inline T min(T a,T b) { if (a<b) return a; return b; } \
                    inline T max(T a,T b) { if (a<b) return b; return a; }
OVERLOAD(float) OVERLOAD(long) OVERLOAD(int) OVERLOAD(unsigned int)
#undef OVERLOAD
inline long sqr(long a) { return a*a; }
inline float sqr(float a) { return a*a; }
}
template<class A,class B> struct Same { enum { value=false }; };
template<class A> struct Same<A,A> { enum { value=true }; };
template<class...> struct Void { typedef void type; };
// Also compare ill-formed/ambiguous mixed-type calls, not just homogeneous calls.
#define TRAIT(NAME,NS) \
  template<class A,class B,class=void> struct NAME { typedef void Min; typedef void Max; }; \
  template<class A,class B> struct NAME<A,B,typename Void< \
    decltype(NS::min(A{},B{})),decltype(NS::max(A{},B{}))>::type> { \
    typedef decltype(NS::min(A{},B{})) Min; typedef decltype(NS::max(A{},B{})) Max; };
TRAIT(OldPair,Old) TRAIT(NewPair,RMath)
#undef TRAIT

template<class A,class... Bs> struct Row;
template<class A> struct Row<A> { enum { value=true }; };
template<class A,class B,class... Rest> struct Row<A,B,Rest...> {
    static_assert(Same<typename OldPair<A,B>::Min,typename NewPair<A,B>::Min>::value,"min type");
    static_assert(Same<typename OldPair<A,B>::Max,typename NewPair<A,B>::Max>::value,"max type");
    enum { value=Row<A,Rest...>::value };
};
template<class...> struct List {};
template<class All,class... As> struct Matrix;
template<class All> struct Matrix<All> { enum { value=true }; };
template<class... Ts,class A,class... Rest> struct Matrix<List<Ts...>,A,Rest...> {
    static_assert(Row<A,Ts...>::value,"overload row");
    enum { value=Matrix<List<Ts...>,Rest...>::value };
};
template<class... Ts> void verifyTypes(List<Ts...>) {
    static_assert(Matrix<List<Ts...>,Ts...>::value,"overload matrix");
}
void types() {
    verifyTypes(List<int8_t,uint8_t,int16_t,uint16_t,int32_t,uint32_t,int,unsigned int,long,unsigned long,float>{});
    static_assert(Same<decltype(&RMath::sqr),float(*)(float)>::value,"only live float square");
#if defined(__AVR__)
    static_assert(sizeof(int)==2 && sizeof(long)==4,"actual AVR widths");
    static_assert(Same<decltype(RMath::min(uint16_t{},uint16_t{})),unsigned int>::value,"AVR unsigned rate");
    static_assert(Same<decltype(RMath::max(int32_t{},int32_t{})),long>::value,"AVR signed period");
#endif
}
'''
HOST = r'''
#include <cassert>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <cstdio>
static unsigned count=0;
template<class T> void equal(T a,T b) { assert(a==b); ++count; }
void equal(float a,float b) {
    assert(std::isnan(b) ? std::isnan(a) : a==b);
    assert(std::signbit(a)==std::signbit(b)); ++count;
}
template<class A,class B> void check(A a,B b) {
    equal(RMath::min(a,b),Old::min(a,b));
    equal(RMath::max(a,b),Old::max(a,b));
}
template<class T> void edges(std::initializer_list<T> values) {
    for (T a : values) for (T b : values) check(a,b);
}
int main() {
    types();
    edges<int>({std::numeric_limits<int>::min(),-32768,-1,0,1,32767,std::numeric_limits<int>::max()});
    edges<unsigned int>({0,1,32767,32768,65535,std::numeric_limits<unsigned int>::max()});
    edges<long>({std::numeric_limits<long>::min(),-2147483647L-1,-1,0,1,2147483647L,std::numeric_limits<long>::max()});
    edges<uint16_t>({0,1,32767,32768,65535});
    edges<int32_t>({INT32_MIN,-1,0,1,INT32_MAX});
    for (int i=-32768; i<=32767; ++i) check(static_cast<int16_t>(i),4000);
    for (unsigned i=0; i<=255; ++i) check(static_cast<uint8_t>(i),20);
    const float inf=std::numeric_limits<float>::infinity(),nan=std::numeric_limits<float>::quiet_NaN();
    edges<float>({-inf,-3.25f,-0.0f,0.0f,1.0f,3.25f,inf,nan,-nan});
    for (float v : {-inf,-65535.0f,-1.0f,-0.0f,0.0f,1.0f,65535.0f,inf,nan,-nan})
        equal(RMath::sqr(v),Old::sqr(v));
    std::printf("RMath host: 121 ordered type pairs, %u value comparisons PASS\n",count);
}
'''
AVR = r'''
#ifdef OLD_PROBE
namespace Selected=Old;
#else
namespace Selected=RMath;
#endif
#define PROBE(NAME,T) extern "C" T NAME##_min(T a,T b){return Selected::min(a,b);} \
                     extern "C" T NAME##_max(T a,T b){return Selected::max(a,b);}
PROBE(f32,float) PROBE(s32,int32_t) PROBE(s16,int16_t) PROBE(u16,uint16_t)
extern "C" int mixed(int16_t a,int b){return Selected::min(a,b);}
extern "C" float square(float a){return Selected::sqr(a);}
'''


def host():
    with TemporaryDirectory(prefix="rfx-rmath-") as temp:
        src = Path(temp) / "probe.cpp"
        src.write_text(COMMON + HOST)
        exe = Path(temp) / "probe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(FW), str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


def avr():
    cli = shutil.which("arduino-cli")
    if not cli:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise RuntimeError("canonical Arduino AVR toolchain missing")
        print("RMath AVR probe not run: Arduino CLI unavailable")
        return
    props = subprocess.check_output([cli, "compile", "--fqbn", "arduino:avr:mega:cpu=atmega2560",
                                     "--show-properties=expanded", str(FW)], text=True)
    bindir = Path(dict(s.split("=", 1) for s in props.splitlines() if "=" in s)["compiler.path"])
    with TemporaryDirectory(prefix="rfx-rmath-avr-") as temp:
        src = Path(temp) / "probe.cpp"
        src.write_text(COMMON + AVR)
        args = [str(bindir / ("avr-g++.exe" if os.name == "nt" else "avr-g++")), "-mmcu=atmega2560",
                "-std=gnu++11", "-Os", "-Wall", "-Wextra", "-Werror", "-I", str(FW), "-S", str(src), "-o", "-"]
        actual = subprocess.check_output(args)
        reference = subprocess.check_output(args + ["-DOLD_PROBE"])
        assert actual == reference, "retained AVR code generation differs from old overloads"
        print("RMath AVR: 121 ordered type pairs and identical assembly for ten retained-operation probes PASS")


def inventory():
    # Record raw tokens, including extraction strings and independent fixtures.
    # Historical research text is reported as evidence, not treated as live C++.
    result = subprocess.run(["git", "grep", "-n", "-I", "-w", "-e", "sqr", "--", "Repetier", "tests", "tools",
                             "research", ".github", ":(exclude)tests/rmath-minmax.py"], cwd=ROOT, text=True, capture_output=True)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    print("RMath square token inventory (including historical/fixture hits):\n" + result.stdout)


if __name__ == "__main__":
    inventory()
    host()
    avr()
