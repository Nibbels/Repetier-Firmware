#!/usr/bin/env python3
"""Check the independent warm-profile fixture against actual source codec.

This is an isolated source/byte-oracle check, not an actual linked AVR run.
"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/task0032'))
from mesh_profile_seed import DIMS, ProfileSeed, off_seed, measured_seed

CPP=r'''#include "BedMeshProfileStore.h"
#include "ZOffset.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace BedMeshProfile;
struct IO {
    std::vector<uint8_t> mem;
    unsigned writes=0, reads=0;
    IO(const char* path):mem(32768) {
        auto f=fopen(path,"rb");assert(f);assert(fread(mem.data(),1,mem.size(),f)==mem.size());assert(fgetc(f)==EOF);fclose(f);
    }
    bool read(uint16_t a,uint8_t* b,uint8_t n) {++reads;assert(a+n<=mem.size());memcpy(b,mem.data()+a,n);return true;}
    bool writePage(uint16_t a,const uint8_t* b,uint8_t n) {++writes;assert(a%64==0&&n==18);assert(a+n<=mem.size());memcpy(mem.data()+a,b,n);return true;}
};
struct Sink {
    Header h{};std::vector<uint16_t> words;
    bool begin(const Header& x){h=x;return true;}
    bool word(uint16_t i,uint16_t v){assert(i==words.size());words.push_back(v);return true;}
    bool finish(){return true;}
};
int main(int argc,char** argv){
    assert(argc==8);
    int slot=atoi(argv[1]),delta=atoi(argv[2]),sense=atoi(argv[3]);float scale=strtof(argv[4],nullptr);
    IO io(argv[5]);Store<IO> store(io);Sink sink;Verified before{},after{};uint8_t selected=255;
    assert(store.readSelector(selected)==Result::Ok&&selected==slot);
    assert(store.load(slot,sink,before)==Result::Ok);
    ZOffset offset;assert(offset.setPersistentOffset(before.header.offset,sense,scale));
    int32_t initial=offset.effectiveSteps();Offset next{};int16_t newSense=0;
    offset.prepareBedButton(delta,ZOffset::maxManualMicrometers,next,newSense);
    assert(store.saveOffset(before,next,after));assert(io.writes==unsigned(next.manualMicrometers!=before.header.offset.manualMicrometers));
    assert(offset.setPersistentOffset(after.header.offset,newSense,scale));
    IO expected(argv[6]);assert(io.mem==expected.mem);
    auto f=fopen(argv[7],"wb");assert(f);
    uint32_t crc=after.payloadCrc;int32_t final=offset.effectiveSteps(),manual=offset.manualMicrometers(),reference=after.header.offset.referenceFine;
    fwrite(&crc,4,1,f);fwrite(&initial,4,1,f);fwrite(&reference,4,1,f);fwrite(&manual,4,1,f);fwrite(&newSense,2,1,f);fwrite(&final,4,1,f);fclose(f);
}
'''

def main():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);(p/'check.cpp').write_text(CPP)
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                        '-I',ROOT/'Repetier',p/'check.cpp','-o',p/'check'],check=True)
        for seed in (off_seed(),measured_seed(5),measured_seed(-5),
                     ProfileSeed(slot=2,xs=(-4,17,33),ys=(3,21),depths=(0,19,37,5,21,33),
                         reference=16000,manual=15,sense=2,delta=-5)):
            (p/'before.bin').write_bytes(seed.image());(p/'after.bin').write_bytes(seed.image(True))
            for scale in (1280,2560,8000,1600,65535):
                subprocess.run([p/'check',str(seed.slot),str(seed.delta),str(seed.sense),str(scale),
                                p/'before.bin',p/'after.bin',p/'result.bin'],check=True)
                expected=struct.pack('<I',seed.payload_crc)+seed.offset_bytes(scale)[-4:]+seed.offset_bytes(scale,True)
                assert (p/'result.bin').read_bytes()==expected,(seed.slot,seed.delta,scale)
            for b in DIMS:
                assert len(seed.mesh_bytes(b,(80,100,1280)))==2*DIMS[b][0]*DIMS[b][1]+11
            print('PASS',seed.slot,seed.delta,'before manual/sense',seed.manual,seed.sense,
                  'after',seed.next_manual,seed.next_sense,'persistent header change',seed.header()!=seed.header(True))
    print('20 actual-source codec/saveOffset/ZOffset comparisons PASS; 16 RAM layout cases')

if __name__=='__main__':main()
