"""Audit a foreground estimate of the joinable suffix on the real host queue.

Pass the firmware checkout. This test generates calls, including retirements,
in the existing host fixture. No timers run concurrently. No runtime change
and no claim of an interrupt bound or physical continuity. Compare three
constant-size witnesses to a backward scan of the still adjustable suffix.
The four-unit version is exact only for its stated discretization.
"""
from pathlib import Path
import subprocess
import sys
import tempfile


TEST = r'''
namespace SuffixTest {
// One unit is 1/128 s of nominal time at the prepared primary ceiling.
// Use strict comparisons. Equality is deliberately rounded down.
uint8_t units(uint32_t n,uint16_t v) {
    assert(v && v<=31250 && n);
    if (n>(v>>5)) return 4;
    if (n>uint16_t((v+(v>>1))>>6)) return 3;
    if (n>(v>>6)) return 2;
    return n>(v>>7);
}

struct Ages {
    uint8_t age[4];
    // Called only for a successful publication of ordinary host motion.
    // The timer never writes this state. Discard history at a zero join.
    void accept(uint32_t steps,uint16_t rate,bool joined,bool repeat) {
        if (!joined) clear();
        const uint8_t add=units(steps,rate);
        for (int i=3;i>=0;--i) {
            uint8_t d=1;
            if (i>=add) {
                d=age[i-add];
                if (d && !repeat) ++d;
                if (d>MoveQueue::capacity-2) d=0;
            }
            age[i]=d;
        }
    }
    void clear() { std::memset(age,0,sizeof age); }
    // Read the live depth last. During preparation only the timer retires.
    bool enough(const MoveQueue& q) const {
        return age[3] && age[3]+2<=q.count();
    }
};
static_assert(sizeof(Ages)==4,"foreground state changed");

// Single most recent slot which exceeds 1/32 s by itself.
struct Single {
    uint8_t age;
    void clear() { age=0; }
    void accept(uint32_t n,uint16_t v,bool joined,bool repeat) {
        if (!joined) clear();
        if (n>uint16_t(v>>5)) age=1;
        else if (age && !repeat && ++age>MoveQueue::capacity-2) clear();
    }
    bool enough(const MoveQueue& q) const { return age && age+2<=q.count(); }
};
static_assert(sizeof(Single)==1,"single changed");

// Keep a completed group and an open one. If every ceiling in a group
// is at most V, sum(n)/V is a lower estimate of sum(n/v). Record the
// age of its FIRST contributing slot, including pairs in the same slot.
struct Groups {
    uint8_t ready,open;
    uint16_t steps,limit;
    void clear() { open=ready=0; }
    void accept(uint32_t n,uint16_t v,bool joined,bool repeat) {
        if (!joined) clear();
        if (!repeat) {
            if (ready && ++ready>MoveQueue::capacity-2) ready=0;
            if (open && ++open>MoveQueue::capacity-2) open=0;
        }
        const uint16_t cutoff=v>>5;
        if (n>cutoff) {
            ready=1;
            open=0;
            return;
        }
        // Both addends are now <=976 at the current 31250 ceiling.
        if (!open) {
            open=1;
            steps=n;
            limit=cutoff;
        } else {
            steps+=uint16_t(n);
            limit=std::max(limit,cutoff);
            if (steps>limit) {
                ready=open;
                open=0;
            }
        }
    }
    bool enough(const MoveQueue& q) const { return ready && ready+2<=q.count(); }
};
static_assert(sizeof(Groups)==6,"group changed");

struct Stats {
    unsigned checks=0, repeats=0, resets=0, wraps=0, tasks=0, warmups=0, grids=0;
    unsigned protectedDrops=0, ready=0, exact=0, boundaries=0, single=0, grouped=0;
    unsigned groupedOnly=0, unitsOnly=0;
};

struct Replay {
    MoveQueue q{};
    Ages time{};
    Single single{};
    Groups grouped{};
    void clearHistory() { time.clear(); single.clear(); grouped.clear(); }
    Stats stats{};
    // Independent backwards scan for audit only. Exclude both protected
    // slots and walk back from the newest until the first discontinuity.
    bool scan() {
        int i=q.writeIndex();
        unsigned total=0;
        double seconds=0;
        bool later=false, one=false;
        for (int left=q.count();left>2;--left) {
            if (--i<0) i=MoveQueue::capacity-1;
            const PrintLine& m=q.slot(i);
            if ((m.flags&(FLAG_QUEUE_TASK|FLAG_WARMUP|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED)) ||
                !(m.joinFlags&FLAG_JOIN_HOST) || !m.isStepProfileReady() ||
                m.queueTaskId()!=QueueTask::None || m.isZMove() || !m.isXOrYMove() ||
                (later && !m.stepProfile.vEnd)) break;
            assert(!(m.flags&FLAG_REPEAT_DONE));
            const int copies=(m.flags&FLAG_REPEAT) ? 2 : 1;
            const int32_t n=m.stepsRemaining;
            const uint16_t v=m.stepProfile.vMax;
            assert(n>0 && v && n==m.delta[m.primaryAxis]);
            if (uint64_t(n)*32>v) one=true;
            total+=copies*std::min(uint64_t(4),(uint64_t(n)*128-1)/v);
            seconds+=double(n)*copies/v;
            if (!m.stepProfile.vStart) break;
            later=true;
        }
        assert(one==single.enough(q));
        assert(!one || (grouped.enough(q) && total>=4));
        if (total>=4 || grouped.enough(q)) assert(seconds>1./32.);
        if (seconds>1./32.+1e-12) ++stats.exact;
        if (one) ++stats.single;
        if (grouped.enough(q)) ++stats.grouped;
        if (total>=4 && !grouped.enough(q)) ++stats.unitsOnly;
        if (total<4 && grouped.enough(q)) ++stats.groupedOnly;
        return total>=4;
    }
    bool check() {
        const bool observed=time.enough(q);
        assert(interruptsEnabled && observed==scan());
        ++stats.checks;
        if (observed) ++stats.ready;
        return observed;
    }
    void reset() {
        q.clear();
        clearHistory();
        ++stats.resets;
        assert(!check());
    }
    void retire() {
        assert(q.count());
        const bool before=check();
        q.activateFront();
        q.retireFront();
        HAL::allowInterrupts();
        if (!check() && before) ++stats.protectedDrops;
    }
    void barrier(bool task) {
        assert(q.count()<MoveQueue::capacity);
        // Even fresh-looking payload left over from a move must be ignored.
        q.writeSlot().stepProfile.vMax=1;
        q.writeSlot().delta[X_AXIS]=10000;
        if (task) {
            q.publishTask(QueueTask::Pause);
            ++stats.tasks;
        } else {
            auto& m=q.writeSlot();
            m.flags=FLAG_WARMUP;
            m.setQueueTaskId(QueueTask::None);
            m.joinFlags=FLAG_JOIN_STEP_PROFILE_READY|FLAG_JOIN_END_FIXED|FLAG_JOIN_START_FIXED;
            assert(q.publish(true));
            ++stats.warmups;
        }
        clearHistory();
        assert(!check());
    }
    bool append(uint32_t n,uint16_t v,bool stop=false) {
        assert(q.count()<MoveQueue::capacity);
        PrintLine& m=q.writeSlot();
        m=PrintLine{};
        m.dir=17;
        m.stepsRemaining=m.delta[X_AXIS]=n;
        m.lookahead.distance=float(n)/160;
        m.lookahead.accelerationPrim=40000;
        m.fullSpeed=m.lookahead.speedX=float(v)/160;
        m.lookahead.invFullSpeed=1.f/m.fullSpeed;
        m.stepProfile.vMax=v;
        if (stop) m.fixStartAndEndSpeed();
        MotionPlanner::updateLookahead(q);
        m.joinFlags|=FLAG_JOIN_HOST;
        const bool joined=m.stepProfile.vStart!=0;
        const bool repeat=q.storeRepeat();
        if (repeat) {
            assert(joined);
            ++stats.repeats;
        } else {
            assert(q.publish(true));
            if (!q.writeIndex()) ++stats.wraps;
        }
        time.accept(n,v,joined,repeat);
        single.accept(n,v,joined,repeat);
        grouped.accept(n,v,joined,repeat);
        q.extendLookahead();
        if (q.count()>=4) {
            uint8_t index=q.writeIndex();
            MoveQueue::previousIndex(index);
            MoveQueue::previousIndex(index);
            if (q.slot(index).joinFlags&FLAG_JOIN_GRID) ++stats.grids;
        }
        check();
        return repeat;
    }
};

Replay* racing;
void retireBeforeLock() {
    racing->retire();
}

void test() {
    Replay r;
    for (unsigned v=1;v<=31250;++v) {
        for (unsigned k=1;k<=4;++k) {
            const unsigned cut=v*k/128;
            for (auto n : {std::max(1U,cut),cut+1,cut+2,2147483647U}) {
                assert(units(n,v)==std::min(uint64_t(4),(uint64_t(n)*128-1)/v));
                ++r.stats.boundaries;
            }
        }
    }
    for (unsigned start=0; start<MoveQueue::capacity; ++start) {
        r.reset();
        while (r.q.writeIndex()!=start) {
            r.barrier(true);
            r.retire();
        }
        r.append(512,1000);
        r.append(512,1000);
        assert(!r.check());
        r.append(16,1000);
        assert(!r.check());
        assert(r.append(16,1000));
        assert(r.q.count()==3 && r.check());
        // Retiring one predecessor revokes the contribution before either
        // pass executes. A rising stepsRemaining at the repeat cannot revive it.
        r.retire();
        assert(!r.check());
        r.retire();
        PrintLine* active=r.q.activateFront();
        assert(active->flags&FLAG_REPEAT);
        active->stepsRemaining=1;
        assert(!r.check());
        active->flags|=FLAG_REPEAT_DONE;
        active->stepsRemaining=active->delta[X_AXIS];
        assert(!r.check());
        r.append(8,1000);
        r.append(8,1000);
        assert(!r.check());
        r.append(16,1000);
        r.append(9,1000);
        assert(r.check());
        r.append(8,1000,true);
        assert(!r.check());
        r.barrier(true);
        r.append(8,1000);
        assert(!r.check());
        r.append(40,1000);
        assert(r.check());
        r.barrier(false);
        r.append(8,1000);
        assert(!r.check());
        while (r.q.count()<MoveQueue::capacity) r.append(1+r.q.count()%2,4000);
        assert(!r.check());
        while (r.q.count()) r.retire();
    }
    // Inject front retirement before the initial depth snapshot, before
    // fixing the two endpoints, and before committing the repeat. With
    // depth three, each must prevent keeping both copies in a single slot.
    racing=&r;
    onInterrupt=retireBeforeLock;
    for (unsigned trigger=1;trigger<=3;++trigger) {
        r.reset();
        r.append(512,1000);
        r.append(512,1000);
        r.append(16,1000);
        interruptBeforeLock=trigger;
        assert(!r.append(16,1000));
        assert(interruptBeforeLock==0 && r.q.count()==3 && !r.check());
        assert(!r.grouped.enough(r.q) && !r.single.enough(r.q));
    }
    onInterrupt=nullptr;
    // 32 nominal 1 ms moves. No individual contribution reaches 1/128 s.
    r.reset();
    r.append(110,1000);
    r.append(110,1000);
    for (unsigned i=1;i<=32;++i) {
        r.append(8,8000);
        assert(!r.check() && !r.single.enough(r.q));
        assert(r.grouped.enough(r.q)==(i==32));
    }
    assert(r.q.count()==18);
    r.retire();
    assert(!r.grouped.enough(r.q));
    r.reset();
    // A group of many small moves must also expire after long runs
    // with an almost full queue. Every publication is a new physical
    // slot (alternating steps), every old token eventually ages out.
    r.append(512,1000);
    r.append(512,1000);
    r.append(40,1000);
    for (int i=1;i<=1024;++i) {
        if (r.q.count()==MoveQueue::capacity) r.retire();
        r.append(1+(i%2),8000);
        assert(r.check()==(i<=MoveQueue::capacity-3));
        assert(r.grouped.enough(r.q)==(i<=MoveQueue::capacity-3));
    }
    r.reset();
    unsigned state=123789;
    const auto next=[&](){ state=state*1664525U+1013904223U; return state>>8; };
    for (int i=0;i<100000;++i) {
        if (r.q.count()==MoveQueue::capacity || (r.q.count() && next()%100<33)) {
            r.retire();
            continue;
        }
        const unsigned op=next()%100;
        if (!op) r.reset();
        else if (op<9) r.barrier(op%2);
        else if (op<28) r.append(16,1000);
        else r.append(1+next()%128,100+next()%5500,op<38);
    }
    const Stats& s=r.stats;
    assert(s.wraps && s.protectedDrops && s.grids && s.repeats && s.unitsOnly && s.groupedOnly);
    std::printf("nominal %u single %u units %u grouped %u unitsOnly %u groupedOnly %u\n",
        s.exact,s.single,s.ready,s.grouped,s.unitsOnly,s.groupedOnly);
    std::printf("checks %u protectedDrops %u repeats %u "
        "wraps %u grids %u resets %u tasks %u warmups %u boundaries %u\n",
        s.checks,s.protectedDrops,s.repeats,
        s.wraps,s.grids,s.resets,s.tasks,s.warmups,s.boundaries);
}
}
'''


def run(root):
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for directory in ('Repetier','research'):
            (tmp/directory).symlink_to(root/directory)
        tests=tmp/'tests'
        tests.mkdir()
        for src in (root/'tests').iterdir():
            dst=tests/src.name
            if src.name=='pause-sense-offset.cpp':
                s=src.read_text()
                key='int main(int argc, char** argv) {'
                assert s.count(key)==1
                s=s.replace(key,TEST+'\n'+key)
                key='        Printer::printJob.admitPrintMotion();\n'
                assert s.count(key)==1
                dst.write_text(s.replace(key,key+'    if (!std::strcmp(argv[1],"suffix")) { SuffixTest::test(); return 0; }\n'))
            elif src.name=='pause-sense-offset.py':
                s=src.read_text()
                i=s.index('        for scenario in (')
                j=s.index('if __name__',i)
                dst.write_text(s[:i]+'''        subprocess.run([str(executable),"suffix"],check=True,cwd=build)
''' + s[j:])
            else:
                dst.symlink_to(src)
        subprocess.run([sys.executable,'-B',tests/'pause-sense-offset.py'],check=True,cwd=tmp)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
