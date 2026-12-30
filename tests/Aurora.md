# Aurora Chute

**Race the gold paper kite.** Its red marker travels along the progress strip and reaches the banner at 17.50 seconds. You can clear the painting at any speed. Take the lower ice for a perfect collection run or the gold bridge for a faster time. For a quieter challenge, follow the copper strips to three dark windows.

[Explore the course in the offline atlas](Aurora-Atlas.html) · [Check the results](chute-check.log) · [Inspect the camera trials](chute-views.log)

## First descent

* Hold **S** to practise. Tap **A** or **D** ahead of each bend. The rails knock you back onto the ice and cost speed.
* Release the brake and press **W** before the yellow ramp. Tap **Space** just before the lip. A second tap gives you a wingbeat.
* Look into a turn with **Q** or **E**. In the air, tap either key to spin. Complete a full turn over a gap and land cleanly for a star.
* The striped gate after crystal seven sets a checkpoint. A fall keeps crystals already collected. **R** starts a fresh attempt and **X** returns to the court.
* At the fork after crystal nine, stay on blue ice for the second gap or lean right onto the gold bridge to avoid it. Brake early to collect crystal ten on the way up. Follow the bridge back to the left before its outside edge narrows.

**Camera.** Use **C** to change chase distance. Hold **J** or **L** for a continuous orbit and **I** or **K** to tilt up or down. Tap **Enter** to return smoothly to the chase view. Steering still follows the track when looking back. The camera limits upward tilt near the slope, the raised bridge and outside rails to keep the rider visible.

## Lantern Run

Try a carve on open ice. Hold **S + V** and lean with **A** or **D**. After ten ticks in one direction, the speed gauge reads **READY**. Release **S** while holding **V** for a 32-tick rush. Steer back towards the centre as you accelerate. Reversing during the charge starts it over. Releasing **V** first cancels it. A rail hit ends the rush.

Three buildings respond to a charged carve. Wait for the button prompt after the **NEXT** message. Hold the indicated keys until the windows glow, then release the brake. The copper inlay covers the last two sections before each building. You need to be on the ground and at least 430 units from the centre on the matching side.

| Landmark | Where to look | Hold |
|---|---|---|
| Mail lodge | Right, under a red envelope before the first gap | **S + V + D** |
| Clock tower | Left, after the checkpoint and before the fork | **S + V + A** |
| Windmill | Right, after the second gap | **S + V + D** |

A fall preserves the lights. **R** clears them. There is no deadline.

<details>
<summary>What happens when all three light up?</summary>

Two little kites unfold beside the rider. They follow you on later descents during the same session, even after a return to the court. The red marker still tracks your racing rival.

</details>

## Two bonus lines

**Eclipse.** Hold **W + V**. Jump towards the centre of each violet ring as you approach the lavender ice. The first two rings sit a little right of centre, after crystals one and six. The last is left of centre after crystal twelve. Spin over both gaps on the lower route, collect all thirteen crystals and finish ahead of the kite.

**Solstice.** Keep **W + V** down. After crystal eight, cut left to graze the right side of crystal nine, then lean right immediately. Let crystals ten and eleven go. Jump on the gold deck and tap **Q** or **E** before passing through the sun ring. Finish the spin in the air. A clean landing gives **Comet**, adding 14 to your speed target and sharpening your lean. A rail hit cancels it. Start the turn back to the left while still airborne. Cross the banner in under 16 seconds with the boost active and at least eleven crystals.

Every medal requires a run without falls. The last two deadlines are strict.

| Medal | Time | Extra requirement |
|---|---:|---|
| Bronze | 29 s or less | Finish |
| Silver | 23 s or less | At least 10 crystals |
| Gold | 18 s or less | 13 crystals |
| Aurora | 18 s or less | 13 crystals and both gap stars |
| Eclipse | Under 17.50 s | Aurora requirements and three sky rings |
| Solstice | Under 16 s | Comet active and at least 11 crystals |

