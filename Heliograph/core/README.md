# Heliograph renderer

[render.txt](render.txt) contains the Canary rows. The host runner and the Tailorbird shared function module use these rows. [The scene client](../shared/scene.txt) supplies meshes, capture images, poses and the level-of-detail choice. The renderer uses caller-owned buffers and has no window, asset path, clock or input device.

## Calling from Humboldt

```text
if host(5, "helio_validate", mesh) != 1 { stop("Invalid mesh") }
if host(5, "helio_draw", frame, cache, mesh) != 1 { stop("Draw failed") }
```

The three `helio_` functions are the public API. Names beginning with `hg_` are implementation details. Some internal functions have more than three Humboldt values. Canary links them for direct calls from the public entry points.

Validate once before the first draw, then keep the mesh unchanged. Draw checks target dimensions, transform ranges, storage lengths and each index it consumes. Rechecking the bounding sphere for every instance would visit every vertex before frustum rejection. A successful draw can therefore skip a culled mesh entirely. A failed draw can leave partial results. Discard the frame and reset counters on failure.

### Mesh

All fields are little-endian. A mesh with `V` vertices and `T` triangles has exactly `12 + 9*V + 6*T` bytes.

| Byte offset | Representation | Meaning |
| --- | --- | --- |
| 0 | u32 | Vertex count, 1–65,536 |
| 4 | u32 | Triangle count, including zero |
| 8 | u32 | Origin-centered radius, 1–32,767, enclosing every position |
| 12 | V records of 9 bytes | Three signed i16 coordinates, then three signed i8 normal components |
| 12 + 9V | T records of 6 bytes | Three u16 indices per triangle, each below V |

The asset pack uses normals scaled by 126. An intentionally clipped or saturated normal still produces a bounded material lookup. Positive projected area faces the camera in screen coordinates with Y pointing down.

### Target and cache

Allocate separate mutable byte arrays, aligned to four bytes. The frame has exactly `8*width*height` bytes. Row-major color words come first, immediately followed by row-major signed reciprocal-depth words. Each color word is `0x00RRGGBB`. Initialize color with a backdrop and depth with zero. Retain both across all instances of a single frame.

The cache needs at least `65664 + 40*V` bytes. A single allocation sized for the largest mesh can serve every draw. Offsets below are bytes. The first 128 bytes consist of 32-bit little-endian words.

| Offset | Input or output |
| --- | --- |
| 0, 4, 8 | Width, height, focal length in pixels, each 1–4096 |
| 12, 16, 20 | Signed camera-space translation XYZ, each −65,535 to +65,535 |
| 24 | Uniform scale in Q10, 1–2048. A value of 1024 preserves size. |
| 28, 32, 36, 40 | Signed sine and cosine of yaw, then sine and cosine of tilt, scaled by 16,384 |
| 44–63 | Renderer scratch |
| 64–99 | Nine cumulative u32 counters, described below |
| 100–127 | Reserved |
| 128–65,663 | 128 × 128 capture in the same 32-bit color format as the frame |
| 65,664 onward | Ten 32-bit words per vertex. Rewritten when the mesh is transformed. |

Use real paired sines and cosines, such as the table in the asset pack. Range validation alone cannot establish that a pair represents a rotation, which the bounding sphere assumes. The upstream focal limit was 2048. This port extends it to 4096 so the 3840 × 2160 target can keep the vertical field of view at focal 2664.

### Counts

Zero all nine words for a new frame. The order is source triangles, submitted triangles, culled triangles, transformed vertices, rasterized triangles, triangles covering at least one sample, triangles with at least one depth write, covered samples and depth writes. A single draw increments source and submitted by the selected triangle count. For gallery comparisons the scene adds the difference between full and selected detail to source. A near-plane cut can turn one submitted triangle into two rasterized pieces. The counters wrap at 2³².

## Arithmetic and coverage

- The renderer transforms each vertex once per visible instance and caches its projection when z ≥ 192. Clipped faces reproject their corners. Crossing edges interpolate from the lower-depth endpoint to give the same intersection in either direction.
- For positive depth `z ≥ 192`, the projector forms `ceil(2^64 / z)` once. Taking the upper product word with a nonnegative numerator yields its exact integer quotient in the supported range. The upward error is strictly below `1/z` because `numerator * z < 2^53`. Negative coordinates restore the sign after truncation.
- Pixel centers lie on a 1/16-pixel grid. Subtracting one from an open edge's signed weight gives the top-left ownership rule. Rasterization restores the original weights before interpolating.
- Areas below 2²⁰ use the original Q32 reciprocal and arithmetic right shift. Larger triangles use division toward zero, with a two-word numerator above 2⁴³. Depth must exceed the stored value, so ties retain the first writer. UV is screen-linear. The nearest capture cell supplies the color.

## Verify

From the package root on Linux, run

```sh
../tools/helio run tests/checks.txt --allow functions
../tools/helio run core/extremes.txt --allow functions
```

The first suite covers mesh admission, target checks, edge ownership, depth ordering, frustum rejection and clipping. The second tests wide interpolation, 4,096 projections against direct division, a clipped trapezoid under both diagonals, 4,096-pixel strips along both axes and vertex index 65,535.

The x86-64 module built with Canary `40454ed` contains 22 functions. The checker reports that all terminate and the maximum declared call stack is 1,000 bytes. These results apply to memory access under the contracts and termination. Pixel correctness requires the separate rendering checks. At 3840 × 2160 the two target planes alone occupy 66,355,200 bytes. No GPU or thread pool is required.

## Game rendering

Sunskip submits 320 × 180 XRGB geometry in play. `helio_twice` expands every source word to a 2 × 2 block. The third argument after the buffers packs the destination pitch in pixels in bits 0–15, source width in bits 16–31 and source height in the upper 32 bits. Both dimensions must be in 1–4096. Use distinct source and destination buffers. A failed call can leave partial destination data. Throw the frame away on failure.

For triangles with identical capture coordinates, `hg_interval` solves the three edge inequalities along a row. `hg_seed` initializes the numerator at the first covered sample. `hg_run` increments it along the span and compares reciprocal depths. The original path still handles varying capture coordinates and large area products. The low-resolution colour image expands before the text is added. Neither resolution depends on the observed FPS.

The bundled [reference](../../tests/reference.txt) retains the earlier rasterizer and the same image expander. Run `bash tests/render-diff.sh 240` from the package root to compare the concatenated low-resolution colour, depth and counter bytes in five rooms. Separately, [check-scale.txt](../../tests/check-scale.txt) checks the expansion against direct source addressing.

With the pinned Canary compiler and Humboldt runner from the [OS build](../../os/README.md), regenerate the two Linux helpers from the package root. Supply CANARY and HUMBOLDT as executable paths. The compiler reports its checks for each operation.

```sh
"$CANARY" make Heliograph/core/render.txt -o /tmp/sunskip.cn
"$CANARY" humboldt /tmp/sunskip.cn "$HUMBOLDT" -o /tmp/sunskip-helio
"$CANARY" make tests/reference.txt -o /tmp/sunskip-reference.cn
"$CANARY" humboldt /tmp/sunskip-reference.cn "$HUMBOLDT" -o /tmp/sunskip-reference
```
