# Sunskip 64 in Tailorbird OS

## Enter the Sun Court

Open the desktop menu with **Super**, type **sunskip**, and press **Enter**. The default window is fastest. Maximize with **Super + Up**. **Super + Down** restores the small window. **Esc** closes the game. The **Heliograph** laboratory is a separate menu entry in this build.

Press **Enter** for a new run. Move left for **Aerie Pass** or right for **Aurora Chute**. Walk toward your painting and jump into the canvas. Finishing Aerie opens the central **Rime Crown** painting. Clear all three, then press Enter while standing in the court to face **Starfall Vault** behind you.

At the windy gap in Rime Crown, stand on the launch marker and press Enter. Run with W and V, jump, release Space and then press Q and Space together near the apex. Keep W and V held as you steer onto the ice. On the Chute, use A and D to slalom, S to brake and W or V for speed. Accelerate before the broken spans and jump just before the edges.

| Action | Controls |
| --- | --- |
| Move relative to the camera | WASD or arrow keys |
| Jump, then flap | Space or Z, release between taps |
| Sprint and long jump | Hold V while running, then jump |
| High jump | From standing, hold V before pressing jump |
| Dive | Press V in the air while moving |
| Chain three jumps | Land without flapping, then jump again within 12 ticks. Repeat on the second landing. |
| Look left or right continuously | J or L |
| Look up or down continuously | I or K |
| Sweep diagonally | Hold one key from each camera pair while moving and jumping |
| Orbit by 45 degrees or keep turning | Tap or hold Q or E |
| Face the next landing while grounded | Enter |
| Cycle three camera distances | C |
| Open or close the palace atlas | P |
| Rotate the atlas or change its projection | Q and E, then C for top, tilt or side |
| Restart the current world | R |
| Return to the court without banking the current attempt | X |
| Save the current court run | F in the active court |
| Continue a saved run | L on the title screen |

### Try a moving double jump

In the court, hold W, jump, release Space, then press I, L and Z together. The second wingbeat lifts the bird while the view climbs and turns right. Keep moving and change to A, J and K before landing. Press Enter on the ground to centre the view. A quick second tap keeps part of the remaining rise. Flapping near the apex reaches higher. For the three-jump chain, save your flap for the third jump.

If you keep running through a landing, jump again while the rebound prompt is visible. Three successive launches raise your forward speed from 38 to 42, 46 and 50 world units per tick. Release movement to let go of that bonus. A sprint reaches 57 and a long jump with V and W held reaches 67 along the forward axis.

On Aerie Pass, turn around at the start to find the first three high shelves. Land on them in order. Watch the reticle on the second shelf. While jumping toward the third, steer and turn both camera axes through the gold target on the first rise, then through the blue target after flapping. A second set of three shelves rewards the chained jump. A full [keyboard trace](evidence/nest.log) records one route.

Aurora Chute has three hoops on the main line. Jump a little before each one. At the broken spans, press Q or E in the air to start a spin. Finish the rotation and land cleanly. The IJKL camera can turn in the air without triggering a trick. Press Enter to return to the downhill view. The steep track limits how far the camera can tilt toward the horizon.

### Deliver the mail

Follow the paper swift through the court. Walk through its first position, jump for the next two and spend a flap on the last. On Aerie Pass, take the west spur from the second crystal and catch three birds in the air within 4½ seconds of the first catch. Rime Crown asks for three landings, including a moving ferry. In Starfall Vault, run diagonally off the seventh ledge through the rings and land on the lower purple platform without flapping.

For a view from above, ring either balcony bell. Turn inward and fly up to the three higher perches. Both branches lead to Sky Post. The four postmarks and the rooftop visit together earn the Postmaster title.

## One private checkpoint

**F replaces the current slot.** Starting a new game with Enter leaves the previous save intact until you save again. A successful write displays **Court saved**. Return to the title by closing and reopening Sunskip. **L** restores the visited worlds, best crystal counts on completed courses, camera distance, elapsed run ticks and accumulated falls. The bird starts at the court entrance. Midair movement, the viewing angle, side chimes, postmarks, nest rewards and unfinished attempts stay out of the slot.

The game asks the desktop for its per-application record through `KEEP` and `KEPT_`. The desktop chooses the record name. The launcher grants Sunskip only the single-instance flag, with no general file access. The supplied VM uses a temporary disk overlay. **Quit and reopen the game in the same desktop to continue. Closing QEMU discards this session, including the checkpoint.** Persistence on installed hardware was not tested.

