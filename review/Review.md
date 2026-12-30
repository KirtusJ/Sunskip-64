# Sunskip 64 · Release review

**Disposition.** The game and its test tooling are ready for a public baseline. A fresh Tailorbird guest finished all four paintings without a fall. A separate playthrough delivered every letter and climbed to Sky Post. The native window ran close to 60 FPS. A strict 16.67 ms frame deadline failed in every timing group.

[Play guide](../Play.html) · [Guest evidence](../os/evidence/README.md) · [Frame timing](../os/evidence/Timing.html) · [Flight Recorder](load/Flight-Recorder.html) · [Lattice board](Board.html)

## The release under test

The [expanded disk digest](../os/evidence/SHA256SUMS) is `26dc2c8cbc5cf65bfb3ce7f1d8786b708352d30bd7f683f060db1bc0b6889464`. The repository contains the compressed disk, its sources, build and test tools, recorded observations and the field guide. The reference renderer is a differential test oracle. It has no separate launcher or campaign.

[Native inspection](../os/evidence/native.log) found an x86-64 PE32+ EFI application and a 1,018,478-byte EH02 game executable. The [builder](../os/refresh.py) recompiled Sunskip, checked the desktop input changes and reproduced the image exactly from the included disk and sources. This test inherits the stock OS parts from that disk. It does not independently bootstrap every compiler, firmware component and system program. See [upstream build instructions](../os/README.md).

## What survived review

Kirtus Justus’s Adversarial Claim Review informed how we tested the release. Movement, rendering, slide and guest work had separate review passes. A second reviewer challenged the mail routes and the stress-test interpretation. These were AI-assisted software checks with a shared workspace. No external human playtest or third-party certification took place.

| Question | Test that could overturn the claim | Result and boundary |
| --- | --- | --- |
| Can the game be completed using controls alone? | Boot a new guest and drive it with keyboard events. Inspect banked totals and fall counts after every finish. | [Flight](../os/evidence/flight.log) reached 9 + 11 + 13 + 7. No falls. The driver reads game state, so this shows reachability under feedback. |
| Are the mail challenges independent of the crown? | Take the side routes, abandon the Vault after the drop and return to court. | [Postmaster](../os/evidence/mail.log) reached floor 33 with reward mask 59 and 33 banked crystals. The last seven had not been banked. Both bell approaches worked. |
| Does a faster jump always help? | Replay the same button sequence before and after adding carry. | [Measurements](../tests/momentum.tsv) show more reach and a cost. First-jump drift rose from 128 to 156 units. Holding the old line overshoots an Aerie shelf. Release 15 updates earlier to recover it. Only the current build and a temporary no-carry control run by default. The historical rows are comparison data. |
| Can the player steer and move the camera in flight? | Count movement and both look inputs only when position and both view angles actually change in the air. | [Sky Post](../tests/stick-view.log) had 214 such updates in 720. The [guest](../os/evidence/observations.log) sampled 190 overlapping intervals during the double-jump trials. Serial observations are sparser than frame-by-frame host traces. |
| Can scenery completely hide the bird? | Compare depth writes for the same pose in the full scene and with an empty depth buffer. | [184,320 endpoint probes](logs/endpoints.log) had no zero-write cases. The weakest ratio was 597 per thousand at Vault 02, close lens, pitch −133, yaw 384. [39,168 fixed and 15,312 moving probes](logs/visibility.log) had minima of 676 and 667. Writes can overlap. These ratios cannot measure unique visible pixels or visual comfort. |
| Can a failed delivery leak into a new try? | Pause during Wind Express. Try R, X, P and Enter. Test timer expiry and a late flap separately. | Retry and exit used to retain a 221-tick timer. Both now clear the timer, leg and message. Ordinary resume preserves them. [Negative tests](../tests/check-post.txt) also reject flapping between the drop hoops. |
| Can a slower player earn the slide reward? | Light three windows while deliberately braking. Try the opposite bank and a short charge. | [Lantern Run](../tests/chute-check.log) took 1,722 ticks, 13 crystals and 96 rush ticks. Opposite bank and short charge failed. [318 camera trials](../tests/chute-views.log) covered 408,498 poses, including repeat runs with the kites. |
| Are render optimizations changing pixels? | Compare colour, depth and counters using the optimized and reference renderers. Invalidate caches at sampled campaign poses. | [Host log](logs/host.log) shows matching 36,866,880-byte streams across 80 views and matching warm and cold frames. Finite comparisons cannot establish equivalence for all possible inputs. |

