# Palace publication review

**Question** · Does this update carry the tested Palace build as a single playable game, with matching source and assets?

The original Palace tree matched its 497 checksums before publication. The update adds the catalogue, these checks and navigation links. The game disk, firmware, game code and art remain the tested Palace bytes. The parent is the published [13c6052 baseline](https://github.com/KirtusJ/Sunskip-64/commit/13c6052ceae6418478bfbdfd1924d693d3d2e1d3).

| Possible failure | Check and finding |
| --- | --- |
| A different disk was packaged | [Rebuilding from the supplied system disk](rebuild.log) reproduced the expanded image byte for byte. The game compilation produced 239,721 bytes of HB03 and 1,056,964 bytes of EH02. Truncated references were rejected. This is an overlay rebuild. The [full upstream build](../../os/README.md) is a separate procedure. |
| Renderer drift | The Canary renderer, shared HUD and Linux runner matched the corresponding files in [Heliograph 9f23e95](https://github.com/KirtusJ/Heliograph/tree/9f23e957115ab62ccad3d6a9b1d0d10e38eb2e33) byte for byte. Sunskip carries its required subset. |
| The model exists only in a preview | [Blender verification](art.log) reopened and reconstructed the scene, compared nine mesh exports and checked 2,160 frame counters and 72 colour/depth snapshots. Blender ran on the Linux host. |
| A bad package or invalid geometry passes | [The game suite](tests.log) ran the launch, movement, rendering and import checks. It rejected a wrong archive, preserved a modified disk and rejected malformed model data. |
| A high average hides stalls | [A fresh QEMU orbit](orbit.log) gave 59.91, 59.97 and 59.83 FPS across three 300-frame windows in one session. The [earlier sustained run](../long-run/README.md) reached a 54.45 ms maximum gap. The [title](../Review.md) is slower. Continuous 60 FPS is unsupported. |

**Expanded disk SHA-256** · `fb7f4895bcf8acb065acf481da337b25fbde6aac93b56dc8915d1ff6f4d9f202`

## Repeat on x86-64 Linux

From the repository root, use fresh output directories. See the [game instructions](../../README.md) and [art requirements](../../art/README.md). The launch test needs QEMU and Pillow. The model test needs Blender. The recount reads recorded observations and needs ffprobe.

```sh
sha256sum -c --quiet SHA256SUMS
sh Verify.sh
python3 -B os/refresh.py Sunskip-64.iso.gz ../palace-rebuild
cmp Sunskip-64.iso ../palace-rebuild/Sunskip-64.iso
sh art/verify.sh
python3 -B review/recount.py
python3 -B os/tests/guest.py Sunskip-64.iso.gz ../palace-orbit orbit
```

The checks support this Linux host and emulated guest. Native Windows launching, physical hardware and real controller latency were outside this publication run. The logs use shortened local paths. This is a focused adversarial claim review without external certification.
