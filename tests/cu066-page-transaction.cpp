// Test-only adapter for the independent Python/zlib oracle.
#include "EventLogPage.h"
#include <new>
#include <type_traits>
using namespace EventLogPage;
static_assert(!std::is_copy_constructible<Transaction>::value &&
              !std::is_move_constructible<Transaction>::value &&
              !std::is_copy_assignable<Transaction>::value, "lease owner must not move/copy");
static Transaction txn;
extern "C" {
// Simulated power loss only: caller has discarded the mock operation.
void reset_txn() { txn.~Transaction(); new (&txn) Transaction; }
int append(uint32_t seq, const uint8_t (*p)[payloadBytes]) { return p && txn.append(seq, *p); }
int read_page(uint8_t slot, uint8_t length) { return txn.readPage(slot, length); }
int read_record(uint32_t* seq, uint32_t* count) {
    Record r;
    if (!txn.readRecord(r)) return 0;
    *seq = r.seq; *count = r.count; return 1;
}
int release_read() { return txn.releaseRead(); }
int repeat_read(uint32_t delta) { return int(txn.repeatRead(delta)); }
int state() {
    return txn.status() == Status::Failed ? -1 : txn.status() == Status::Committed ? 1 :
           txn.status() == Status::ReadReady ? 2 : 0;
}
int outstanding() { return txn.outstanding(); }
int request(uint16_t* a, uint8_t* n, uint8_t** p) {
    Unit u{Operation::Read, 0xbeef, 99, nullptr};
    if (!txn.request(u)) {
        // Negative admission must not modify the caller's output.
        if (u.operation != Operation::Read || u.address != 0xbeef || u.length != 99 || u.data)
            return -1;
        return 0;
    }
    *a = u.address; *n = u.length; *p = u.data;
    return int(u.operation);
}
int complete(int ok) { return txn.complete(ok != 0); }
int decode_page(uint8_t slot, const uint8_t (*p)[bytes], uint32_t* seq, uint32_t* count) {
    Record r;
    if (!p || !EventLogPage::decodePage(slot, *p, bytes, r)) return 0;
    *seq = r.seq; *count = r.count; return 1;
}
}
