# Building the palace in Blender and running it in Tailorbird

## Field log · 30 December 2026 · UTC

### 19:38–19:40 | Installation and scope

Blender 4.3.2 is installed on the x86-64 Linux host. The editor and Python run there. The 91 MiB executable at /usr/bin/blender is a Linux ELF binary with interpreter /lib64/ld-linux-x86-64.so.2. The bundled Tailorbird 2.0 desktop uses Emperor EH02 programs. Its Shop accepts source from a boot catalogue with three entries, Focus, Convert and Tally. No Blender package, Linux ELF runtime or suitable graphics environment was found in this image. The machine architecture alone does not make these applications compatible. No native editor was installed. See the extracted store/index.json, lib/shop.txt and guide/3.txt in the rebuild directory.

### 19:41–19:43 | Link and data budgets

A private virtio Ethernet adapter received 10.0.2.15. The transfer trial used a dedicated virtual endpoint and no host listening port. The first 16,384-byte binary returned intact. The ordinary game remains playable without Blender or a network server.

A synthetic build against the original Sunskip sources showed that one 393,216-byte data declaration was rejected. Splitting the constants into 32 KiB pieces avoided that declaration problem. Five referenced pieces compiled to a 250,739-byte program, six exceeded the combined program size. This is an observed Humboldt build constraint on this path, not a polygon limit in Heliograph. Actual indexed model storage is 12 header bytes plus 9 per vertex and 6 per triangle. A change of flat paint can require a duplicate vertex at the same position.

### 19:44–19:47 | Controls

The original disk with the isolated adapter produced 900 running orbit frames in 15.025 s. Airborne dual-axis trials measured 55.590, 59.864 and 59.955 FPS with the adapter and 59.959 and 59.942 without it. The slowest sample was first. The two repeats do not isolate a repeatable network penalty. QEMU software translation, scheduling and competing jobs are possible confounds.

The guest requested a trial mesh. Blender ran on the host in response, opened an authored scene and exported geometry. The 2,652-byte trial matched the guest digest and readback. A changed byte failed the comparison. This was a transport fixture, separate from the final art and the game's offline renderer.

## Technical references