## Pacing and memory

Each row combines three independent measurement windows in one headless QEMU session. Rates divide completed frames by elapsed host monotonic time. Gaps use successive compositor receipts within each window. The native game window measures 640 × 360 on a 1280 × 800 virtual desktop. A physical monitor, controller latency and keyboard rollover are outside this measurement.

| Native-window activity | Frames | FPS | Median gap | 95th | 99th | Worst | Over 25 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Running and turning](../os/evidence/orbit-pace.log) | 900 | 59.913 | 16.65 ms | 17.76 | 22.58 | 51.77 | 6 / 897 |
| [Running with both camera axes](../os/evidence/diagonal-pace.log) | 906 | 59.958 | 16.66 ms | 16.95 | 19.27 | 37.36 | 2 / 903 |
| [Moving jumps with both axes](../os/evidence/airtime-pace.log) | 911 | 59.811 | 16.67 ms | 17.14 | 22.11 | 38.83 | 8 / 908 |

The [independent recount](logs/recount.log) reconstructs those figures from the compressed serial logs. In a separate [seven-window comparison](../os/evidence/bench-pace.log), maximized running rotation delivered 299 frames over 300 ticks. The simulation can advance without presenting each step. The largest single stall deserves further profiling under controlled host scheduling.

We found a lifetime issue when turning changed the instruction banner. Caching a freshly allocated surface in a long-lived list repeatedly retained storage. The HUD now repaints fixed buffers. The [8 MB test](../os/evidence/plates.log) changed prompts 4,096 times. In the [guest residency check](../os/evidence/residency.log), free pages declined by one during 1,800 standing frames and one during 1,800 turning frames. The earlier yaw trial lost 257 pages. These are whole-system counters over a bounded interval.

## Stress beyond gameplay

The [recorder](load/Flight-Recorder.html) plots 11,144 frames across 18 cases. The traces were identical across three batches per case. [Batch times](load/profile.json) include process startup, asset loading, simulation, rendering and trace output. Other host tasks ran concurrently. The frame counter percentiles describe geometry or writes. They do not describe elapsed time.

The actual game uses the smaller internal buffer. At 320 × 180 the 1,024-model trial took a median **30.19 ms per frame** across batch averages. At 640 × 360 it took **56.53 ms**. The busiest frame submitted **475,546 triangles**. Each added bird submits 460 triangles to the existing depth buffer after the game frame. The synthetic pass is discarded. Even though the four-model trial submitted 110,400 extra triangles over 60 frames, it produced zero additional depth writes. Submission and on-screen visibility are different quantities. The load test demonstrates an overload point, not a playable crowd size.

## What inspired the choices

* [Nintendo’s garden discussion](https://iwataasks.nintendo.com/interviews/wii/mario25th/3/1/) describes players returning to the courtyard to invent movement challenges. Here, a delivery can begin before the first painting. The bell balconies meet above the palace.
* [The designers’ 1996 interview](https://shmuplations.com/mario64/) discusses depth judgment and building the terrain through play. The Rime hollow catches a missed jump and also starts an optional route back to the ice.
* [Miyamoto on the feel of a turn](https://iwataasks.nintendo.com/interviews/wii/zelda-skyward-sword/7/22/) motivated comparing stopping distance and redirection alongside running speed. No physical equivalence with another game is claimed.

## Reproduce or challenge the results

From the extracted project root, follow the [Linux setup](../README.md#inside-the-game). Run the following with Python 3.9+, Node.js, GNU binutils and FFmpeg installed. The guest tests require QEMU and the included firmware.

```sh
sh Verify.sh
python3 -B os/tests/evidence.py
python3 -B os/tests/native.py Sunskip-64.iso.gz
python3 review/recount.py
node tests/stick-lab.cjs
node tests/load-lab.cjs
sh tests/check-stick-world.sh 8
sh tests/review-views.sh
```

To audit changes, use a working copy of the [release workspace](Sunskip.json) with [Lattice](https://github.com/KirtusJ/Lattice). Run `python3 review/expedition.py --cli /path/to/lattice --db /path/to/copy.json verify` on the clean tree. After an edit, `scan` revises affected input records and lists observations needing review. Rerun those checks and inspect their logs before recording a new conclusion. The [packet](release.packet) and [offline board](Board.html) freeze this handoff. File hashes detect drift from the recorded inputs. They are not signatures.

