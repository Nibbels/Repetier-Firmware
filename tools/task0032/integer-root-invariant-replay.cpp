// Independent arithmetic model of the exact 15-round AVR integer root.
// Test only: no production changes; compile with assertions and UBSan.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <random>
#include "../../Repetier/ExactEnergyRoot.h"
static uint16_t floorPrefix(uint32_t n) {
 uint32_t a=n;uint16_t mask=0xc000,b=0x4000;bool carry=false;
 uint32_t q=0;
 for(unsigned k=0;k<15;++k){
  uint32_t t=1u<<(15-k);uint64_t R=uint64_t(n)-uint64_t(q)*q;
  uint64_t test=uint64_t(2)*q*t+uint64_t(t)*t;
  assert((R<<k)<(1ull<<33));
  assert(a==uint32_t(R<<k));assert(carry==bool((R<<k)>>32));
  assert(b==((test<<k)>>16));
  uint16_t hi=a>>16;
  bool take=carry||hi>=b;
  assert(take==(R>=test));
  if(take){a=(uint32_t(uint16_t(hi-b))<<16)|uint16_t(a);b|=mask;q+=t;}
  bool insert=mask&1;mask>>=1;b^=mask;
  carry=(a>>31)!=0;a=(a<<1)|uint32_t(insert);
 }
 assert(b==q && !(b&1));
 uint64_t R=uint64_t(n)-uint64_t(q)*q;
 assert(a==(uint32_t(R<<15)|1));assert(carry==bool((R<<15)>>32));
 bool take=carry||uint32_t(b)<uint32_t(a>>16)+((a>>15)&1);
 assert(take==(R>=uint64_t(2)*q+1));if(take)++b;
 return b;
}
int main(){unsigned long cases=0;uint32_t cap=0x7fffffff;
 auto check=[&](uint32_t n){auto r=floorPrefix(n);assert(uint64_t(r)*r<=n && uint64_t(r+1)*(r+1)>n);++cases;};
 for(uint32_t r=0;r<=46340;r++){uint32_t sq=r*r;for(int k=-3;k<=3;k++){int64_t x=int64_t(sq)+k;if(x>=0&&x<=cap)check(x);}for(uint32_t x:{sq+r,sq+r+1})if(x<=cap)check(x);}
 check(cap);check(cap-1);std::mt19937 rng(320039);for(int i=0;i<1000000;i++)check(rng()&cap);
 printf("%lu cases, 15-round residual/partial-root invariant and exact final bit PASS\n",cases);
 using namespace ExactEnergyRoot;
 for(uint32_t i=0;i<193;++i) {
    const uint64_t n=uint64_t(i+64)<<24, q=uint32_t(knot(uint8_t(i)))+32768;
    assert(q*q>=n && (q-1)*(q-1)<n);
    if(i)assert(knot(uint8_t(i))>knot(uint8_t(i-1)) &&
                knot(uint8_t(i))-knot(uint8_t(i-1))<=(i==1?256:255));
 }
 for(uint32_t x=1UL<<24;x<(1UL<<30);++x){
    const uint32_t q=fastEnergyRoot(x);
    assert(q*q<=x && (q+1)*(q+1)>x);
 }
 puts("1056964608 actual-source fast energy root inputs PASS");
}