- [Blender export notes](https://docs.blender.org/manual/nb/3.6/addons/import_export/scene_gltf2.html) explain triangulation and vertex splits. Sunskip exports Heliograph's own packed format.
- [Godot mesh level of detail](https://docs.godotengine.org/en/latest/tutorials/3d/mesh_lod.html) describes the visual and geometry tradeoff.
- [Frame pacing](https://developer.android.com/games/sdk/frame-pacing) motivates counting uneven intervals alongside throughput. Here a receipt is a guest compositor response. It cannot measure the physical monitor.
- [Insomniac's art retrospective](https://www.gamedeveloper.com/art/lessons-in-color-theory-for-i-spyro-the-dragon-i-) informed the use of color, silhouette and long views.
- [Nintendo's discussion of movement](https://iwataasks.nintendo.com/interviews/wii/super_mario_galaxy/3/1/) informed the open stretches and steering tests.


### 19:48–19:52 | Integration

The editable Concert of Swallows scene supplies the centre, west and east architecture. The artist reopened it and exported indexed meshes for each detail level. The host packer splits the exact byte streams into Humboldt constants of at most 32 KiB each. The game calls helio_validate once per part on creation. The foreground wall, painting reliefs, sky weir, side foliage, slopes and bird are separate procedural meshes.

The first trial paired 990 gameplay triangles with 2,910 title triangles for the imported portion. It compiled to 160,925 HB03 bytes and 1,032,976 EH02 bytes. This was a feasibility build. The artist then changed topology and rooftop detail. Only the chosen meshes enter the final executable.

### 19:53–19:57 | Controlling for polygon count

The revised meshes used 890, 2,130 and 6,128 triangles across the three buildings. Each test disk used one level throughout. No other scene input varied among those three builds. Each guest ran three five-second running orbit windows. Trial order was low, medium, high, high, medium, low. Samples include desktop and game work in QEMU TCG. The associated [observations](measure/tiers) are retained. No alternate disks ship.

Throughput remained close to the game clock in all six runs. More detail increased the active work per frame, while the single worst gap occurred in a low-detail run. Six trials on a shared host cannot identify the cause of a particular long frame. The medium level keeps windows, flags, crest and balcony arches in motion. The title panorama uses full detail. The desktop size and internal render size are different measurements.

### 19:57 | Occlusion and movement

Depth-write tests found that crest jewels could block the bird in a grazing view. We moved the relief toward the wall. A low side view could look through the foundation toward the player, so the skirt now cuts away near the lens. The first proposed weir bounds excluded some vertices and were enlarged. These were mistakes in scene layout and visibility tests. We found no reason to attribute them to the triangle rasterizer.

The new sloping lawns also exposed a contact problem. A sprint jump could fall through a surface that rose during the last horizontal step. The repair considers the change in ground height and clamps before landing. Regression tests exercise 348 side trips and 218 Aerie approaches using actual input sequences.

### 19:58–20:01 | Which data actually reached Tailorbird?

The release contains 239,721 bytes of game bytecode. Its native EH02 executable occupies 1,056,964 bytes. The [catalogue rebuild](../os/evidence/catalogue.log) and [binary inspection](logs/chunks.log) address different questions. The rebuild reproduced the full ISO. Inspection found every packed mesh block exactly once in the game bytecode, including the parts larger than 32 KiB. Passing this test alone would not establish that the game draws the geometry. The render and visibility tests below check the other end.

On the final disk the guest requested the centre building from the private service at 10.0.2.4. Host Blender reopened Concert.blend and exported the Gallery centre in 1.220 s including startup. The guest returned the same 16,680 bytes. See the [transfer receipt](../os/network/evidence/receipt.txt) and [replication procedure](../os/network/README.md). The request demonstrates file exchange with a live editor process on Linux. The guest game always renders the compiled-in assets. Nothing is downloaded at startup. The 1.220 s is a single export observation including process startup and should never be charged against rendering a frame.

### 20:01–20:04 | Isolated guest timing

The final build ran four timing protocols without the host rendering jobs. Running around the court with E held produced 900 acknowledged frames in 15.018450 s. The median active time was 8.485 ms. A 33.812 ms gap between compositor responses was the longest in this sample. Airborne steering with both camera axes produced 911 frames in 15.197318 s. These figures apply to the entire game on this virtual machine, including simulation and desktop presentation. They cannot be used as Blender benchmarks.

### 20:04–20:07 | Playback and negative checks

Reopening the source, rebuilding it from the modelling script and re-exporting passed. The isolated Heliograph turntable agreed with the reference renderer on 72 colour and depth captures. Its counters cover 2,160 views sampled across three meshes and two widths. In the full game, the 640-wide host flight batches came to 2.061, 2.133 and 2.546 ms per frame in order of increasing detail. The corresponding peaks were 6,548, 7,788 and 11,786 submitted triangles. These are separate batch medians, including initialization, running amidst other jobs. Some 320-wide results even reverse order. Treat the exact triangle counts as repeatable, the timing differences as observations.

At the two sloped gardens, the same approach and wingbeat grid yielded 258 bell landings per side in 690 trials. The late wingbeat control misses on both sides. Bell flags can survive a return to court, so [the test](../tests/check-gardens.sh) measures the actual landing platform. The controller probe likewise uses guest state. Both add evidence about the playable scene beyond the static model check.

### 20:07–20:09 | A slower path on the desktop

A 25.33 s desktop recording showed the title moving more slowly than the playable court. Recording itself can interfere with timing. We repeated the observation without a movie recorder. The first attempt to evaluate the small window exposed a test problem. It required a quarter of the 1280 × 800 desktop to change. That is 256,000 pixels, larger than the entire 230,400-pixel picture. The windowed probe now compares against a quarter of the actual picture. No game code changed.

The first draft also pooled three seconds of a stationary shot with the moving panorama in the preliminary builds. Their camera begins at tick 420. The final camera begins at 180. We reduced the comparison to the period between idle reports 15 and 28, roughly 7.5 to 14 seconds. This avoids the static lead-in on all disks. The camera paths differ between the two generations, so each comparison stays within its own generation.

### 20:09–20:13 | Presentation cost

Each pair below uses the same final image, on a 1280 × 800 desktop. The camera is moving. Measurements use the guest clock and complete frame starts. Each title sample covers roughly 6.5 seconds. Mean draw time covers the whole sk_frame function. It includes the sky, HUD and memory copies.

| Window | Run | FPS | Draw ms | Presentation ms | Mean active ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Original | A | 46.01 | 18.77 | 2.62 | 21.48 |
| Original | B | 44.53 | 19.10 | 2.97 | 22.17 |
| Maximized | A | 33.33 | 21.20 | 8.38 | 29.71 |
| Maximized | B | 35.81 | 19.95 | 7.58 | 27.64 |

Drawing alone exceeded the 16.67 ms budget in these samples. The display service also took longer to return when maximized. A compositor receipt of 2 indicates its fast copy path. The game has a separate direct surface optimization which the title does not use. Receipt codes cannot establish that both optimizations ran. The actual monitor refresh and GPU performance on a physical machine are unmeasured.

### 20:14–20:16 | Which change helped?

Two disposable controls started from the final source and image. Each kept the new camera and ran twice in the original window. The first selected Gallery in place of Festival while preserving the 640 × 360 path. The second kept Festival and switched to the gameplay renderer. This path uses a 320 × 180 world, a simpler sky and different copying and expansion work. The interface remains 640 × 360.

| Title control | Imported triangles | FPS, A / B | Mean draw ms, A / B | Gaps above 25 ms, A / B |
| --- | ---: | ---: | ---: | ---: |
| Gallery, full resolution | 2,130 | 48.56 / 48.17 | 17.13 / 17.26 | 46 / 37 |
| Festival, gameplay path | 6,128 | 60.00 / 60.00 | 9.33 / 9.40 | 24 / 18 |

The cheaper path made the larger difference. These trials do not separate fill rate from sky work, copying and cache traffic. They do rule out the claim that 6,128 imported triangles alone prevent a 60 FPS average here. Even on the quicker path some intervals exceeded 25 ms. The shipped disk retains the detailed title as a place to inspect the model. Both experimental controls stopped after checking the panorama and transition into play. Neither was campaign-tested or included as a second game.

The [interactive comparison](Sunskip-64-Studio.html) and [23-run CSV](measure/costs.csv) distinguish title, preliminary orbit and final gameplay. For a deliberately extreme geometry load, [Flight Recorder](load/Flight-Recorder.html) shows 1,024 additional animated bird draws with a peak of 477,888 submitted triangles. That Linux batch took 30.44 ms per frame at 320 wide and 59.46 ms at 640 wide. This stress workload includes per-instance setup and overdraw. It is unsuitable for estimating the cost of a single palace mesh.

### Repeat the analysis

Run from the extracted game root on x86-64 Linux. The cost recount uses Python. The turntable page build uses the shipped Heliograph host runner and FFmpeg. Fresh title trials require QEMU. Use a new destination for each command.

```sh
python3 -B review/costs.py > ../fresh.csv
cmp ../fresh.csv review/measure/costs.csv
python3 -B review/studio.py --check
node tests/studio.cjs
python3 -B review/title.py ../fresh-title
python3 -B review/title.py ../fresh-controls --controls
python3 -B tools/tiers.py ../fresh-batches
```

The page check compares exact embedded PNG bytes and can vary with the FFmpeg build. The six preliminary disks are not included. Their serial observations are retained for recounting. The title script uses fresh temporary directories and discards experimental disks. In the host detail CSV the first two counters called submitted and checked correspond to Heliograph's source and submitted. They agree on every row in this recording. A counter can record a draw that never changes a visible pixel.

### 20:17–20:18 | A full-size transfer

We repeated the private Ethernet test on three fresh boots. The larger centre mesh returned 46,044 bytes. The full Festival assembly returned all 109,461 bytes with both stored and newly exported assets. When the guest asked for the full export, Blender on Linux rebuilt all nine parts and the server selected three. Host startup and export took 1.368 s in that run. The complete [receipts and reproduction steps](transfer/README.md) name the ordering of the meshes. This order differs from the turntable bundle, so their concatenated hashes also differ. The individual component bytes match.

No transfer failure appeared at these sizes. This is a lower bound on a successful transfer, with no measurement of sustainable throughput. We have no evidence that networking limits the game. Its renderer reads compiled data. The installation obstacle remains application compatibility in this Tailorbird image.
