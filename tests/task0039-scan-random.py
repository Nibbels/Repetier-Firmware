#!/usr/bin/env python3
"""Exhaustive scan-specific clock-bit mapping, coverage and bounded ranges."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <cmath>
#include <limits>
#include "ScanRandom.h"

int main() {
    // Independent bit-by-bit reference, including high-word folding.
    const uint16_t highWords[] = {0, 1, 0x5555, 0xaaaa, 0xffff, 0x1234};
    for (uint16_t hi : highWords) {
        unsigned counts[6][6] = {};
        bool seen[256][256] = {};
        for (uint32_t lo = 0; lo < 65536; ++lo) {
            const uint32_t time = (uint32_t(hi) << 16) | lo;
            const auto sample = ScanPointSpread::fromMillis(time);
            unsigned x = 0, y = 0;
            for (unsigned i = 0; i < 8; ++i) {
                x |= (((time >> (2*i)) ^ (time >> (2*i+16))) & 1u) << i;
                y |= (((time >> (2*i+1)) ^ (time >> (2*i+17))) & 1u) << i;
            }
            assert(sample.x == x && sample.y == y);
            assert(!seen[x][y]);
            seen[x][y] = true;
            const int a = ScanPointSpread::inRange(sample.x, -3, 3);
            const int b = ScanPointSpread::inRange(sample.y, -3, 3);
            assert(a >= -3 && a < 3 && b >= -3 && b < 3);
            ++counts[a+3][b+3];
        }
        // Every one of the 36 pairs is reachable and each axis bin has
        // either 42 or 43 of the 256 possible byte inputs.
        for (auto& row : counts)
            for (unsigned n : row)
                assert(n >= 42u*42u && n <= 43u*43u);
    }
    // Every possible mesh maxIndex byte, both historical minimums,
    // and all source samples. Empty ranges retain the old first value.
    for (int first : {1, 2}) {
        for (int end = 0; end < 256; ++end) {
            unsigned counts[256] = {};
            for (unsigned b = 0; b < 256; ++b) {
                int value = ScanPointSpread::inRange(b, first, end);
                if (end <= first) assert(value == first);
                else {
                    assert(value >= first && value < end);
                    assert(value == first + int((b * (end-first)) / 256));
                    ++counts[value];
                }
            }
            for (int v = first; v < end; ++v) {
                const unsigned span = end-first;
                assert(counts[v] >= 256/span && counts[v] <= (256+span-1)/span);
            }
        }
    }
    // Representative fixed print/scan cadences: illustrate coverage over
    // many starts, not a guarantee of stochastic independence or uniqueness.
    for (uint32_t interval : {60000u, 120000u, 300000u, 600000u, 1800000u, 3600000u}) {
        bool pairs[6][6] = {};
        for (uint32_t n = 0; n < 1000; ++n) {
            auto s = ScanPointSpread::fromMillis(n*interval);
            pairs[ScanPointSpread::inRange(s.x, -3, 3)+3][ScanPointSpread::inRange(s.y, -3, 3)+3] = true;
        }
        for (auto& row : pairs)
            for (bool used : row)
                assert(used);
    }
    // Actual coordinate headers, nonuniform spacing, padded edges,
    // small grids, invalid headers and oversized gaps.
    const int16_t regular[] = {0,0,20,40,60,80,100};
    const int16_t irregular[] = {0,0,15,28,63,97,100};
    const int16_t sparse[] = {0,0,20,70,100};
    const int16_t one[] = {0,0,50,100};
    const int16_t invalid[] = {0,0,20,20,100};
    for (const auto* grid : {regular, irregular, sparse, one, invalid}) {
        const uint8_t last = grid==regular || grid==irregular ? 6 : grid==one ? 3 : 4;
        for (unsigned anchor=0; anchor<=last+1u; ++anchor) {
            bool positions[101] = {};
            unsigned anchorCounts[256]={};
            int min=101, max=-1;
            for (unsigned b=0;b<256;++b) {
                auto p=ScanPointSpread::nearSupport(b,anchor,last,1,99,[&](uint8_t i){return grid[i];});
                if(grid==invalid){assert(!p.valid);continue;}
                assert(p.valid && p.anchor>=2 && p.anchor<last);
                ++anchorCounts[p.anchor];
                if (!anchor) {
                    // Zero selects an admissible anchor over the whole bed;
                    // a subsequent probe uses a fixed anchor's bounded neighborhood.
                    assert(p.anchor == 2 + b*(last-2)/256);
                    const auto fixed=ScanPointSpread::nearSupport(b,p.anchor,last,1,99,[&](uint8_t i){return grid[i];});
                    assert(fixed.valid && fixed.position==p.position);
                }
                assert(p.position>=grid[2] && p.position<=grid[last-1]);
                bool near=false;
                for(unsigned i=2;i<last;++i)
                    if(p.position>=grid[i]-2 && p.position<=grid[i]+2) near=true;
                assert(near);
                positions[p.position]=true;
                if(p.position<min)min=p.position;
                if(p.position>max)max=p.position;
            }
            if(grid==invalid)continue;
            if (anchor) assert(max-min<=40);
            else for (unsigned i=2;i<last;++i) {
                const unsigned span=last-2;
                assert(anchorCounts[i]>=256/span && anchorCounts[i]<=(256+span-1)/span);
            }
            if(grid==regular && anchor==3) {
                unsigned n=0;
                for(bool used:positions)n+=used;
                assert(n==10 && min==38 && max==62);
            }
            if(grid==one)assert(min==50 && max==50);
            if(grid==sparse && anchor)assert(max-min<=4);
        }
    }
    // Format 10 contains only measured points. The end support becomes
    // admissible when the current mechanical limits allow it.
    auto changedLength=ScanPointSpread::nearSupport(255,6,6,1,199,[&](uint8_t i){return regular[i];});
    assert(changedLength.valid && changedLength.anchor==6 && changedLength.position==100);
    auto none=ScanPointSpread::nearSupport(0,2,6,101,110,[&](uint8_t i){return regular[i];});
    assert(!none.valid);
    // Float-to-int narrowing must remain defined across valid retrofit
    // lengths, including the signed header limit and the EEPROM maximum.
    for (int margin : {1,5,30}) {
        for (float length : {0.0f,0.5f,1.0f,29.9f,30.0f,245.9f,
                             32766.0f,32767.0f,32768.0f,32799.0f,
                             65536.0f,2147483520.0f}) {
            const double upper=double(length)-margin;
            const int expected=upper<0 ? -1 : upper>=32767 ? 32767 : int(upper);
            assert(ScanPointSpread::safeUpperMm(length,margin)==expected);
        }
    }
    assert(ScanPointSpread::safeUpperMm(-1.0f,1)==-1);
    assert(ScanPointSpread::safeUpperMm(std::numeric_limits<float>::quiet_NaN(),1)==-1);
    assert(ScanPointSpread::safeUpperMm(std::numeric_limits<float>::infinity(),1)==-1);
    assert(ScanPointSpread::safeUpperMm(100.0f,-1)==-1);
    const int16_t highGrid[]={0,0,32740,32760,32767};
    for (unsigned b=0;b<256;++b) {
        auto p=ScanPointSpread::nearSupport(b,2,4,1,
            ScanPointSpread::safeUpperMm(65536.0f,5),
            [&](uint8_t i){return highGrid[i];});
        assert(p.valid && p.anchor==2 && p.position>=32740 && p.position<=32762);
    }

    // Exhaust the *actual* two-axis neighborhood mapping for regular and
    // irregular grids, not merely the former six-bin jitter mapping.
    for (const auto* grid : {regular,irregular,sparse,one}) {
        const uint8_t end=grid==regular || grid==irregular ? 6 : grid==one ? 3 : 4;
        for (uint8_t anchor=2;anchor<end;++anchor) {
            unsigned axisCounts[101]={};
            unsigned pairs[101][101]={};
            auto at=[&](uint8_t i){return grid[i];};
            for(unsigned b=0;b<256;++b)
                ++axisCounts[ScanPointSpread::nearSupport(b,anchor,end,1,99,at).position];
            unsigned distinct=0;
            for(unsigned n:axisCounts) distinct+=n!=0;
            assert(distinct>=1 && distinct<=10);
            for(unsigned n:axisCounts)
                if(n) assert(n>=256/distinct && n<=(256+distinct-1)/distinct);
            for(uint32_t ms=0;ms<65536;++ms) {
                auto sample=ScanPointSpread::fromMillis(ms);
                const auto x=ScanPointSpread::nearSupport(sample.x,anchor,end,1,99,at);
                const auto y=ScanPointSpread::nearSupport(sample.y,anchor,end,1,99,at);
                assert(x.valid && y.valid);
                ++pairs[x.position][y.position];
            }
            unsigned covered=0;
            for(unsigned x=0;x<=100;++x)
                for(unsigned y=0;y<=100;++y) {
                    assert(pairs[x][y]==axisCounts[x]*axisCounts[y]);
                    covered+=pairs[x][y]!=0;
                }
            assert(covered==distinct*distinct);
        }
    }
    // Exact rollover behavior is deterministic, not a random guarantee.
    auto last = ScanPointSpread::fromMillis(UINT32_MAX);
    auto zero = ScanPointSpread::fromMillis(0);
    assert(last.x == zero.x && last.y == zero.y);
    std::puts("Scan point spreading: 393216 clock samples, all 36 pairs, all mesh ranges PASS");
}
"""

with TemporaryDirectory(prefix="rfx-scan-spread-") as directory:
    src = Path(directory) / "test.cpp"
    exe = Path(directory) / "test"
    src.write_text(PROGRAM)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Repetier"),
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