Each `SUNKEEP1` record is 32 bytes. Course flags follow painting positions. An Aurora-only run uses mask 4, Aerie plus Aurora uses 5, and all four clears use 23. The slide split, control state and per-attempt awards do not persist. The reader checks its version, length, damage check, unlock order, per-world limits, lens index, clock and falls. The damage check is for accidental changes. Before writing, the game compares the latest value with the one read at launch or after its previous successful write. It reads the bytes back before announcing success. The desktop uses the same empty response for an absent record and a failed read. Two consecutive failed reads could appear to be an empty slot. A malformed nonempty record blocks overwriting. A readback error leaves the final on-disk state uncertain.

## Boot

Run `sh Play.sh` on Linux or use the equivalent command below beside `Sunskip-64.iso` with QEMU. A matching [OVMF 4M firmware pair](../firmware/README.txt) is included. Windows users can run `Play.cmd`. Both launchers attach the image as a virtual disk. The included tests used the Linux host.

```sh
python3 -B prepare.py
sha256sum -c os/evidence/SHA256SUMS
OVMF=firmware
qemu-system-x86_64 -machine q35 -m 1024 -smp 2 -accel tcg,thread=multi -cpu max \
  -drive if=pflash,format=raw,readonly=on,file="$OVMF/OVMF_CODE_4M.fd" \
  -drive if=pflash,format=raw,snapshot=on,file="$OVMF/OVMF_VARS_4M.fd" \
  -drive if=none,id=d0,format=raw,snapshot=on,file=Sunskip-64.iso \
  -device virtio-blk-pci,drive=d0,bootindex=0 \
  -vga none -device VGA,edid=on,xres=1280,yres=800,vgamem_mb=64 \
  -netdev user,id=lan,restrict=on,ipv6=off -device virtio-net-pci,netdev=lan,romfile= -serial stdio
```

The virtual Ethernet link is private. The [Blender transfer test](network/README.md) runs the same image with two additional local endpoints and checks the returned mesh.

## Rebuild from the release image

From the release root on x86-64 Linux, run the following with Python 3.8 or later. Choose a fresh output directory. The release carries its own system builder, kernel, Hall, source catalogue and Humboldt runner.

```sh
python3 -B os/refresh.py Sunskip-64.iso.gz ../sunskip-refresh
(cd ../sunskip-refresh && sha256sum -c SHA256SUMS)
gzip -dc Sunskip-64.iso.gz | cmp - ../sunskip-refresh/Sunskip-64.iso
```

The last command checks an unedited build. Omit it after changing the game. You can also supply the uncompressed disk to `refresh.py`. The script checks the original image digest against [SHA256SUMS](evidence/SHA256SUMS), reconstructs the disk byte for byte, then stages the local game, launcher entry, icon and desktop controls. It compares the new game and desktop with independent compilations and checks that unrelated catalogue records stayed intact. Two shortened reference files test mismatch detection. See the [catalogue log](evidence/catalogue.log).

## Rebuild from upstream sources

Run the following from the source root on x86-64 Linux. Use new directories for each output. The build uses Git, a POSIX shell, GNU tar and coreutils, and the Humboldt executable in the pinned checkout. The three archives are read from Git at the revisions below. Local edits in those dependencies are ignored.

```sh
git clone https://github.com/KirtusJ/Tailorbird-OS.git ../tailorbird
git -C ../tailorbird checkout 8af82692479d54d6aa11be3a46fb4cc280439885
git clone https://github.com/KirtusJ/Humboldt.git ../humboldt
git -C ../humboldt checkout 32e42db79d6a222f8ee434e8cf417022855d6b6c
git clone --branch compiled https://github.com/KirtusJ/Canary.git ../canary
git -C ../canary checkout 40454ed08d8c0da3f647e7894f0ff05c27acad36
sh os/build.sh ../tailorbird ../humboldt ../canary ../sunskip-build
(cd ../sunskip-build/sunskip && sha256sum -c SHA256SUMS)
```

The playable image is `../sunskip-build/sunskip/Sunskip-64.iso`. The intermediate `os/made.iso` holds the Heliograph base. After editing the game, reuse the base with this command.

```sh
sh os/repack.sh ../sunskip-build ../sunskip-next
(cd ../sunskip-next && sha256sum -c SHA256SUMS)
```

`build.sh` compiles the OS kernel and the Hall with the Canary Heliograph renderer. `repack.sh` checks selected base hashes, stages the game in a fresh copy, and runs Tailorbird's image builder. It embeds the Humboldt sources alongside compiled code. `verify.txt` reads the EFI catalogue, checks two forms of the game against a separate compilation, checks the staged libraries, screen source, pack, icon and manifests, and confirms the laboratory is still installed. The game calls the same Hall as the lab. No alternate host renderer is needed inside the guest.

