# Festival palace transfer

Three fresh Tailorbird boots used the same locked disk. The guest fetched a mesh through the [private network fixture](../../os/network/README.md), saved it, computed its SHA-256 with Humboldt and returned the digest and bytes over a second connection. All three digests and all three byte comparisons matched.

| Guest request | Vertices | Triangles | Returned bytes | Host export including startup |
| --- | ---: | ---: | ---: | ---: |
| [Festival centre, live export](centre.log) | 3,352 | 2,644 | 46,044 | 1.370 s |
| [Three wings, packaged](full.log) | 8,073 | 6,128 | 109,461 | No export |
| [Three wings, live export](rebake.log) | 8,073 | 6,128 | 109,461 | 1.368 s |

The three-wing payload concatenates [sun](../../art/sun-2.hg), [east](../../art/east-2.hg) and [west](../../art/west-2.hg), in that order. The byte counts are 46,044, 33,567 and 29,850. Both full transfers produced SHA-256 `6516788f124ea15c1d91e6ca65425f64ff613c7b21f019aaa8216e6f1296d4d5`.

In the live trials the guest GET triggered Blender 4.3.2 on the Linux host. The centre trial exported only the central wing. The full trial [regenerated all nine parts](export.log) from the trusted [scene](../../art/Concert.blend) in a temporary directory and returned only the three Festival parts. The export log shows the scene path relative to the temporary root. The mesh bytes had to match the packaged geometry before the guest received them.

## Repeat

Use the prerequisites for the [network fixture](../../os/network/README.md) and Blender 4.3.2. From the release root, choose new output folders.

```sh
python3 -B prepare.py
python3 -B review/transfer/festival.py centre Sunskip-64.iso ../centre-run
python3 -B review/transfer/festival.py full Sunskip-64.iso ../full-run
python3 -B review/transfer/festival.py rebake Sunskip-64.iso ../rebake-run
```

The [adapter](festival.py) works on a temporary copy of the standard Gallery fixture. Each run writes a receipt, guest screenshots and serial trace. Only the text receipts and one export log are included here.

## What this measures

This tests binary transport and storage over a restricted virtual LAN. The concatenation is a transfer sample. It was never loaded as one Heliograph model. The normal game, guest disk and packaged assets stay unchanged. Blender remains on the host. There was one observation per case and the runs overlapped. These times cannot establish throughput, a speed ranking or a frame rate. For renderer measurements see the [model study](../../art/README.md).
