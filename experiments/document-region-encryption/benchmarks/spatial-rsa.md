# RSA distribution for nearby document reads

Spatial grouping reduced estimated key traffic by 22% and 19% against equally tuned PDF-order grouping. Cold CPU times were close. Hybrid key distribution cut RSA wraps from 6,628 to three in every bundled design. RSA itself is unchanged.

## One local run

Each cell gives ordered / shuffled grants. Reads request 16 nearby supplier fields. Bytes are modeled cold overhead. Times measure in-memory reads.

| Method | Bytes | Cold ms | Cached µs |
|---|---:|---:|---:|
| Individual RSA wraps |6208 / 6208|13.425 / 13.003|31 / 32|
| Whole recipient bundle |63052 / 63052|0.965 / 0.891|26 / 27|
| Permission groups in PDF order |8792 / 9746|0.824 / 0.842|25 / 26|
| Spatial groups |6830 / 7874|0.847 / 0.817|26 / 26|
| Signed spatial |13390 / 14434|1.015 / 0.989|144 / 144|

Individual wraps used the fewest query bytes. Spatial indexing costs extra setup. With all authorized keys cached, unsigned reads converge. Test actual network traffic, dispersed queries and multiple documents before choosing a default.

## Reproduce

From the experiment directory install the local package and dependencies with python -m pip install -e . and run

    python spatial_rsa.py /usr/share/kicad/template/STM32H7_DevEBox/meta/STM32H7XX_M_schematics.pdf

See [raw results](spatial-rsa.json) for the source SHA-256, tuning sweep, storage and update estimates. Supply the KiCad PDF separately. Timings vary.

The script uses 2,879 native fields and synthetic grants for three roles. It shuffles grants while preserving counts in the second case. Both grouping methods keep identical permissions together and tune capacity on 32 centers before measuring 32 other centers. Neighborhoods can overlap.

RSA-3072 OAEP protects keys. AES-256-GCM protects fields independently. Group directories let recipients fetch nearby keys together. The optional RSA-PSS signature binds a Merkle root, count and document digest. Inclusion assumes a trusted signing key and does not establish freshness or extraction accuracy.

Cold overhead excludes common ciphertext and transport framing. Proof paths are counted independently. Cached reads assume keys and any verified root are already available. Distribution excludes tuning, common field encryption and RSA key generation. No disk, network, OCR or simulation timing is included.

The script checks recipient access and recovered values before and after removing one supplier grant. Estimated changed bytes fell from 167205 to 6237 with spatial grouping in the ordered case and from 239941 to 10141 when shuffled. This single snapshot edit cannot recall previous disclosures. This standalone experiment makes no security-strength or novelty claim.