## How a frame reaches the desktop

`overlay.txt` applies exact replacements to the pinned desktop. `keys.txt` tracks 24 physical keys per opted-in window, suppresses repeats and delivers matching releases to the focused window. Sunskip chooses window flag 128. The guest drains up to 23 more events per key batch so a chord can reach one frame. Releasing A while holding Left keeps motion active. A quick tap lasts at least one simulation update. A held L used to load the save is suppressed until release. A new L press in play turns the camera right. Losing focus clears held inputs and suspends play.

`sunskip.txt` schedules the next update from the outstanding fraction of a 60 Hz tick. At native size the scheduler keeps up to three outstanding poses over at most six draws, then catches up. This lets the renderer recover distinct animation steps after short interruptions. Early native renders wait until 3.7 ms before the next update, reserving time for the compositor. A late frame can advance up to ten simulation steps. Longer stalls slow game time. Physics ticks, completed application frames and monitor refreshes are three separate quantities.

During play Heliograph rasterizes the world at 320 × 180, expands to 640 × 360 and draws the interface there. The default 640 × 376 client leaves eight pixels above and below the image, clear of the rounded frame. The 640 × 360 image sits in a packed slice of the window's own shared picture. In a maximized 1280 × 800 desktop the same slice expands to 1280 × 720 in the compositor. At other sizes the application preserves the aspect ratio and uses the ordinary screen pitch. Integer zooms preserve pixel edges.

The display service checks the owner and fast-path conditions before copying. A focused, opaque and entirely visible rectangle can update the desktop backing image, framebuffer and pointer immediately. Damage, occlusion, rounded edges, session state or colour conversion trigger ordinary composition. For a doubled client, a reusable private screen buffer supplies the full-size image when normal clipping and decoration are needed. The application receives no direct framebuffer access.

### Reusing the text panels

Humboldt keeps values placed in long-lived lists. The HUD reserves five surfaces and overwrites their pixels when a hint, score or portal name changes. A dynamically generated caption is copied into its slot alongside the pixels. This bounds the reusable pixel storage to 360,960 bytes across the five slots. `sh os/tests/check-plates.sh` compares fresh and cached frames 4,096 times within an 8 MB Humboldt memory limit. A temporary build that allocates a fresh surface on each change must exceed that same limit.

### Measuring performance

The driver reads serial observations across a window of at least five seconds and measures elapsed time using the host monotonic clock. The orbit test holds W and E together. The diagonal and airborne tests hold W and L while alternating I and K. The game sends its frame number before drawing. Successive observations bracket completed frames. `pace.py` requires an acknowledgement for each measured frame. Code 2 means the visible rectangle reached the framebuffer through the direct copy. Code 1 means a normal composite and flush. Code 0, used for fresh layouts and unacknowledged frames, fails a timed window.

`SKTIME` batches twelve rows, ending at the frame index printed after the tag. Each row gives the microseconds since the preceding start, simulation and input time inside the frame, `sk_frame` duration, presentation duration, acknowledgement code, gap since the preceding compositor return and hold time between drawing and presentation. `pace.py` reports nearest-rank percentiles. Start gaps include any sleeping, event waiting, serial output and scheduling delay. Receipt gaps use only adjacent compositor returns within the timed window. Active cost sums simulation, rendering and presentation per frame. The first row of work in a window corresponds to the first observed index. Its start gap belongs to the preceding interval. A 25 ms gap is 1½ frame periods. Tight 16.667 ms comparisons also count small clock variations. QEMU runs headless in these tests. Host contention changes the results and physical display refresh remains unmeasured.

## Repeat the guest checks

Run the commands below from the release root. Each invocation creates a fresh directory and boots an isolated QEMU session. Python 3 and Pillow are required for screenshots. The optional film mode uses FFmpeg with libx264. The commands below use the expanded disk. The driver also accepts the .gz file and writes an expanded copy into each test directory. The driver defaults to the bundled firmware. Override OVMF to test another pair.

```sh
export OVMF=firmware
for mode in bench orbit diagonal airtime camera gutter controls act checkpoint flight nest slide bells slot idle lab endurance residency mail
do
    python3 -B os/tests/guest.py Sunskip-64.iso "../check-$mode" "$mode" > "../check-$mode.log"
done
python3 -B os/tests/pace.py ../check-bench.log ../check-bench/serial.log
python3 -B os/tests/pace.py ../check-orbit.log ../check-orbit/serial.log
python3 -B os/tests/pace.py ../check-diagonal.log ../check-diagonal/serial.log
python3 -B os/tests/pace.py ../check-airtime.log ../check-airtime/serial.log
```

