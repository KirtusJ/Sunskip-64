# Palace Duet

Fly through four paintings with a partner. Gold and Teal can take different routes, ride the same ferry and bank up to 40 crystals together. Each bird gets a separate camera and checkpoint. A crystal collected by either bird disappears for both.

[Watch the Firefox recording](review/Firefox.mp4) · [Controls and room rules](game/server/DUET.md) · [Network lab](TESTING.md) · [Back to the original Palace](../README.md)

![Gold and Teal in Aerie Pass, shown in two Firefox windows on Linux](review/Aerie-Pass.jpg)

## Play on one computer

Use Linux x86-64 with glibc 2.34 or later, Python 3.11 or later with venv, and a WebGL 2 browser. From the **repository root** run

```sh
sh multiplayer/Play.sh
```

1. Choose **Create room**. Keep this Gold window open and note the six-character code.
2. Open the address printed in the terminal in another browser window. Enter the code and choose **Join**. Play starts when Teal arrives.
3. In Sun Court, head for the green painting. Hold **W + A** until lined up, release **A**, then jump just before the frame. Either bird can bring the team through.

The launcher serves the client and runs the native game locally. It installs aiohttp in a private environment if needed, which requires a connection for the first installation. With one keyboard only the focused window receives input. Use two computers for simultaneous play. Stop the service with **Ctrl+C**.

## Play on a trusted LAN

From the repository root, replace the sample IP with the host computer’s LAN address.

```sh
cd multiplayer/game
python3 -m venv .sunskip
. .sunskip/bin/activate
python -m pip install -r requirements.txt
chmod +x server/sim server/duet
python serve.py --host 192.168.1.23 --port 8765
```

Open `http://192.168.1.23:8765/` on both devices using the same host address. Create and join by code. The code is an invitation. This local prototype has no account system, hosted matchmaking, bundled TLS or persistent save. The supplied Windows launcher and cross-built workers remain untested on Windows.

## Controls

| Keys | Action |
| --- | --- |
| WASD or arrows | Move relative to your camera |
| Space or Z | Jump, release, tap again to flap |
| V | Sprint or dive |
| J / L and I / K | Orbit and tilt |
| Q / E and C | Step the camera and change distance |
| P | Open or close the shared map |
| R / X | Retry together or return both birds to court |
| H | Show controls |

Leaving a course discards its unbanked pickups. A detected disconnect pauses the room and reserves that seat for 30 seconds. Use **Leave** to free it immediately.

## Inside the game

| Component | Location |
| --- | --- |
| Simulation and room service | [Native worker](game/server/duet.c) · [Room host](game/rooms.py) · [Wire format](game/ROOMS.md) |
| Rendering | [WASM view](game/client/view.c) · [WebGL 2](game/client/gl.js) · [Browser controls](game/client/player.js) |
| Build sources | [Pinned Palace files](game/upstream/) · [Humboldt translator](game/engine/humboldt/transpile.py) · [Build guide](TESTING.md) |
| Evidence | [Review](review/README.md) · [Offline interactive study](review/Network-study.html) · [Firefox capture method](firefox/README.md) |

Kirtus Justus created Sunskip 64, Heliograph and the Emperor language family. The pinned game inputs keep this build reproducible independently of later Palace edits. See the [component notices](game/upstream/Heliograph/notices/Origin.md). No additional licence is granted.
