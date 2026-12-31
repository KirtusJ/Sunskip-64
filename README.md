# Sunskip 64 · Palace

A little golden canary, a palace above the clouds and four paintings you can jump through. Run up the ridge, race the aurora and look behind the starting line. Some of the best jumps take you away from the finish.

![Concert of Swallows above the gallery](review/Palace.png)

[Palace catalogue](CATALOGUE.md) · [Publication review](review/publication/README.md) · [Illustrated guide](Play.html) · [Movement notes](tests/MOTION.md) · [Measured results](review/Review.md)

## Choose how to play

| Edition | Start from the repository root | What runs |
| --- | --- | --- |
| [Palace](#take-off) · original | `sh Play.sh` or `Play.cmd` | One player in Tailorbird OS through QEMU |
| [Palace Duet](multiplayer/README.md) · two players | `sh multiplayer/Play.sh` | One Linux host and two WebGL 2 browsers sharing a campaign |

For Duet, create a room in the first window and enter the six-character code in the second. [Watch both Firefox windows](multiplayer/review/Firefox.mp4) · [Try the network lab](multiplayer/TESTING.md)

## Take off

1. Clone this repository or extract the entire [source ZIP](https://github.com/KirtusJ/Sunskip-64/archive/refs/heads/main.zip) to a writable folder. Install QEMU for x86-64 and Python 3.9 or newer. The matching [UEFI firmware](firmware/README.txt) is included.
2. Run **Play.cmd** on Windows or **sh Play.sh** on Linux. The launcher verifies the disk and expands it on first use. If needed, set `QEMU` to the full path of your QEMU executable.
3. In Tailorbird OS, open **Menu**, type **Sunskip** and press **Enter**. Press **Enter** once more to start. The original window keeps display work down. The opening panorama renders at higher resolution and runs more slowly than play. **Super + Up** maximizes and **Super + Down** restores.
4. Hold **A + W** until you line up with the green carpet. Release **A** and keep **W** held. When you reach the frame, tap **Space** while moving into it. Follow the green ramp. At the second crystal, turn right for the ferry or left for the first delivery.

Tailorbird receives a private Ethernet address. The launcher gives it no Internet route. The game uses the local disk. **F** in Sun Court replaces one manual save. **L** at the title restores it. You can close and reopen the game inside the guest. Closing QEMU discards the entire session, including the save. Postmarks, bells and companions last until you close the game.

Open **Play.html** locally in a browser for the field guide. The HTML pages and movies work offline. The original Palace game runs in Tailorbird OS. Palace Duet uses its own browser client and server.

## From the orchard to the bell

Stay on the title screen to watch the camera pull back over the Concert of Swallows. During play, press **C** once from the default lens, then hold **I** to take in the arcade, the western swallow vane and the observatory to the east. Hold **J** or **L** to turn toward the aqueduct behind the gallery. Cycle **C** twice to return to the regular chase distance.

For a different route to Sky Post, run up the green slope on the left or the turquoise slope on the right. Follow the high edge toward the palace. Stop on the line of gold chevrons and press **Enter** to face the bell. Take a short run with **W + V**, tap **Space** for a long jump and tap again just before the apex. Release forward as you touch down. The original stepping route still works if you miss.

Aerie Pass opens with a longer meadow. Use the grass as a runway. Turn the camera while you bank. A quick correction keeps the long jump's forward speed. Reverse hard if you need to brake.

## Two hands on the controls

| Keyboard | Action |
| --- | --- |
| WASD or arrows | Move relative to the camera. Hold V to sprint |
| Space or Z | Jump. Release and tap again for one midair wingbeat |
| J / L and I / K | Orbit continuously and look up or down. Combine both axes while steering |
| Q / E, C | Turn in 45° steps or hold to orbit. C cycles three lens distances |
| V + Space | Forward run-up for a long jump, or stand still for a somersault |
| V in flight | Dive while a wingbeat remains |
| Enter | Face the next landing when grounded. Return from a score card |
| P | Pause and inspect the map. Turn it with Q / E and tilt with C |
| R / X | Retry or return to court. Unbanked crystals are lost |
| Esc | Close the game |

**Try this on the sun mosaic.** Run, jump and keep the wingbeat in reserve. Tap jump again within 12 ticks of landing. Repeat for a higher third jump, then flap at its crest. Each moving launch builds speed. Let off the stick sooner than you think on the way down.

For a controller run `python PlayPad.py` on Windows with XInput or `python3 PlayPad.py` on Linux with a mapped SDL2 controller. Open the game, then press Start with both sticks centred. The left stick moves and the right looks. Right bumper jumps so your thumb can stay on the camera. B or right trigger acts, X zooms, Y pauses. Back disarms. The adapter sends digital holds, with different thresholds to engage and release. Linux virtual hardware has been tested. Native Windows and physical devices remain unverified.

## The paintings

| [Aerie Pass](os/evidence/course1.png) · 9 | [Rime Crown](os/evidence/course2.png) · 11 |
| --- | --- |
| ![Green switchback](os/evidence/course1.png) | ![Ice crossing](os/evidence/course2.png) |
| Follow the balloons. The west cliff has a wall kick shortcut. | Work round the ice bowl, then jump back across it. A trail below the gap offers a second chance. |
| **Aurora Chute · 13** | **Starfall Vault · 7** |
| ![Aurora ice track](os/evidence/course3.png) | ![The Vault](os/evidence/course5.png) |
| Lean into the copper inlays. Charge a carve with S + V and a direction, then release S. | Turn around in the courtyard after clearing the first three worlds. The moon painting opens onto a vertical loop. |

The left and right paintings are open from the start. Finish Aerie to unlock Rime. The highest crystal count you finish each painting with is banked, so you can revisit any world for missing crystals. Forty earn the Sun Crown.

<details><summary><strong>Air Mail · four postmarks and the roof</strong></summary>

The courier appears on radar as a tiny envelope. Gold is higher, blue is lower and white is close to your level. These routes are optional.

* **Paper Chase** starts to the right of the sun mosaic. Follow the swift across the plaza, then flap back over the starting mat.
* **Wind Express** starts west of Aerie’s second crystal. Tag the swift in the air three times in 4.5 seconds.
* **Snow Patrol** begins in the hollow on Rime. Land on the west ferry and the blue shelf to escort the lost swift home.
* **Meteor Drop** starts on the Vault’s last spring. Look down, sprint off diagonally, pass through both rings without flapping and land on violet.

Climb either bell balcony, look inward and flap to the first giant letter. Both routes converge at **Sky Post**. Reach the roof with four stamps to launch the full fleet.

![Postmaster at Sky Post](os/evidence/postmaster.png)

</details>

<details><summary><strong>Night nests, prisms and lanterns</strong></summary>

Look behind Aerie’s start, back-right on Rime and back-left in the Vault. Land on three pink-edged shelves in sequence for an egg. For a Prism, steer, pan and tilt up to frame the gold star on the last flight, then flap and tilt down to frame the second. Continue across the blue ledges with a triple jump and late wingbeat for a Nova.

On Aurora, light the lodge, clock and mill on one ride to unlock twin kites. Hold S + V while leaning for ten grounded ticks. Stay on the copper inlay until the window lights, then release S to rush ahead. Take the sides in order, right, left, right. [The slide guide](tests/Aurora.md) also covers the Sun Bridge and speed medals.

</details>

## Study a run

Open these pages from the extracted folder. The embedded replays are silent host renders with 60 simulation steps per second.

| Page | What to try |
| --- | --- |
| [Flight School](school/Flight-School.html) | Seek to any of 54 arrivals or change the takeoff, steering and flap timing in [1,197 wind trials](school/Flight-School.html#wind) |
| [Stick Lab](school/Stick-Lab.html) | Step through the simultaneous movement, yaw, pitch and jump inputs in six runs |
| [Flight Atlas](tests/Flight-Atlas.html) and [Aurora Atlas](tests/Aurora-Atlas.html) | Inspect the measured routes, heights and optional branches |
| [Palace study](review/Sunskip-64-Studio.html) | Compare the three models at 12 angles and inspect frame costs on the guest |
| [Flight Recorder](review/load/Flight-Recorder.html) | Inspect the actual draw counters and compare two rendering resolutions with synthetic load |
| [Guest timing](os/evidence/Timing.html) | Check measured frame intervals while orbiting, moving and jumping in Tailorbird OS |
| [Lattice evidence](review/Board.html) | Trace the review conclusions back to their dependencies |

## Palace study

[Interactive palace study](review/Sunskip-64-Studio.html) · [Integration log](review/Blender.md) · [Model and measurements](art/README.md) · [Private network test](os/network/README.md) · [Independent review](review/Review.md)

The [Blender scene](art/Concert.blend) contains editable models of the main dome and both arcades. Blender 4.3.2 ran on Linux. The Tailorbird guest can request a fresh export from that host in a separate test. During ordinary play Heliograph renders the indexed geometry from the local game. No Blender installation or server is needed to play.

For the geometry comparison, run `python3 -B tools/tiers.py ../new-mesh-run` from this folder on x86-64 Linux. For the in-guest round trip, follow the [network experiment](os/network/README.md).

## Inside the game

[Humboldt](game/sun.txt) runs the motion, camera, character, world and HUD. [Heliograph](Heliograph/core/render.txt) uses Canary to transform, clip, depth-test and rasterize 3D triangles. The x86-64 guest renders gameplay at 320 × 180, expands it to 640 × 360 and draws the HUD at the larger size. The game is silent.

On x86-64 Linux, use Bash, Python 3.9+ and GNU checksum tools. ZIP extractors may drop executable bits. Run these commands from the repository root.

```sh
chmod +x tools/helio tools/reference
sh Verify.sh
sh tests/check-stick-world.sh 8
sh tests/check-court-view.sh all
sh tests/review-views.sh
python3 review/recount.py
```

The last command also requires ffprobe. To render the control reel or profile your host, choose fresh output names. Video production requires FFmpeg with libx264 and ffprobe.

```sh
bash tools/highlights.sh highlights.mp4
bash tools/replay.sh campaign.mp4
python3 tools/profile.py local-run
python3 tools/load-report.py local-run
```

[Rebuild the disk](os/README.md) · [Read the review and limitations](review/Review.md) · [Heliograph origin and rights](Heliograph/notices/Origin.md) · [Tailorbird notices](os/notices/NOTICES.md) · [Lattice license](tests/Lattice-MIT.txt)

Kirtus Justus created Heliograph, the Emperor language family, Lattice and Adversarial Claim Review. Sunskip’s worlds, birds and challenges were designed for this game. The project includes the applicable component notices. No additional license is granted here.
