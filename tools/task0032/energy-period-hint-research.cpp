// Research only: exact reuse of a previous period, never an operating limit.
// Zero means reject the fast path and use the exact full division.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <random>
static uint16_t hintedEnergyPeriod(uint16_t d,uint32_t hint) {
 if(d<8192 || !hint || hint>4096) return 0;
 const int32_t delta=int32_t(uint32_t(uint16_t(hint))*d)-32000000L;
 if(delta< -65536L || delta>65535L)return 0;
 uint16_t r=uint16_t(delta<0 ? -1-delta : delta);
 uint8_t correction=0;
 if(d<16384){const uint16_t four=uint16_t(d<<2);if(r>=four){r-=four;correction=4;}}
 if(d<32768){const uint16_t two=uint16_t(d<<1);if(r>=two){r-=two;correction+=2;}}
 if(r>=d)++correction;
 return uint16_t(delta<0 ? hint+correction+1 : hint-correction);
}
int main(){uint64_t cases=0,accepted=0;for(uint32_t d=8192;d<=65535;++d){uint32_t expected=(32000000u+d-1)/d;for(uint32_t q=1;q<=4096;++q){auto got=hintedEnergyPeriod(d,q);assert(!got || got==expected);++cases;accepted+=bool(got);}}
 for(uint32_t d=0;d<8192;++d)for(uint32_t q:{0u,1u,4096u,4097u,0xffffffffu})assert(!hintedEnergyPeriod(d,q));
 printf("%llu exhaustive fast-path pairs, %llu accepted, no mismatch\n",(unsigned long long)cases,(unsigned long long)accepted);
 for(uint32_t accel:{62u,1000u,10000u,50000u,100000u,228570u,512000u,1500000u}){
  uint64_t counts[5]={},hits[5]={};uint32_t prev=0;
  for(uint32_t e=0;e<31250u*31250u;){uint32_t ne=e+2*accel;if(ne>31250u*31250u)ne=31250u*31250u;uint32_t d=uint32_t(sqrt(double(e)))+uint32_t(sqrt(double(ne)));auto q=(32000000u+d-1)/d;
   int bucket=d<8192?0:d<16384?1:d<32768?2:d<49152?3:4;counts[bucket]++;hits[bucket]+=bool(hintedEnergyPeriod(d,prev));prev=q;e=ne;}
  printf("accel %u: ",accel);for(int i=0;i<5;++i)printf("%llu/%llu ",(unsigned long long)hits[i],(unsigned long long)counts[i]);puts("");
 }
}
