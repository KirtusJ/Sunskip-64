# The camera colour test

The question is whether each of 84 ink IDs survives a change of camera angle. [swatches.py](swatches.py) computes the coordinates. [verifypalette.txt](verifypalette.txt) also checks the image produced by the game mesh builder and the Canary rasterizer.

From the package root on x86-64 Linux run

```sh
(
    set -eu
    d=$(mktemp -d)
    trap 'rm -rf "$d"' EXIT
    cp game/*.txt Heliograph/shared/scene.txt Heliograph/shared/hud.txt tests/verifypalette.txt "$d/"
    tools/helio run "$d/verifypalette.txt" Heliograph/assets/heliograph.pack =1 --allow functions --steps 1000000000000
)
```

Use `=128` for a quick eight-heading check. The complete `=1` run tests 1,024 headings at each integral pitch from −128 to 0 in units of 1/1,024 turn. That includes the cardinal views where the old horizontal encoding lost colour separation.

The target is an eight-pixel-wide crop at the game's 360-pixel height and 610-pixel focal length. A strip of 84 quads carries distinguishable test colours. The middle column must show every colour in order from 83 down to zero. Blank pixels outside the strip are ignored.

An initial crossed-strip fixture skipped colour 82 at heading 244 and pitch −87. The near edge of one strip could hide the other. Each view now draws only the strip facing the viewer more directly. Its actual rotation still uses the requested angles. This test isolates the colour mapping. Other objects can still obscure an ink in a full scene.

As a negative control, changing a scratch copy of the palette writer to give each neighbouring pair of IDs the same colour caused a failure at yaw 0, pitch 0. The topmost visible code was 82 when the test expected 83.