A second contains 60 simulation ticks. The speed gauge measures travel along the chute. The session best includes any completed run. The PB panel compares the first time you cross each gate with the corresponding split on your fastest completed run. Green minus means ahead, red plus means behind. Recrossing a gate after a fall keeps your first time.

## Reproduce the rides

Run `sh tests/check-chute.sh` from the project root. A temporary entry point opens the race directly. The drivers observe the simulation and pass digital inputs through `mo_step`. These are host tests with no emulator or real-time pacing.

| Driver | Ticks | Crystals | Gap stars | Medal |
|---|---:|---:|---:|---|
| High-speed bridge spin | 936 | 11 | 1 | Solstice |
| All three rings on lower ice | 962 | 13 | 2 | Eclipse |
| Same line, miss the first ring | 962 | 13 | 2 | Aurora |
| Original lower line with spins | 962 | 13 | 2 | Aurora |
| Original lower line without spins | 962 | 13 | 0 | Gold |
| Brake for the bridge and spin | 1,178 | 12 | 1 | Silver |
| Brake for the bridge and skip the spin | 1,194 | 12 | 1 | Silver |
| W with ordinary jumps | 1,213 | 13 | 0 | Silver |
| Brake through the first 36,000 units | 1,513 | 13 | 0 | Bronze |
| Light all three buildings and rush after each | 1,722 | 13 | 0 | Bronze |
| Brake except near gaps | 1,878 | 13 | 0 | None |

In the raw log, the stars and rings fields are bit masks. A value of 3 in the stars field means both stars. A value of 7 in the rings field means all three rings.

The test reaches ticks 1,049, 1,050 and 1,051 by varying the initial brake hold. Only the first earns Eclipse. Of the Comet finishes at 959, 960 and 961 ticks, only 959 earns Solstice. The suite also hits a rail before landing and again in a separate run after boost activation. Both attempts lose the bonus.

The lantern driver lights the lodge on tick 368, the clock on 1,068 and the mill on 1,439, earning a total of 96 rush ticks. Retrying the original fast line with both companions still takes 962 ticks. The suite tests nine versus ten ticks of charge, direction reversal, cancellation, an airborne attempt and a rail hit. It also tries the wrong bank, ordinary braking on the correct bank and a fall after the first light.

The first fast split was 89 ticks against 142 for the slower line. Abandoning a fast start leaves the completed record intact. The grounded bridge driver spent all 35 ticks above the second break on the deck. Other cases miss each gap on purpose, recover, check the score and finish. The suite checks pause, camera return, a no-input fall, wall rebound, the secondary flap and restart.

A conservative driver tried 540 schedules with 0, 2 or 4 ticks of input delay. All 360 schedules with maximum holds of 12 ticks or less finished without falling and collected all thirteen crystals. With a maximum hold of 18 ticks and 4 more ticks of delay, 25 of 30 met both conditions. These results describe the tested controller and seeds. Human reaction times were outside the study.

### Render the tours

With Bash, FFmpeg, libx264 and ffprobe, choose a fresh pair of file paths per tour. Run either command from the project root.

```sh
bash tests/check-chute-tour.sh Aurora.tsv Aurora.mp4
bash tests/check-chute-tour.sh Lantern.tsv Lantern.mp4 lantern
```

Each produces a silent 640 × 360 host film at 60 frames per second and a space-delimited trace. Frame zero follows the first input.

In the 34-second tour, Eclipse finishes on frame 961. The driver presses **R** on frame 1,033 and completes Solstice on frame 1,969. The last result remains through frame 2,039.

In the 30-second Lantern Run, the first lit frames are 367, 1,067 and 1,438. The finish appears on frame 1,721.

Each trace includes the held button mask, world position, camera angles, motion fields and contact state. The film uses the same pan and tilt keys available in play.

## Read the course in Lattice

