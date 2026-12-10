#pragma once
#include <stdint.h>
#include "BinaryFrame.h"

struct ResendEnvelope {
    enum class Mode : uint8_t { None, Ascii, Binary };
    uint32_t line=0;
    Mode mode=Mode::None;
    bool verified=false;

    bool exact(uint32_t expected) const {
        return mode==Mode::Ascii ? line==expected :
            mode==Mode::Binary && uint16_t(line)==uint16_t(expected);
    }
    // A verified, forward sequence gap can be recovered in an established
    // checked stream. A damaged frame can only identify the expected line.
    // Neither rule asserts that the host actually retains the history.
    bool mayRequest(Mode established,uint32_t expected) const {
        if(mode==Mode::None || mode!=established)return false;
        if(exact(expected))return !verified;
        if(!verified)return false;
        if(mode==Mode::Ascii)return line>expected;
        const uint16_t distance=uint16_t(line-expected);
        return distance!=0 && distance<0x8000;
    }
    bool mayAdmit(Mode established,uint32_t expected) const {
        return verified && mode==established && exact(expected);
    }

    static bool space(uint8_t c){return c==' ' || c=='\t';}
    static bool digit(uint8_t c){return c>='0' && c<='9';}
    static bool command(uint8_t c){
        c|=0x20;
        return c=='g'||c=='m'||c=='t'||c=='f';
    }

    // Capture before the permissive ASCII parser can narrow a checksum or
    // overwrite '*' in borrowed panel text. Length excludes the delimiter.
    static ResendEnvelope ascii(const uint8_t* bytes,uint8_t length) {
        ResendEnvelope out;
        uint8_t p=0;
        while(p<length && space(bytes[p]))++p;
        if(p==length || (bytes[p]!='N' && bytes[p]!='n'))return out;
        ++p;
        while(p<length && space(bytes[p]))++p;
        if(p==length || !digit(bytes[p]))return out;
        uint32_t line=0;
        do {
            const uint8_t d=bytes[p++]-'0';
            if (line >= 214748364UL && (line != 214748364UL || d > 7))
                return out;
            line=line*10+d;
        }while(p<length && digit(bytes[p]));
        while(p<length && space(bytes[p]))++p;
        // A second N before the command, or bare N without a command,
        // is not an identifiable envelope.
        if(p==length || !command(bytes[p]))return out;
        uint8_t sum=0;
        uint8_t star=0;
        for(;star<length && bytes[star]!='*';++star){
            const uint8_t c=bytes[star];
            if(c==0 || c=='\r'||c=='\n'||c>=0x80)return out;
            sum^=c;
        }
        if(star<=p || star==length)return out;
        p=star+1;
        while(p<length && space(bytes[p]))++p;
        if(p==length || !digit(bytes[p]))return out;
        uint16_t given=0;
        do {
            given=uint16_t(given*10+bytes[p++]-'0');
            if(given>255)return out;
        }while(p<length && digit(bytes[p]));
        while(p<length && space(bytes[p]))++p;
        if(p!=length)return out;
        out.line=line;out.mode=Mode::Ascii;out.verified=given==sum;
        return out;
    }

    // Validate supported frame shape and its raw N location. No unaligned
    // reads, no uint8 size wrap, no trust in the 31-zero host convention.
    // Do NOT recompute Fletcher on the healthy path: the real parser
    // already performs it. Call binaryParsed() with that actual result.
    static ResendEnvelope binary(const uint8_t* bytes,uint8_t length) {
        ResendEnvelope out;
        if(length<6 || length>GCodeFields::maxReceiveFrameBytes)return out;
        const uint16_t flags=uint16_t(bytes[0])|(uint16_t(bytes[1])<<8);
        if((flags & (GCodeFields::binaryMarker | GCodeFields::NField)) != (GCodeFields::binaryMarker | GCodeFields::NField)
            || (flags & GCodeFields::reservedPrimaryFields) || !(flags & GCodeFields::commandFields))return out;
        const bool v2=(flags & GCodeFields::version2) != 0;
        const bool text=(flags & GCodeFields::textField) != 0;
        uint8_t n=2;
        if(v2){
            if(length<8)return out;
            const uint16_t ext=uint16_t(bytes[2])|(uint16_t(bytes[3])<<8);
            if(ext & GCodeFields::reservedExtensionFields)return out;
            n=4;
            if(text){
                if(length<9 || bytes[4]>=BinaryFrame::textCapacity)return out;
                ++n;
            }
        }
        if(BinaryFrame::size(bytes)!=length || n+2>length-2)return out;
        out.mode=Mode::Binary;
        out.line=uint16_t(bytes[n])|(uint16_t(bytes[n+1])<<8);
        return out;
    }
    void binaryParsed(bool accepted) {
        if(mode==Mode::Binary)verified=accepted;
    }
};
