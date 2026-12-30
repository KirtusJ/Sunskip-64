# Sunskip model checks

Run from the extracted source directory on x86-64 Linux. The temporary copy lets Humboldt resolve each local import. The runner contains the Heliograph Canary functions.

```sh
stage=$(mktemp -d)
cp game/bird.txt Heliograph/shared/scene.txt tests/check-models.txt "$stage/"
./tools/helio run "$stage/check-models.txt" Heliograph/assets/heliograph.pack --allow functions
```

The bird and crystal use indexed triangles for the visible surface and reverse-wound shells for outlines. The crystal's orbiting star has six projecting tips. The bird hinges each wing at the shoulder and shifts the two feet in opposite phases. The fixture keeps the original 890-pixel focal length and −85/1,024 turn pitch for comparison. Palace uses a 610-pixel focal length and recalibrates the ramp as the lens tilts.

| Model | Vertices | Triangles | Depth writes over 1,024 draws |
| --- | ---: | ---: | ---: |
| Canary | 298 | 460 | 2,934,721 |
| Crystal and sparkle | 216 | 72 | 638,426 |

The check exercises every bird yaw once, advancing by 117 units modulo 1,024. It also samples 1,024 crystal ticks. Each mesh passes validation after animation. The test changes wing, foot, eyelid and sparkle poses separately at fixed facing, then compares color and depth on a repeated bird pose. Four negative controls reject two bad radii and two out-of-range vertex indices.

Counts include depth writes later covered by another triangle. They are regression checks at the test camera. They do not measure screen coverage or frame rate. See the [colour sweep](Palette.md) and [visibility review](../review/Review.md) for checks with the new camera.
