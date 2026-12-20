"""Diagnostic exact-image binding for #2952 and #2954 (H3_IDENTITY=1).

Pair with ownership_2929.pin_contract/check in the matching checkout.
They check the source bytes, pin maps, symbols and actual guards. Here
pin the A73 identities independently of values reported by the artifact.
Keep the historical release decision unchanged.
"""
from hashlib import sha256
import json

from ownership_2929 import CTX
from system_register_sites import register_site

IMAGES = {'67dfd05ec956c7ec7939debe17346897646fde0e':2952,
          'a8ccf704d3a0b89a9efc15d030996fe2ae566db9':2954}
SOURCE = '23b5c7327be6e15d20a0e5cbe42f54272419ce877c4bc6a3328c3ba2caaa5db6'
# Full ELF, 115 A73 sites, 117 direct sites including both early WDTCSR stores.
PINS = {
    'RF1000': (
        'e07ddcf805389d5be1ab777eb7aea30ab5eb91dd6946674b542ac2556d62513d',
        '3ca679d81c59784b0a155fcf8f1b563004e42f54665c2753353a7a5ebbb0fd99',
        'a1228a38072bf44e8a52056dc49ecd7cccf4007a3322c45822c51bca900ba0fb'),
    'RF2000': (
        'a21af3b85ae9041d15991d1f692f8ba1fb344fee3474ce30ebf590782346739f',
        '7c107617823e30c9d849dc6168b65a837f99ce8eb36214640a9848bb9c6568af',
        '89d140d8112f73781445c6e04f1f4a42fa9c4893d0829567cdab8c4e66228b3f'),
    'RF2000v2': (
        '307fb4dddddd747b9255afe6da20fd202e53be3b5aa36f7a0d34c21b96008806',
        'e0d7b8434650ecab7a11f11119b63fe016ebbc93f517f9f460d5da0380dca702',
        '5bae6021d6812063fd570972b08cf51d33a8aebb9bbad37dc240de1ce7f44531'),
    'RF2000-X44': (
        'b0d264367b8022de6dd4062f49a91d51010dfeab787e6ae01941549e2db35a2c',
        'b0cbd55329cd072a0c9f76e5f3273ebb6131bcdfe5cf08099d7e6ac36ed4915e',
        '08d2f07345851e18d2d13632e9a4cacd9cdd8632ce8e902c23e5cb47f24950e3'),
}


def digest(sites):
    return sha256(json.dumps(sorted(sites),separators=(',',':')).encode()).hexdigest()


def verify(z,board,row,exe,writes,ins,code,reject):
    # Use the same non-SREG register set as direct_2929, on H3 instruction
    # boundaries only. The earlier check has verified the two extra stores.
    direct = {site for pc in code if ins[pc][1] in ('sts','out','sbi','cbi')
              and (site := register_site(pc,*ins[pc][1:])) and site[1]!='SREG'}
    source = CTX['owner_fingerprint'](z,board+'/')
    elf = sha256(exe).hexdigest()
    build = IMAGES[json.loads(z.read('summary.json'))['sha']]
    assert row['sourceOwnershipFingerprint']==source
    assert row['hashes']['build/Repetier.ino.elf']==elf
    report = row['reviewedImageOwnership']

    def bound(src,image,sites,all_sites,review):
        assert len(sites)==115 and sites<all_sites and len(all_sites)==117
        assert src==review['sourceFingerprint']==SOURCE
        assert review['peripheralWriteSites']==len(sites)
        reported = digest(sites)
        assert review['writeSiteSha256']==reported
        assert (image,reported,digest(all_sites))==PINS[board]
        assert review['reviewedImageMatched'] is False
        assert review['softwareReleaseDecision'] is False

    bound(source,elf,writes,direct,report)
    # A consistent older source label, a foreign ELF and a same-size site
    # substitution must fail even if the corresponding metadata agrees.
    old = '063edb92858c75bcf260837e286aefa1e2ad861b765243e9917ad3be7b6069d4'  # #2943
    reject(bound,old,elf,writes,direct,{**report,'sourceFingerprint':old})
    reject(bound,source,next(v[0] for k,v in PINS.items() if k!=board),writes,direct,report)
    # Swap a runtime WDTCSR site for an early one, leaving the full set
    # untouched. Then move an early store without altering the A73 set.
    first = min(direct-writes)
    later = min(s for s in writes if s[1]=='WDTCSR')
    other = (writes-{later})|{first}
    reject(bound,source,elf,other,direct,{**report,'writeSiteSha256':digest(other)})
    moved = (hex(int(first[0],16)+2),*first[1:])
    assert moved not in direct
    reject(bound,source,elf,writes,(direct-{first})|{moved},report)
    reject(bound,source,elf,writes,direct,{**report,'reviewedImageMatched':True})
    print(board,f'#{build} source, ELF, 115 and 117 site digests match, 5 controls rejected, releaseProof=false')
