# Sunskip 64 · Palace experiment

**Disposition** · A playable experimental build for Tailorbird OS 2.0. The disk runs on x86-64 QEMU. The full-resolution intro misses the 60 FPS target. Blender editing is available on the Linux host only. No native Tailorbird Blender installation was achieved.

[Open the model comparison](Sunskip-64-Studio.html) · [Read the Blender log](Blender.md) · [Inspect guest observations](../os/evidence/README.md) · [Open the Lattice report](Board.html)

## What changed

The original release at 13c6052 served as the control. The new court has an observatory, a gilded drum and a western arcade modelled in Blender. A pair of sloped lawns makes the existing bell mission reachable from a running start. Aerie opens with a longer run on grass. The controls keep momentum during a small course correction and allow deliberate braking on a stronger reversal. These changes serve the four existing paintings, the rooftop route, the eggs and the deliveries. The gallery and hills have their own geometry. The building is ornamental above the playable surfaces. Collision follows authored platforms, slopes and bounds.

The package contains one game disk, one source tree, the editable Blender scene, the three detail collections and verification material. Earlier disks and the two experimental title controls are omitted. The two films under school are offline demonstrations of this source. The game itself is silent.

## Checks that could have contradicted the result

| Question | What we checked | Finding |
| --- | --- | --- |
| Did Blender supply the visible building? | Reopen the original, reconstruct it from the modelling script, compare nine exports, inspect [bytecode](logs/chunks.log), switch detail for identical host inputs and compare colour and depth with the reference renderer. | The exported bytes agreed. At 640 wide the host flight trace peaked at 6,548, 7,788 and 11,786 submitted triangles. The three imported buildings account for the difference. |
| Could the engine silently cull a valid tower? | Compare every packed vertex with the actual game boxes. Move a vertex outside the box while keeping it inside the radial bound. Corrupt an index, vertex count, sphere and swatch separately. | All nine supplied parts fit. All five altered inputs were rejected. The host checks complement runtime mesh validation. |
| Does the released OS actually receive game geometry? | Boot the release, request a live Blender export on the private LAN, write the reply, digest it and send the bytes back. Repeat with stored and freshly exported Festival data. | The [Gallery centre](../os/network/evidence/receipt.txt) and [full 109,461-byte palace](transfer/README.md) matched. This proves transport under the fixture conditions. Playing the game uses local compiled data. |
| Can the campaign be played with keys? | Drive the real guest with QEMU key events and check serial state. Repeat failed approaches. | [Four clears](../os/evidence/flight.log), 40 crystals, zero falls in one run. A separate recovery run deliberately fell once. A driver mistook sloping grass for a collectible. The [failure, retry and fix](../os/evidence/approach/README.md) are retained. |
| Can the two sticks work together? | Look for motion, changed yaw and pitch, and airborne state at both ends of a sampled interval. Reverse both axes during the slide. Disconnect a virtual controller. | 190 simultaneous airborne intervals, 11 takeoffs and 10 flaps. Slide reversal observed at 1280 × 800 and 1920 × 1080. [Linux SDL probe](logs/pad.log) passed. Physical hardware and Windows remain untested. |
| Is 60 FPS continuous? | Record elapsed host time and compositor intervals independently. Include the opening panorama. | No. Gameplay averaged close to 60 in the three controlled workloads. The full-resolution title is substantially slower. |
| Is the render path correct? | Compare the optimized and reference paths over [4,000 game views](logs/renderer.log), plus 72 isolated colour and depth samples. | The outputs agreed on these samples. Both paths can share scene construction mistakes. |

## Timing and interpretation

A [longer running orbit](long-run/README.md) provides 36 additional windows on the extracted game under changing host load. Its data remains separate from the controlled trial below.

The [recount](logs/recount.log) uses host elapsed seconds for throughput. Intervals below use the guest compositor clock. Receipt gaps omit the first frame in each window. The [cost table](measure/costs.csv) additionally gives the rate measured between frame starts by the guest. A movie encoded at 60 Hz cannot establish either rate.

