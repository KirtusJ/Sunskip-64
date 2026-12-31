# Sunskip 64 · Palace catalogue

**30 December 2026 · x86-64 · Tailorbird OS 2.0 · Heliograph**

Palace remains the default game on this branch. The earlier [baseline](https://github.com/KirtusJ/Sunskip-64/commit/13c6052ceae6418478bfbdfd1924d693d3d2e1d3) remains in Git history. The working tree carries one compressed game disk.

## Multiplayer option · Palace Duet

[Play together](multiplayer/README.md) · [Firefox recording](multiplayer/review/Firefox.mp4) · [Network study](multiplayer/review/Network-study.html) · [Publication review](multiplayer/review/README.md)

Two birds share the palace, its moving platforms and a 40-crystal campaign. The [native simulation](multiplayer/game/server/DUET.md) runs once per room. Each [Heliograph client](multiplayer/game/client/) renders its own camera in WebGL 2. The [room protocol](multiplayer/game/ROOMS.md) covers input, disconnection and returning to a reserved seat.

Duet lives under `multiplayer/`. It has its own launcher, [build and test guide](multiplayer/TESTING.md) and [checksums](multiplayer/SHA256SUMS). The original virtual machine, launchers and disk remain separate.

## Play

Follow the [launcher instructions](README.md#take-off) or open [Play.html](Play.html) locally after downloading the project. The Windows and Linux launchers start a QEMU guest. Blender is optional for authoring. The game is silent. Saves last for the current virtual machine session.

| Place | What to try |
| --- | --- |
| Sun Court | Take a running approach up the sloped lawns toward the bells. Search the palace roof and the space behind the starting line. |
| Aerie Pass | Jump through the green painting. Carry momentum across the longer grass approach and time the ferry. |
| Aurora Chute | Steer and brake into the bends, then accelerate before the broken spans. |
| Rime Crown | Finish Aerie to open the central painting. Turn the camera while crossing the windy gap. |
| Starfall Vault | Clear the first three courses, then press Enter in the court to face the fourth painting. |

See [movement](tests/MOTION.md), [flight school](school/Flight-School.html) and the [stick lab](school/Stick-Lab.html) for routes and simultaneous controls.

## Develop and inspect

| Component | Source and evidence |
| --- | --- |
| Game | [Humboldt sources](game/) · [movement](game/motion.txt) · [court](game/court.txt) · [chute](game/chute.txt) · [missions](game/post.txt) |
| Renderer | [Canary rasterizer](Heliograph/core/render.txt) · [API](Heliograph/core/README.md) · [Humboldt scene client](Heliograph/shared/scene.txt) · [standalone engine snapshot](https://github.com/KirtusJ/Heliograph/tree/9f23e957115ab62ccad3d6a9b1d0d10e38eb2e33) |
| Tailorbird | [Guest source and rebuild instructions](os/README.md) · [launcher preparation](prepare.py) · [private Ethernet trial](os/network/README.md) |
| Architecture | [Editable Blender scene](art/Concert.blend) · [exporter](art/export.py) · [mesh format and detail tiers](art/README.md) · [in-game geometry](game/concert.txt) |
| Performance | [Palace study](review/Sunskip-64-Studio.html) · [load comparison](review/load/Flight-Recorder.html) · [long rotation run](review/long-run/README.md) |
| Review | [Publication checks](review/publication/README.md) · [original experiments](review/Review.md) · [Lattice record](review/Sunskip.json) · [evidence map](review/Board.html) |
| Integrity and rights | [File manifest](SHA256SUMS) · [engine origin](Heliograph/notices/Origin.md) · [OS notices](os/notices/NOTICES.md) · [firmware](firmware/README.txt) |

The three imported architecture groups contain 890, 2,130 or 6,128 triangles in total depending on the detail tier. Those counts exclude the rest of the world. Collision uses authored surfaces and bounds. Open the HTML studies locally for interactive plots.
