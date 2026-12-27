"""Audit RF2000-X44 build #2994 using only Python 3.11+.

python3 solo_date.py CI2994_ZIP [LOCAL_DEC26_BUILD_ROOT]

The optional directory contains RF2000-X44/. Only the pinned Dec 26
program is accepted there. Without it, check the archived program and
the reference flash hash. No local rebuild, upload, or file writes.
"""
from hashlib import file_digest, sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

BOARD = "RF2000-X44"
COMMIT = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
ARCHIVE = "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4"
ELF = "044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0"
SYMBOLS = "625cb26f1df5d1261bc6d16c8b91e22c951230b06c7cbe19c8cd52e761a3af3d"
# SHA-256 of HEX, loaded flash, and source-annotated listing after the path header.
PINS = {
    27: ("371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb",
         "d2f13cd8002fab90eadce3aff6a37ff8461e54abb832ca06076ae7ad81536861",
         "ce63254c059b0115fec8ea3788ff798190bffb5d934a120708eb3a759715b03a"),
    26: ("5a25f2718aba1af13332631dfacff84f99f252e9fd69be314e0c3531b43861c1",
         "8e3559739cbc8088417807075d6771a11115f145fe0785372edfde118fa247fb",
         "5efa498508d0baec98696676f43ef3bdaff0e76293962d8da3c0a25d09007074"),
}
ADDRESS = 0x1191


def decode(raw):
    flash, high, done = bytearray(), 0, False
    for line in raw.splitlines():
        assert not done and line.startswith(b":")
        record = bytes.fromhex(line[1:].decode("ascii"))
        size, hi, lo, kind = record[:4]
        assert len(record) == size + 5 and not sum(record) % 256
        if kind == 0:
            assert high + (hi << 8) + lo == len(flash)
            flash.extend(record[4:-1])
        elif kind in (2, 4):
            assert not hi and not lo and size == 2
            high = int.from_bytes(record[4:-1], "big") << (4 if kind == 2 else 16)
        else:
            assert kind == 1 and not hi and not lo and not size
            done = True
    assert done and len(flash) == 247952
    return bytes(flash)


def inspect(read, day):
    raw = read("build/Repetier.ino.hex")
    flash = decode(raw)
    listing = read("disassembly.txt").split(b"Disassembly of section .text:\n", 1)[1]
    assert tuple(sha256(x).hexdigest() for x in (raw, flash, listing)) == PINS[day]
    # Check every loaded ELF byte, independent of paths in DWARF metadata.
    elf = read("build/Repetier.ino.elf")
    assert elf[:6] == b"\x7fELF\x01\x01" and unpack_from("<H", elf, 18)[0] == 83
    start, = unpack_from("<I", elf, 28)
    assert unpack_from("<HH", elf, 42) == (32, 3)
    segments = [unpack_from("<6I", elf, start + 32*i) for i in range(3)]
    assert [(kind, va, pa, size, mem) for kind, _, va, pa, size, mem in segments] == [
        (1, 0, 0, 247272, 247272), (1, 0x800200, 247272, 680, 680), (1, 0x8004A8, 0x8004A8, 0, 4914)]
    assert flash == b"".join(elf[pos:pos+n] for _,pos,_,_,n,_ in segments)
    symbols = read("symbols.txt")
    assert sha256(symbols).hexdigest() == SYMBOLS and b"00001164 000000bc t Com::tFirmware" in symbols
    message = flash[0x1164:0x1220]
    assert message.startswith(b"FIRMWARE_NAME:Repetier_2.04.00 COMPILED:Dec %d 2026 " % day)
    assert message.endswith(b"MACHINE_TYPE:RF2000 EXTRUDER_COUNT:1 REPETIER_PROTOCOL:3\x00")
    assert b"void reportFirmware() {\n    Com::printFLN(Com::tFirmware);" in listing
    assert flash[0x7608:0x7610] == bytes.fromhex("84e6 91e1 0f94 4616")  # r25:r24 = 0x1164, call
    return flash, listing, sha256(elf).hexdigest()


def audit(archive, local=None):
    with archive.open("rb") as f:
        assert file_digest(f,"sha256").hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == COMMIT and not summary["failures"]
        target = summary["targets"][BOARD]
        flash, listing, digest = inspect(lambda n: z.read(BOARD + "/" + n), 27)
        assert digest == target["elf_sha256"] == ELF
        assert target["image_sha256"]["Repetier.ino.hex"] == PINS[27][0]
    assert flash[ADDRESS] == ord("7")
    prior = flash[:ADDRESS] + b"6" + flash[ADDRESS+1:]
    assert sha256(prior).hexdigest() == PINS[26][1]
    result = dict(board=BOARD, commit=COMMIT, archiveSha256=ARCHIVE, hexSha256=PINS[27][0],
                  elfSha256=ELF, loadedBytes=len(flash), symbol="Com::tFirmware", address=hex(ADDRESS),
                  date="Dec 27 2026", dec26FlashHashAfterOneByteChange=PINS[26][1],
                  localCompared=False, releaseProof=False)
    if local is not None:
        old, rows, local_elf = inspect(lambda n: (local/BOARD/n).read_bytes(), 26)
        assert old == prior
        left, right = rows.splitlines(True), listing.splitlines(True)
        assert len(left) == len(right)
        row, = [i for i, (x, y) in enumerate(zip(left,right)) if x != y]
        assert left[row].lstrip().startswith(b"1184:")
        assert left[row].replace(b"32 36 20 32", b"32 37 20 32").replace(b"Dec 26", b"Dec 27") == right[row]
        result.update(localCompared=True, localHexSha256=PINS[26][0], localElfSha256=local_elf,
                      changedFlashBytes=1, oldDate="Dec 26 2026", changedListingRow=row+1)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2,3):
        raise SystemExit(__doc__)
    audit(*map(Path,sys.argv[1:]))
