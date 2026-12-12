#include "window.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <deque>
#include <random>
#include <vector>
#ifdef NDEBUG
#error Run the study with assertions
#endif

using namespace study;
using Ring = std::deque<Move>;

// Independent integer path test. No production cap, root, or reach functions.
static bool legal(const Move& m, int64_t left, int64_t right) {
    const int64_t delta = right*right-left*left;
    const int64_t room = int64_t(2)*m.steps*m.acceleration;
    return left <= m.peak && right <= m.peak && left <= m.junction &&
           -room <= delta && delta <= room;
}

static void verify(const Ring& r, const Window& w, uint16_t entrance) {
    assert(r.size()==w.size() && w.rate(0)==entrance && w.rate(w.size())==0);
    for (unsigned i=0; i<r.size(); ++i) {
        const auto& m=w.move(i);
        assert(m.steps==r[i].steps && m.acceleration==r[i].acceleration &&
               m.peak==r[i].peak && m.junction==r[i].junction);
        assert(legal(r[i],w.rate(i),w.rate(i+1)));
    }
}

// Enumerate *all* feasible short paths, including zero and deliberately
// suboptimal joins. Compare each coordinate maximum to the feasible result.
static void enumerate(const Ring& r, unsigned i, std::vector<int>& path,
                      std::vector<int>& best) {
    if (i==r.size()) {
        for (unsigned k=0; k<=i; ++k) best[k]=std::max(best[k],path[k]);
        return;
    }
    const int top=(i+1==r.size()) ? 0 : r[i].peak;
    for (int end=0; end<=top; ++end) {
        if (!legal(r[i],path[i],end)) continue;
        path[i+1]=end;
        enumerate(r,i+1,path,best);
    }
}

static void small() {
    // All 6^5 chains drawn from this alphabet. Enumerate at every append.
    const Move choices[]={{1,1,7,7},{2,2,7,7},{3,5,7,7},{1,6,3,7},
                          {3,3,6,2},{2,4,7,0}};
    Ladder ladder;
    for (int seed=0; seed<7776; ++seed) {
        int x=seed;
        Ring r;
        Window w;
        for (int i=0;i<5;++i,x/=6) {
            r.push_back(choices[x%6]);
            Work cost;
            assert(w.append(r.back(),cost,true,&ladder));
            verify(r,w,0);
            std::vector<int> path(i+2), best(i+2,-1);
            enumerate(r,0,path,best);
            for (int k=0;k<=i+1;++k) assert(w.rate(k)==best[k]);
        }
    }
}

struct Sample {
    uint32_t visits=0, roots=0, worst=0;
    void add(Work w) {
        visits+=w.visits;
        roots+=w.roots;
        worst=std::max(worst,uint32_t(w.visits));
        assert(w.visits<=2*(capacity-1) && w.roots<=w.visits);
    }
};

static void stream(int kind, const char* name) {
    std::mt19937 rnd(440012);
    Window full, fast, memo;
    Ladder ladder;
    Ring ring;
    uint16_t entrance=0;
    Sample all, cut, cached;
    auto remove=[&](){
        entrance=fast.rate(1);
        assert(full.consume() && fast.consume() && memo.consume());
        ring.pop_front();
        verify(ring,fast,entrance);
    };
    for (unsigned k=0;k<4096;++k) {
        if (ring.size()==capacity) remove();
        if (kind==4) {
            unsigned pop=rnd()%5==0 ? rnd()%7 : 0;
            while (pop-- && !ring.empty()) remove();
        }
        Move m{16,152380,15238,15238};
        if (kind==1) m.steps=192;
        if (kind==2 && k%8==0) m.junction=1000;
        if (kind==3) m.steps=1;
        if (kind==4) {
            m.steps=1+rnd()%500;
            m.acceleration=1+rnd()%400000;
            m.peak=1+rnd()%31250;
            m.junction=rnd()%17 ? rnd()%31251 : 0;
        }
        if (kind==5) {
            m.steps=k%3 ? 0x7fffffffUL : 1;
            m.acceleration=k%2 ? 1023999999UL : 1;
            m.peak=m.junction=31250;
        }
        if (kind==6) m.steps=15+(k%2);
        ring.push_back(m);
        Work a,b,c;
        assert(full.append(m,a,false) && fast.append(m,b));
        assert(memo.append(m,c,true,&ladder));
        verify(ring,full,entrance);
        verify(ring,fast,entrance);
        for (unsigned i=0;i<=ring.size();++i) {
            assert(full.rate(i)==fast.rate(i));
            assert(full.rate(i)==memo.rate(i));
        }
        assert(b.visits<=a.visits && b.roots<=a.roots);
        assert(c.visits==b.visits && c.roots<=b.roots);
        all.add(a);cut.add(b);cached.add(c);
    }
    while (!ring.empty()) remove();
    assert(!fast.consume());
    std::printf("%-13s %u/%u visits, %u/%u/%u roots, %u/%u worst visits\n",
                name,all.visits,cut.visits,all.roots,cut.roots,cached.roots,all.worst,cut.worst);
}

int main() {
    for (uint32_t r=0;r<=maxRate;++r) {
        assert(root(r*r)==r);
        if (r) assert(root(r*r-1)==r-1);
        assert(root((r+1)*(r+1)-1)==r);
    }
    Window w;
    Work scratch;
    for (auto m : {Move{0,1,1,1},Move{1,0,1,1},Move{1,1,0,1},Move{1,1,31251,1},
                   Move{1,1,1,31251},Move{1,1024000000UL,1,1},Move{0x80000000UL,1,1,1}})
        assert(!w.append(m,scratch));
    assert(w.size()==0);
    for (int i=0;i<capacity;++i) assert(w.append({1,1,4,4},scratch));
    assert(!w.append({1,1,4,4},scratch) && w.size()==capacity);
    small();
    stream(0,"X16");
    stream(1,"X192");
    stream(2,"X16 cap/8");
    stream(3,"X1");
    stream(4,"mixed");
    stream(5,"extremes");
    stream(6,"X15/16");
    std::puts("PASS 7776 small chains, 38880 prefixes, 28672 streamed appends");
}
