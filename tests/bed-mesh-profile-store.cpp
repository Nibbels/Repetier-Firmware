#include "BedMeshProfileStore.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <vector>

using namespace BedMeshProfile;

struct PowerCut {};

struct Device {
    std::array<uint8_t, 32768> bytes;
    unsigned writes = 0;
    int failRead = -1, failWrite = -1;
    bool writeProtected = false;
    int cutPage = -1;
    int cutByte = -1;
    uint32_t randomMask = 0;
    Device() { bytes.fill(0xff); }
    bool read(uint16_t address, uint8_t* data, uint8_t n) {
        assert(n && n <= pageSize && unsigned(address) + n <= bytes.size());
        if (failRead >= int(address) && failRead < int(address) + n) return false;
        memcpy(data, bytes.data() + address, n);
        return true;
    }
    bool writePage(uint16_t address, const uint8_t* data, uint8_t n) {
        assert(n && n <= pageSize && address % pageSize + n <= pageSize
            && unsigned(address) + n <= bytes.size());
        const unsigned page = writes++;
        if (failWrite >= int(address) && failWrite < int(address) + n) return false;
        if (writeProtected) return true;
        if (int(page) == cutPage) {
            for (uint8_t i = 0; i < n; ++i) {
                if (cutByte >= 0) {
                    if (i < cutByte) bytes[address + i] = data[i];
                } else {
                    // Simulate non-prefix partial programming and arbitrary
                    // corruption in more than one byte of this same page.
                    randomMask = randomMask * 1664525UL + 1013904223UL;
                    switch (randomMask >> 30) {
                    case 0: break;
                    case 1: bytes[address+i] = data[i]; break;
                    case 2: bytes[address+i] ^= uint8_t(randomMask >> 8); break;
                    case 3: bytes[address+i] = uint8_t(randomMask >> 16); break;
                    }
                }
            }
            throw PowerCut{};
        }
        memcpy(bytes.data() + address, data, n);
        return true;
    }
};

struct Grid {
    uint8_t x = 0, y = 0;
    std::vector<uint16_t> words;
    bool begin(const Header& h) {
        if (h.x > 12 || h.y > 12) return false;
        x = h.x; y = h.y;
        words.assign(payloadSize(x, y) / 2, 0);
        return true;
    }
    bool word(uint16_t index, uint16_t value) {
        assert(index < words.size());
        words[index] = value;
        return true;
    }
    uint16_t word(uint16_t index) const { return words.at(index); }
    bool finish() const {
        if (!x || !y) return !x && !y && words.empty();
        for (unsigned i = 1; i < x; ++i)
            if (int16_t(words[i]) <= int16_t(words[i-1])) return false;
        for (unsigned i = 1; i < y; ++i)
            if (int16_t(words[x+i]) <= int16_t(words[x+i-1])) return false;
        bool top = false;
        for (unsigned i = x+y; i < words.size(); ++i) top |= !words[i];
        return top;
    }
};
static Grid grid(uint8_t x, uint8_t y, uint16_t salt) {
    Grid g;
    Header h{1,x,y,{0,0}};
    assert(g.begin(h));
    for (unsigned i = 0; i < x; ++i) g.words[i] = uint16_t(20*i);
    for (unsigned i = 0; i < y; ++i) g.words[x+i] = uint16_t(20*i);
    for (unsigned i = x+y+1; i < g.words.size(); ++i)
        g.words[i] = uint16_t((i*97+salt)%65535);
    assert(g.finish());
    return g;
}
static bool same(const Header& a, const Header& b) {
    return a.slot==b.slot && a.x==b.x && a.y==b.y
        && a.offset.referenceFine==b.offset.referenceFine
        && a.offset.manualMicrometers==b.offset.manualMicrometers;
}
static bool matches(const Verified& p, const Grid& g, const Header& h, const Grid& expected) {
    return same(p.header,h) && g.words==expected.words;
}

