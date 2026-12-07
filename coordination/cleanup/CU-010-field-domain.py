#!/usr/bin/env python3
"""CU-010 isolated actual-source field conversion replay; not full receiver/AVR proof."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import re
import subprocess


def fnv(text):
    h = 2166136261
    for b in text.encode('utf-8'):
        h = ((h ^ b) * 16777619) & 0xffffffff
    return f'{h:08x}'


def proposed(field):
    limit, typ = ('UINT8_MAX', 'uint8_t') if field == 'T' else ('UINT16_MAX', 'uint16_t')
    return (f'const uint32_t value = uint32_t(parseDecimal32(pos));\n'
            f'if (value > {limit}) return false;\n'
            f'command.{field} = {typ}(value);')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fragments-dir', type=Path, help='Use separately verified exact fragments (offline replay).')
    args = parser.parse_args()
    if args.fragments_dir:
        decimal = (args.fragments_dir / 'decimal.inc').read_text()
        assignments = (args.fragments_dir / 'assignments.inc').read_text().rstrip('\n').splitlines()
    else:
        root = Path(__file__).resolve().parents[2]
        src = (root / 'Repetier/GCodeInput.cpp').read_text(encoding='utf-8')
        start = src.index('static inline int32_t parseDecimal32(')
        decimal = src[start:src.index('// Settings and mesh transactions', start)]
        ascii_start = src.index('bool GCodeInput::parseAscii(')
        assignments = re.findall(r'command\.[GMT] = parseLongValue\(pos\) & 0x(?:ffff|ff);', src[ascii_start:])
    assert len(assignments) == 3 and [s[8] for s in assignments] == list('GMT')
    assert fnv(decimal) == '3371cb17' and fnv('\n'.join(assignments)) == 'dfe0e10d', 'Pinned predecessor differs; review before reuse.'
    wrappers = ['struct Fields { uint16_t G=42, M=42; uint8_t T=42; };']
    for field, old in zip('GMT', assignments):
        for variant, expression in [('old', old), ('candidate', proposed(field))]:
            wrappers.append(f'bool {variant}{field}(char* pos, Fields& command) {{\n{expression}\nreturn true;\n}}')
    driver = r'''
using Convert = bool (*)(char*, Fields&);
unsigned validCases=0, rejectedCases=0, oldAcceptedInvalid=0;
void check(Convert old, Convert candidate, char field, uint32_t limit, const std::string& token, int32_t expected) {
    std::vector<char> text(token.begin(),token.end()); text.push_back(0);
    Fields a,b;
    auto get=[&](const Fields& f)->uint32_t { return field=='G'?f.G:field=='M'?f.M:f.T; };
    assert(parseDecimal32(text.data())==expected);
    assert(old(text.data(),a));
    assert(get(a)==(uint32_t(expected)&limit));
    const bool valid=expected>=0 && uint32_t(expected)<=limit;
    assert(candidate(text.data(),b)==valid);
    if(valid){assert(get(b)==uint32_t(expected));++validCases;}
    else {assert(get(b)==42);++rejectedCases;++oldAcceptedInvalid;}
}
int main(){
    struct Field { char key; uint32_t max; Convert old, candidate; };
    const Field fields[]={{'G',65535,oldG,candidateG},{'M',65535,oldM,candidateM},{'T',255,oldT,candidateT}};
    struct Sample {const char* text; int32_t value;};
    const Sample samples[]={
      {"",0},{"+",0},{"-",0},{"-0",0},{"+0",0},{"  +42",42},{"\t-42",-42},{"00000000000000123",123},{"12.5",12},{"0x12",0},{"- 42",0},
      {"255",255},{"256",256},{"257",257},{"-1",-1},{"-255",-255},{"-256",-256},{"32767",32767},{"32768",32768},{"65535",65535},{"65536",65536},{"65537",65537},{"-65535",-65535},{"-65536",-65536},
      {"65646",65646},{"-65426",-65426},{"65648",65648},{"65653",65653},{"2147483647",INT32_MAX},{"2147483648",INT32_MAX},{"4294967295",INT32_MAX},{"-2147483648",INT32_MIN},{"-2147483649",INT32_MIN},
      {"9999999999999999999999999999999999999999999999999999999999999999999999999999",INT32_MAX},{"-999999999999999999999999999999999999999999999999999999999999999999999999999",INT32_MIN},
      {"0000000000000000000000000000000000000000000000000000000000000000065536",65536}
    };
    for(const auto& f:fields){
        for(uint32_t n=0;n<=f.max;++n)check(f.old,f.candidate,f.key,f.max,std::to_string(n),int32_t(n));
        for(int32_t n=-65536;n<0;++n)check(f.old,f.candidate,f.key,f.max,std::to_string(n),n);
        for(uint32_t n=f.max+1;n<=f.max+65536;++n)check(f.old,f.candidate,f.key,f.max,std::to_string(n),int32_t(n));
        for(const auto& s:samples)check(f.old,f.candidate,f.key,f.max,s.text,s.value);
    }
    printf("CU010 exact field fragments: %u valid preserved, %u baseline invalid accepted / candidate rejected (sentinel unchanged)\n",validCases,oldAcceptedInvalid);
    assert(oldAcceptedInvalid==rejectedCases);
}
'''
    with TemporaryDirectory(prefix='cu010-') as tmp:
        path = Path(tmp) / 'replay.cpp'
        path.write_text('#include <cstdint>\n#include <cassert>\n#include <cstdio>\n#include <string>\n#include <vector>\n' + decimal + '\n'.join(wrappers) + driver)
        exe = Path(tmp) / 'replay'
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', str(path), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    main()