Open [Aurora-Atlas.html](Aurora-Atlas.html) offline. Rotate the map or pick the X–Y plane for a top view. Find **Sky ring 1** or **Sun ring** and compare the takeoff, crossing and landing beside it. The atlas stores world X, forward Z and altitude Y, in that order. Each section spans 1,400 nominal travel units. The straight distance between its corners changes on a banked bend.

In [chute-survey.tsv](chute-survey.tsv), `Axis` gives all 57 boundaries of the 56 playable sections. `Gem` marks pickups at floor level and `Deck` follows the raised branch. `Spin` and `Fork` sample the original lines. `Ring` gives the four hoop centres and `Eclipse` and `Solstice` give twelve positions of the rider’s feet. `House` marks each building’s origin. `Lantern` marks the first pose that lit its windows. Select **Windmill** and **Lantern 3** to see how the bend places the last copper strip relative to the sails. Identical locations merge in the atlas.

The [workspace](Aurora-Lattice.json) keeps earlier review notes and a **Lantern Run** lock. The test regenerates the survey. With Python 3 it also checks all 136 distinct points, their selected revisions, the workspace digest and the viewer’s embedded data.

## Camera checks

Run `sh tests/check-chute-views.sh` for the optional renderer sweep. The host draws the 320 × 180 depth scene before enlargement and HUD. Cases cover eight paths, three zooms, steering peeks, continuous left and right orbits and tilt. The two rail drivers hold the outer line and use a wingbeat to cross the gaps. In the log, route 7 lights the three buildings. Routes 8, 9 and 10 earn the escort through play, press **R**, then measure a fresh Eclipse, Solstice or Lantern Run respectively.

In development a shallow camera went under the ice, a rear view exposed missing track, and the rival could hide the rider. The renderer now chooses nine nearby tiles according to the viewing direction, adjusts camera clearance and hides nearby scenery or a kite in the way.

An early replay with both companion kites and a steering peek submitted 416 course triangles. The renderer now switches the outermost detailed tile to plain ice when the companions appear.

Across **318 cases and 408,498 poses**, the smallest rider depth-write ratio was 832 per thousand. The highest course submission was 392 triangles. The check fails below 700 or at 400 triangles. In [chute-views.log](chute-views.log), **tris**, **covered** and **writes** are per-pose integer means for the track pass, including its airborne objects and shadow. **peak** is the highest triangle submission. **min_ratio** compares successful rider depth writes against the same rider on an empty depth buffer. **tick** marks the first minimum.

This measure includes overdraw. It cannot establish the precise portion of the rider visible on screen. Rails can hide part of the feet. Trails, HUD and real guest cadence need separate checks. See the [Tailorbird guide](../os/README.md) and its guest evidence for the release build and its measurements. Earlier workspace locks describe a development image.

## Design references

In [Iwata Asks with Shigeru Miyamoto](https://iwataasks.nintendo.com/interviews/wii/super_mario_galaxy/3/1/), Miyamoto describes how much he enjoyed moving freely through a 3D space. In a [later Nintendo discussion](https://iwataasks.nintendo.com/interviews/wii/mario25th/3/1/), Matsuura and Yoshida recall practising jumps and trying tricks in the castle garden. Those accounts suggested a design question for Aurora. Would a turn still be fun when the race clock stopped mattering? The carve works anywhere on the ice, and three landmarks let players try it as a separate goal.

Two community walkthroughs informed the challenge design. [The Princess’s Secret Slide](https://www.mariowiki.com/The_Princess%27s_Secret_Slide) describes a second reward for finishing in under 21 seconds. [Big Penguin Race](https://www.mariowiki.com/Big_Penguin_Race) describes a rival and a disqualifying shortcut. Aurora uses its own surveyed ice ribbon, kite, timing, medals and two legal routes. The gold deck trades collection opportunities for a speed bonus. Its mesh and the rival are built in [chuteart.txt](../game/chuteart.txt).
