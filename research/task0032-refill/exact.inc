    // Eight gaps of at most 8 ms. Divide in 16 bits, then restore
    // the two missing quotient bits from the remainder of that divide.
    uint16_t sampleRate() const {
        if (elapsed < 4) return 0;
        const uint16_t scaled = steps * 250u; // <= 64000
        uint16_t q = (scaled / elapsed) * 4u;
        uint8_t r = (scaled % elapsed) * 4u; // <= 4*63
        if (r >= 2u * elapsed) {
            q += 2;
            r -= 2u * elapsed;
        }
        if (r >= elapsed) ++q;
        return q;
    }
