#include "Repetier/MotionNumericDomain.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <limits>
static bool old(uint32_t s) {uint32_t q; return MotionNumericDomain::scaledAcceleration(s,q);}
static bool candidate(uint32_t s){return s>=62 && s<1023999968UL;}
int main(){
  uint32_t lower=0,upper=0;
  for(uint32_t s=0;s<1000;s++) {assert(old(s)==candidate(s));if(old(s)&&!lower)lower=s;}
  // The old positive binary32 conversion, power-of-two product and positive
  // division are monotone. Locate first rejection on the high side.
  uint32_t lo=62,hi=INT32_MAX;assert(old(lo)&&!old(hi));
  while(hi-lo>1){uint32_t m=lo+(hi-lo)/2;if(old(m))lo=m;else hi=m;}
  upper=hi;assert(lower==62 && upper==1023999968UL);
  for(uint32_t s=upper-65536;s<upper+65536;s++)assert(old(s)==candidate(s));
  std::mt19937 rng(32061206);for(unsigned n=0;n<2000000;n++){uint32_t s=rng();assert(old(s)==candidate(s));}
  for(uint32_t s: {0u,61u,62u,upper-1,upper,uint32_t(INT32_MAX),UINT32_MAX}){
    uint32_t q=0;bool ok=MotionNumericDomain::scaledAcceleration(s,q);printf("%u: old=%d candidate=%d q=%u converted=%.0f\n",s,ok,candidate(s),q,float(s));
  }
  printf("lower=%u upperExclusive=%u; 1000 small, 131072 upper neighbors and 2000000 full-width sampled inputs PASS\n",lower,upper);
}
