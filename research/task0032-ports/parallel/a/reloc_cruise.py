"""X44 V2, N15–46. Read existing recordings only. Arguments in reloc_cruise.md."""
from bisect import bisect_right
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

PILOT = b'9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
NATIVE = b'5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'
PINS = {
    '0': '841f065e670b05e34c3c74e3eb2919684817ecdeafd011a91b49e7fbf5213cac',
    '200': 'de80837e0d490d2745d4b4bfa7b57ed57502852ea3a8cb0f36069ec3f67a3c7b',
    '275': 'a07944075a5811feac6dafc5d6cfd8857b1024ba613da58060597ec04ebde52c',
    '500': 'bb65c6b5c4727fc899cdaafe7932315237e46b7b381a442e6898c0a755c9cb90',
    'ascii': '075cfbae2be11c7ddf31ea6c117398ce407570577ca565021ff0874c6d4c77b1'
}


def gates(archive, digest):
    with ZipFile(archive) as z:
        elf = z.read('RF2000-X44/build/Repetier.ino.elf')
    assert sha256(elf).hexdigest() == digest
    off, = unpack_from('<I',elf,28)
    kind,start,vaddr,paddr,size = unpack_from('<5I',elf,off)
    assert (kind,vaddr,paddr,size) == (1,0,0,247704)
    code = elf[start:start+size]
    assert code[17*4:18*4] == bytes.fromhex('0d94 195f')  # JMP 0x2be32
    assert code[0x2be32:0x2be52] == bytes.fromhex(
        '1f92 0f92 0fb6 0f92 1124 0bb6 0f92 8f92 9f92 af92 bf92 cf92 df92 ef92 ff92 0f93')
    assert 5+3+13*2+3 > 35  # entry, JMP, 13 PUSH, 2 IN and EOR, I remains clear
    assert code[25*4:26*4] == bytes.fromhex('0d94 c79c')  # JMP 0x3398e
    assert code[0x339a6:0x339b4] == bytes.fromhex('8091 c000 2091 c600 9091 3106 8c71')
    lds = [(pc,code[pc+2]) for pc in range(0,size-2,2)
           if code[pc+2] in (0xc0,0xc6) and code[pc+3] == 0
           and unpack_from('<H',code,pc)[0] & 0xfe0f == 0x9000]
    assert lds == [(0x339a6,0xc0),(0x339aa,0xc6)]


def prefix(d, end):
    keys = ('sender reads received pulses extruder controls '
            'switches deferred x44 x4 grants leaseMask nested depths replies storage joins slots modes')
    p = {k: [r for r in d[k] if r[0] < end] for k in keys.split()}
    for k in ('published', 'checkpoints', 'packets', 'acknowledgements'):
        p[k] = [r for r in d[k] if r[1] < end]
    for k in ('bank', 'external', 'timer3', 'wrap', 'adc13', 'zero', 'w1c'):
        p[k] = d[k]
    p['states'] = [r for r in d['states'] if r['at'] < end]
    p['commands'] = [t for t in d['commands'] if t < end]
    p['rows'] = {k: [r for r in rows if r[0] < end] for k, rows in d['rows'].items()}
    return p


def wire(p):
    # Derive the nominal earliest schedule from five credits and the
    # actual ack LF completions, not from an assumed TX count.
    c = p['states'][4]['at'] + 10000
    assert c == 120479245 and len(p['packets']) == 33
    end = p['reads'][67][0]
    for i, (n, start, stop) in enumerate(p['packets']):
        if i >= 5:
            prior, ack = p['acknowledgements'][i-5]
            assert prior == n-5
        assert n == i+15 and start == max(end, c if i < 5 else ack+640)
        assert stop == start+22*640
        end = stop
        j = 68+22*i
        assert [r[0] for r in p['reads'][j:j+22]] == list(range(start+640, end+1, 640))
    rows = p['rows']['25']
    assert len(rows) == 68+33*22 and rows[67][-1] < c
    for (t,s,e),(a,b,v),packet in zip(rows,p['reads'],p['received'],strict=True):
        assert t == a <= s and b == s+33 and e == s+82 and packet == [a,v]
    rx = rows[68:772]
    assert len(rx) == 704 and [max(s-t+k for t,s,e in rx) for k in (33,82)] == [553,602]
    assert [max(s-t+33 for t,s,e in rx[i:i+22]) for i in (660,682)] == [537,259]
    return rx, rows[772][0]


def choices(rx, next_end):
    # Enforce both endpoints of the gap across every packet boundary.
    hi = []
    for t,s,_ in reversed(rx):
        next_end = min(s, next_end-640)
        assert next_end >= t
        hi.append(next_end-t)
    hi.reverse()
    # Number of histories per delay of the current byte.
    previous, ways = rx[0][0]-640, [1]
    for (t,s,e), last in zip(rx, hi, strict=True):
        slack = t-previous-640
        assert slack >= 0
        counts = list(accumulate(ways))
        ways = [counts[min(slack+j,len(ways)-1)] for j in range(last+1)]
        previous = t
    return hi,sum(ways)