* **controls** checks orbit, camera-relative movement, all zooms, overlapping keys, desktop focus loss, a locked canvas, a successful crossing, atlas rotation, jump, flap, restart and court return. It compares map pixels after a full pitch cycle and a turn followed by its inverse. The player position, velocity, floor, camera, game time and scores must remain unchanged while viewing the atlas.
* **checkpoint** deliberately misses a landing after the Aerie flag, checks that collected crystals survive, then clears the course.
* **flight** reads serial motion observations to time ordinary keyboard events for all four worlds. The script has no entry point to alter the level, clock or score. It follows each moving platform's reported target. Input delivery can vary with emulator speed.
* **bells** rings both chimes and reaches the roof from the west and east balconies.
* **mail** catches all four swifts, then climbs to Sky Post in the same session. It leaves and re-enters courses between deliveries.
* **residency** samples free system pages during 1,800 frames standing still and 1,800 frames turning with L. Both windows run on one desktop with a warm-up before each measurement. The test rejects a range above 32 pages in either window.
* **idle** checks the wide title view after 29 idle reports, verifies that the bird and run clock remain still, then starts a new run.
* **slot** uses two explicit saves, closes the app, starts fresh without saving, then reopens and loads the earlier clear. It enters the unlocked painting.
* **lab** opens the Heliograph laboratory next to Sunskip, changes the scene and angle, and returns to the game after releasing a held direction while it was inactive.
* **bench** measures stationary and running orbits in the default and maximized windows, then the opening view and a camera sweep on Aerie Pass.
* **orbit** measures three consecutive windows of sustained running and turning in the default client.
* **diagonal** measures three five-second windows while holding W and L. The driver switches between I and K based on observed pitch. Every window requires both angles and position to change.
* **airtime** adds repeated jumps and midair flaps to the diagonal test. It checks actual changes in position and both angles between airborne samples.
* **camera** changes both camera axes during the second takeoff, reverses them in flight and tests braking, centring and release.
* **nest** climbs all six Aerie shelves. It checks the two prism targets on the way to the third shelf, a chained jump to the last shelf and re-entry with the rewards retained.
* **gutter** maximizes and restores three times while paused. On the default desktop it checks every 2× image pixel against a nearest-neighbour reference.
* **act** checks a rapid wingbeat with an airborne steering reversal, the three-jump chain, sprint, long jump with an airborne turn, high jump and dive.
* **slide** enters Aurora Chute first, turns both axes in a jump, collects 13 crystals and three hoops, completes two gap spins, then saves that progression and reopens the game.
* **endurance** repeats running, orbiting and course entry three times, then saves and reloads. A periodic diagnostic reports system-wide free pages. The game does not request process-list access.
* **repeat** makes 40 round trips to Aerie Pass and then saves and reloads. Set `SUNSKIP_VISITS` to an integer from 1 through 100 to change the count.
* **film** records a continuous silent desktop session in `sunskip.mp4` at 30 output frames per second. It samples QEMU's desktop through QMP and holds the most recent frame when a sample is late. The host capture adds load.

Set `SUNSKIP_DISPLAY=1024x768` or `SUNSKIP_DISPLAY=1920x1080` for the alternate desktop checks. The default is 1280 × 800.

After a full source build, repeat the source, catalogue and module checks using Python 3, iced-x86 1.21.0, NumPy, Pillow, cairocffi and Cairo.

```sh
sh os/tests/review.sh ../sunskip-build ../sunskip-build/sunskip ../image-review
```

The [guest evidence](evidence/README.md) lists tests actually run against the packaged disk. The native decoder also supports GNU objdump if iced-x86 is absent.

## Origins

The [Tailorbird notices](notices/NOTICES.md) accompany the image. Paths to upstream scripts in that document refer to the [pinned source tree](https://github.com/KirtusJ/Tailorbird-OS/tree/8af82692479d54d6aa11be3a46fb4cc280439885). The [upstream README](https://github.com/KirtusJ/Tailorbird-OS/blob/8af82692479d54d6aa11be3a46fb4cc280439885/README.md) describes its earlier MIT components and indicates that new Tailorbird code has no assigned license. The image contains the stock desktop applications and no bundled language model. The [Heliograph origin and license notes](../Heliograph/notices/Origin.md) identify the renderer and laboratory materials included here.