int main() {
    Device device;
    Store<Device> store(device);
    Verified p{}, q{};
    uint8_t selected = 99;
    assert(store.readSelector(selected)==Result::Empty && selected==99);
    assert(store.select(0) && store.readSelector(selected)==Result::Ok && !selected);
    Header flat{0,0,0,{0,-50}};
    Grid empty;
    assert(store.save(flat, empty, p) && store.load(0,empty,q)==Result::Ok);
    assert(same(p.header,q.header) && q.payloadCrc==crcStart);
    assert(!store.select(10) && !store.invalidate(10));
    assert(store.load(1,empty,q)==Result::Empty);

    Header old{1,9,10,{-32100,5}}, next{1,12,11,{-50400,-25}};
    auto a = grid(old.x,old.y,1);
    auto b = grid(next.x,next.y,200);
    assert(store.save(old,a,p) && store.select(1));
    Grid read;
    assert(store.load(1,read,q)==Result::Ok && matches(q,read,old,a));
    assert(store.readSelector(selected)==Result::Ok && selected==1);
    const auto baseline=device.bytes;

    // Header-only edit and normalization: exactly one physical write each,
    // unchanged payload and no quantization at the persistence boundary.
    const unsigned before=device.writes;
    Offset folded=old.offset;
    assert(folded.normalize());
    assert(store.saveOffset(p,folded,q) && device.writes==before+1);
    const auto address=slotAddress(1);
    assert(!memcmp(device.bytes.data()+address+pageSize,
                   baseline.data()+address+pageSize,payloadCapacity));
    assert(store.saveOffset(q,folded,p) && device.writes==before+1);
    assert(store.load(1,read,q)==Result::Ok && q.header.offset.referenceFine==-31460
        && q.header.offset.manualMicrometers==0 && read.words==a.words);

    // Every prefix cut and deterministic multi-byte torn-page sample across
    // revocation, every payload page and final publication. On reboot either
    // the complete old/new profile survives or no calibration is admitted.
    device.bytes=baseline; device.writes=0;
    assert(store.save(next,b,q));
    const unsigned savePages=device.writes;
    assert(savePages>3);
    unsigned cuts=0;
    for (unsigned page=0; page<savePages; ++page) {
        for (int i=0; i<=64+96; ++i) {
            Device fault;
            fault.bytes=baseline; fault.cutPage=page;
            fault.cutByte=i<=64?i:-1; fault.randomMask=uint32_t(i+1)*7919+page;
            Store<Device> writer(fault);
            try { (void)writer.save(next,b,p); assert(false); }
            catch (const PowerCut&) {}
            Verified recovered{};
            Grid scratch;
            const Result state=writer.load(1,scratch,recovered);
            if (state==Result::Ok)
                assert(matches(recovered,scratch,old,a) || matches(recovered,scratch,next,b));
            else assert(state==Result::Empty || state==Result::Invalid);
            assert(writer.readSelector(selected)==Result::Ok && selected==1);
            // Other profiles and the legacy lower half are untouched.
            assert(!memcmp(fault.bytes.data(),baseline.data(),slotAddress(1)));
            assert(!memcmp(fault.bytes.data()+slotAddress(2),baseline.data()+slotAddress(2),
                           fault.bytes.size()-slotAddress(2)));
            ++cuts;
        }
    }
    // A torn header-only update cannot change any payload byte.
    for (int i=0; i<=64+96; ++i) {
        Device fault; fault.bytes=baseline; fault.cutPage=0;
        fault.cutByte=i<=64?i:-1; fault.randomMask=uint32_t(i+1)*997;
        Store<Device> writer(fault);
        assert(writer.load(1,read,p)==Result::Ok);
        try { (void)writer.saveOffset(p,folded,q); assert(false); }
        catch (const PowerCut&) {}
        const Result state=writer.load(1,read,q);
        if (state==Result::Ok) {
            Header expected=old; expected.offset=folded;
            assert(matches(q,read,old,a)||matches(q,read,expected,a));
        } else assert(state==Result::Invalid||state==Result::Empty);
        assert(!memcmp(fault.bytes.data()+address+pageSize,
                       baseline.data()+address+pageSize,payloadCapacity));
        ++cuts;
    }
    // Cross-slot copy followed by a separately checked selector. The source
    // can never be affected by destination programming or selector tears.
    device.bytes=baseline; device.writes=0;
    Header copy=old; copy.slot=2; copy.offset=folded;
    assert(store.save(copy,a,p));
    const auto copied=device.bytes;
    for (int i=0; i<=64+96; ++i) {
        Device fault; fault.bytes=copied; fault.cutPage=0;
        fault.cutByte=i<=64?i:-1; fault.randomMask=uint32_t(i+1)*104729;
        Store<Device> writer(fault);
        try { (void)writer.select(2); assert(false); }
        catch (const PowerCut&) {}
        const auto state=writer.readSelector(selected);
        if (state==Result::Ok) assert(selected==1||selected==2);
        else assert(state==Result::Invalid||state==Result::Empty);
        assert(writer.load(1,read,q)==Result::Ok && matches(q,read,old,a));
        assert(writer.load(2,read,q)==Result::Ok && matches(q,read,copy,a));
        ++cuts;
    }
    device.bytes=baseline; device.writeProtected=true;
    assert(!store.save(next,b,q)); // invalidation readback fails before payload
    assert(!store.select(2));
    assert(store.load(1,read,q)==Result::Ok && matches(q,read,old,a));
    assert(!store.saveOffset(q,folded,p));
    device.writeProtected=false;
    device.failRead=address+pageSize+50;
    assert(store.load(1,read,q)==Result::TransportFault);
    device.failRead=-1;
    device.failWrite=address+pageSize+50;
    assert(!store.save(next,b,q));
    assert(store.load(1,read,q)==Result::Empty);
    device.failWrite=-1;

    // Corruption long after a successful write is detected on every load;
    // a CRC-valid but semantically invalid grid is also rejected by the sink.
    device.bytes=baseline;
    device.bytes[address+pageSize+23]^=1;
    assert(store.load(1,read,q)==Result::Invalid);
    device.bytes=baseline;
    Grid bad=a; bad.words[0]=bad.words[1];
    assert(store.save(old,bad,p)); // storage codec doesn't own coordinates
    assert(store.load(1,read,q)==Result::Invalid);
    std::printf("%u interrupted page/header/selector programs; readback, CRC and slot isolation passed\n", cuts);
}