def cruise(p,rx):
    rows = p['rows']
    x = [t for t,a,sign,on,*_ in p['pulses'] if t > p['commands'][7] and a == 0 and on]
    b = rows['22'][27435]
    t1 = rows['17']
    cut = t1[10091][-1]
    assert cut == 122720319 and b == [122719744,122719766,122719849,122720030]
    assert x[456:458] == [122717152,122718898]
    assert x[456] < t1[10090][-1] < t1[10091][1] < x[457] < b[0] < b[-1] < cut < t1[10092][0] < x[458]
    assert bisect_right(p['commands'],cut) == 32
    assert len([r for r in p['reads'] if r[1] <= cut]) == 728
    assert [a for t,_,a,_ in p['depths'] if t <= cut][-1] == 25
    assert sum(120479245 <= s < rx[660][0] for t,s,e in rows['26']) == 208
    assert [r[1:3] for r in p['extruder'] if r[0] < cut] == [[1,True],[1,False]]*2
    assert x[350] < rows['21'][0][0] < p['extruder'][3][0] < rows['21'][3][-1] < cut
    assert rows['21'][3][-1] == 122520097 and rows['21'][4][0] == 123155008
    assert x[701] == 123154983
    assert not any(a != 0 for t,a,*_ in p['pulses'] if p['commands'][7] < t <= x[701])
    assert rx[659][-1] < cut < rx[660][0] < rx[-1][0]+1919 < x[701] < rows['21'][4][0]
    assert [r for r in p['x4'] if 122543941 <= r[0] <= 123055723] == [
        [122543941, True], [123055723, False]]
    assert [r for r in p['grants'] if 122543941 <= r[0] <= 123055723] == [[122550130,57637]]
    assert [r for r in p['leaseMask'] if 122543941 <= r[0] <= 123055723] == [
        [122550198,2], [122611075,2]]
    assert p['acknowledgements'][25] == [40,122796683]
    first = rx[660][0]
    assert t1[10134][1] == first-35 < first < rx[660][1] < t1[10134][-1]
    assert first-35 == 122796683+605+640 and rx[661][0] == rx[661][1] == first+640
    # Timer1 wins at its own selection. No RX could have won until
    # first+130, including for a single earlier N45 byte 1.
    assert rx[660][1]-first == 130 and rx[660][2] < rx[661][0]
    b,o = rows['22'][27455],rows['23'][7492]
    assert t1[10136][1] < o[0] < rx[666][-1] < t1[10136][-1]
    assert b[0] == o[0]+64 and rx[665][-1] < o[0] < b[0] < b[1] < rx[666][0] < b[-1]
    assert b[-1]+1 == o[1] and o[-1]+1 == rx[666][1]
    assert (b[-1]-b[1], o[-1]-o[1], rx[666][1]+33-rx[666][0]) == (494,80,537)
    assert [r[:2] for r in p['published'] if b[1] <= r[1] < b[-1]] == [[27456,122802112]]
    return cut


def main(arduino,native_zip,short,v2,short_native,v2_native):
    gates(arduino,'b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb')
    gates(native_zip,NATIVE.decode())
    ref = None
    for case,digest in PINS.items():
        pilot,native = (short,short_native) if case in ('0','200') else (v2,v2_native)
        raw = (pilot/(case+'.json')).read_bytes()
        assert sha256(raw).hexdigest() == digest and raw.count(PILOT) == 1
        assert (native/(case+'.json')).read_bytes() == raw.replace(PILOT,NATIVE)
        d = json.loads(raw)
        assert d['case'] == case and d['elf'].encode() == PILOT
        p = prefix(d,123205149+1919)
        assert ref is None or ref == p
        ref = p
    rx,following = wire(p)
    cut = cruise(p,rx)
    hi,count = choices(rx,following)
    assert sum(v > 0 for v in hi) == 33
    assert hi[638:] == [0]*19+[1]*3+[0]*43+[132]
    assert count == 5452265715236159484397423380480
    # Whole-frame delays, and a small independent enumeration of the tail.
    assert all(hi[i] == 0 for i in range(0,len(rx),22))
    assert choices(rx[638:],following)[1] == 4*133
    assert choices(rx[660:682],rx[682][0])[1] == 1
    assert rx[-1][0]+132 == rx[-1][1]
    assert choices([(0,3,85),(640,2+640,724)],1280+1)[1] == 3
    assert choices([(0,3,85),(640,2+640,724)],1280)[1] == 1
    print('X44 V2 N15-46', len(PINS), 'x2', cut, len(rx), '33', count, 'N45-first', 36)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit('Use assertions. Supply ZIP3007 ZIP1443 SHORT V2 SHORT_NATIVE V2_NATIVE.')
    main(*map(Path,sys.argv[1:]))
