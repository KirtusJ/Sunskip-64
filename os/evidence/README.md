# Sunskip 64 on Tailorbird

[Open the frame viewer](Timing.html) · [Rebuild the image](../README.md#rebuild-from-the-release-image) · [Repeat the guest checks](../README.md#repeat-the-guest-checks)

![Postmaster at Sky Post](postmaster.png)

Each of the 20 accepted sessions booted a fresh disk overlay in headless [QEMU](runtime.log) with the bundled firmware, 1 GiB of memory, two virtual CPUs, software translation and a private Virtio Ethernet link. All runs used a 1280 × 800 desktop except the [second slide run](slide1080.log) at 1920 × 1080. Every serial capture includes the DHCP address 10.0.2.15. [Private transfer lab](../network/README.md). The [driver](../tests/guest.py) sent keyboard input through QMP and watched the game's serial status. It never set the position, clock or score. The [recheck](observations.log) matches reported states to the full compressed serial captures.

## What the bird did

| Run | Recorded result |
| --- | --- |
| [Flight](flight.log) | All four courses in order, with 9, 11, 13 and 7 crystals and no falls. [Finish](perfect.png) |
| [Momentum](act.log) | Forward speed rose from 38 to 42, 46 and 50 through three launches. Sprint reached 57 and long jump reached 67. |
| [Camera](camera.log) | Flapped with W + I + L + Z, reversed with A + J + K in flight, then braked and centred. [Up](look-up.png) · [Down](look-down.png) |
| [Night nest](nest.log) | Climbed all six Aerie shelves, hit both airborne targets and kept [Prism](prism.png) and [Nova](nova.png) on re-entry. |
| [Air mail](mail.log) | Caught [Paper Chase](paper.png), [Wind Express](express.png), [Snow Patrol](snow.png) and [Meteor Drop](delivered.png), then climbed to Sky Post in the same run. |
| [Bells](bells.log) | Reached the roof from the [west](roof.png) and [east](roof-east.png) balconies. |
| [Aurora](slide.log) | Turned the camera in flight, cleared both spinning jumps and all three hoops, then restored the saved clear at both desktop sizes. PNG encoding for the camera reversal now waits for the finish. [Gap](gap.png) |
| [Desktop](controls.log) | Checked focus loss, held keys, the [atlas](pause.png), camera distance, locked paintings and restart. |
| [Save slot](slot.log) | Reopened the game on the same desktop and loaded a checked record after starting a fresh unsaved attempt. |
| [Recovery](checkpoint.log) | Walked the two grass ramps, deliberately missed a landing after a checkpoint and finished with nine crystals and one fall. [Earlier driver stall](approach/README.md). |
| [Presentation](gutter.log) | Compared every pixel through three native-to-maximized round trips. |

Small images show the 640 × 360 game region from QEMU desktop captures. The atlas and continue screen use nearest-neighbour reduction of the maximized game region. The measurements do not establish physical keyboard rollover, monitor refresh, Windows performance or save persistence after closing the VM.

## Frame delivery

We ran the four timing scenarios one at a time. Other functional tests ran concurrently, so their frame counts and the extra [endurance windows](endurance.log) should stay separate from these results. Each row combines three disjoint windows with at least five seconds per window. FPS uses completed frames and the host monotonic clock. Gaps use successive compositor replies within a window. The [other seven windows](bench-pace.log) cover the default and maximized court and two Aerie views.

| Trial | Frames | Ticks | Seconds | FPS | p95 gap, ms | Worst, ms | Gaps over 25 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Moving double jumps with two camera axes](airtime-pace.log) | 911 | 911 | 15.197 | 59.945 | 17.11 | 26.485 | 1 / 908 |
| [Running with both camera axes](diagonal-pace.log) | 900 | 900 | 15.034 | 59.865 | 17.501 | 35.472 | 4 / 897 |
| [Running with a held turn](orbit-pace.log) | 900 | 900 | 15.018 | 59.926 | 17.857 | 33.812 | 1 / 897 |

[Airborne observations](airtime.log) include 11 takeoffs, 10 flaps and 190 successive sample intervals in which the bird stayed airborne while its position, yaw and pitch all changed. Samples arrive less often than rendered frames. The worst gaps show why a mean close to 60 FPS still allows visible hitches.

## Changing prompts and free pages

[The same guest](residency.log) stood still for 1,800 frames and turned continuously with L for another 1,800. A warm-up preceded each window. These figures describe the entire guest system. They cannot isolate application allocations or establish unlimited play time.

| Window | Frame boundaries | Free pages at start | At end | Decline |
| --- | ---: | ---: | ---: | ---: |
| Standing | 180–1980 | 197,459 | 197,458 | 1 |
| Yaw | 2100–3900 | 197,458 | 197,457 | 1 |

A separate [8 MB host test](plates.log) changed the on-screen instructions 4,096 times and compared cached pixels with freshly painted ones. Allocating a new surface at every change exhausted that budget in the control run.

## Verify these records

From the project root on Linux, run the following. The image digest identifies the expanded disk. The evidence checker also accepts the compressed release directly.

```sh
python3 -B os/tests/evidence.py
python3 -B os/tests/native.py Sunskip-64.iso.gz
sh os/tests/check-plates.sh
```

[Image hash](SHA256SUMS) · [Build checks](catalogue.log) · [Executable inspection](native.log) · [Keyboard mapping](input.log) · [Checkpoint format](slot-format.log)