| Final disk, original window | Frames | Host FPS | Median gap | p95 gap | Worst gap | Above 25 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Running orbit | 900 | 59.93 | 16.66 ms | 17.86 ms | 33.81 ms | 1 / 897 |
| Steering and turning both axes | 900 | 59.87 | 16.66 ms | 17.50 ms | 35.47 ms | 4 / 897 |
| Same exercise with jumps | 911 | 59.94 | 16.67 ms | 17.11 ms | 26.49 ms | 1 / 908 |

The full-resolution title reached 44.53–46.01 FPS in the original window and 33.33–35.81 maximized, by the guest clock. A matched title control keeping all 6,128 triangles on the 320-wide game path averaged 60 twice with uneven intervals. Reducing geometry alone reached 48.17–48.56. At this scale, test the full-frame rendering and presentation paths before cutting the swallow and telescope from the model. See the [run log](Blender.md) for the differing sky, memory and resolution costs.

The earlier [control data](measure/control) uses the published disk. The [three-tier trials](measure/tiers) varied only the imported meshes on a preliminary scene. The final camera and terrain differ from both. The high-detail tier had greater mean draw cost but the longest running-orbit stall among the three tiers occurred at low detail. No single unexplained stall is attributed to Blender, networking or Heliograph.

## Movement, visibility and limits

A sprint jump originally passed through rising ground during its last horizontal move. The revised contact test accounts for changing surface height. The [host suite](logs/host.log) covers 348 uphill launches, 218 Aerie crossings, timing boundaries and midair banking. Both lawns have 258 successful timings in the 690 tested per side. A trial scores by landing floor so an earlier bell cannot produce a false pass.

The [guest shortcut pilot](garden-guest.py) also landed on [Citron’s bell](bell-27.png) and [Coral’s bell](bell-30.png) on the same boot. The [key observations](logs/guest-gardens.log) and [raw guest log](logs/guest-gardens-serial.log.gz) record the landings. Earlier driver attempts stopped after the first bell because a local variable shadowed the key helper. From the game root, run `python3 -B review/garden-guest.py ../garden-check` after expanding the disk.

The [endpoint sweep](logs/endpoints.log) tested 184,320 camera poses. The [extended lawn sweep](logs/gardens.log) tested 87,552 static poses and 15,872 observations in 64 drops. No sampled pose lost all avatar depth writes. Partial occlusion remains possible. At x = −8,800, z = 3,800, lens 1, pitch −25 and yaw 864, one elevated pose retained only 114 writes per thousand relative to the isolated bird. This ratio can include repeated writes. It is not a percentage of visible pixels. The worst ratio in the moving drop test was 826 per thousand. The probes do not establish human comfort, accessibility or playability at every angle.

## Reproduction and review boundary

Start with [the player guide](../README.md). Run the checks below in a fresh extraction on x86-64 Linux. Python, FFmpeg, Node, Pillow and Blender are used by different checks. The independent image rebuild uses the packaged kernel, Hall and builder. It does not bootstrap those components from scratch.

```sh
sh Verify.sh
python3 -B review/expedition.py
python3 -B os/tests/evidence.py
python3 -B review/recount.py
python3 -B tests/pad.py
sh art/verify.sh
node tests/studio.cjs
node tests/stick-lab.cjs
node tests/load-lab.cjs
```

The review separates construction from attempts to disprove the claims. Kirtus Justus created Adversarial Claim Review and Lattice. The [workspace](Sunskip.json) retains superseded observations. Its release record pins the dependencies used to make this disposition. The [packet](release.packet) and HTML report are exports. The local Python checker verifies pinned versions, dependencies and file hashes. It does not certify a complete operating system, supply-chain provenance or an independent third-party audit.

Replays and the three interactive data views were tested with simulated document controls. A local Chromium launcher was present without its executable. Live browser layout, native Windows startup, real-controller response and actual monitor refresh were not verified.
