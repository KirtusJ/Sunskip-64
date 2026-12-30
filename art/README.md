# Concert of Swallows

![Front elevation rendered in Blender](Concert.png)

The western swift points toward the telescope on the east lawn. Two open galleries frame the central drum. The sun carries a swallow in flight, echoed in the seal below the dome. Inside Sun Court, the three paintings and their stonework cover the plain lower wall. This Blender view shows only the imported architecture.

## Inspect the model

Open [Concert.blend](Concert.blend) in Blender 4.3.2. The scene opens on the Festival collection. Toggle the collections one at a time to inspect Flight and Gallery. For a render, also switch the camera icons in the Outliner. The cameras Sunskip dawn, Wind gallery and Eastern eye show the front, weather vane and observatory.

Each tier contains editable solid mesh objects. The arches have open spans and deep returns. The telescope has a tilted optical axis and a separate hinge at full detail. The roof ribs, flags, emblems and weather swift all have thickness. The vane is a fixed sculpture. The game uses the exported triangles and the court palette. It does not sample the preview image.

| Collection | Solids | Export vertices | Triangles | Bytes across three parts |
| --- | ---: | ---: | ---: | ---: |
| 0 · Flight | 25 | 1,317 | 890 | 17,229 |
| 1 · Gallery | 56 | 3,048 | 2,130 | 40,248 |
| 2 · Festival | 153 | 8,073 | 6,128 | 109,461 |

One Blender meter spans 1,000 game units. [The exporter](export.py) exchanges Blender Y and Z and reverses the triangle winding once. It quantizes positions in world space. Adjacent faces with different material indices get separate vertex records. Each material carries a `pal_swatch` index into [the court's palette](../game/palace.txt). Lighting is baked into these flat colors. The three mesh origins remain at the world origin.

[The embedder](../tools/embed.py) selects the tiers for the running game and title. The generated [Humboldt data](../game/concert.txt) records each selected filename and its hash. The three levels of detail belong to one game.

## Verify the Blender handoff

The art pipeline ran on a Linux x86-64 host with Blender 4.3.2. Tailorbird runs the game and Heliograph. No Blender installation is needed to play.

Run these from the repository root.

```sh
# Reopen the scene, verify nine meshes, test a single-part export,
# regenerate the source in a temporary folder and replay the counters.
sh art/verify.sh

# Replay only the geometry study without Blender.
python3 -B art/study.py
```

[The construction script](sculpt.py) builds a fresh scene using Blender's mesh API. [Verification](verify.sh) compares both the reopened original and a fresh reconstruction against all nine checked-in Heliograph files. The exported files must match byte for byte. The regenerated Blender container had a different digest. Both scenes exported identical Heliograph meshes.

The exporter checks integer triangle area, signed volume and opposing edge pairs for each part, along with the court and renderer bounds. It also checks that the source solids at each tier form a connected set by intersecting surfaces. These are overlapping architectural components. The test does not require a single Boolean union. An early test caught two disconnected gallery towers at medium detail. Both now meet the gallery roof.

For a single new file, choose an unused destination in an existing directory.

```sh
blender -b --disable-autoexec art/Concert.blend --python-exit-code 1 \
  -P art/export.py -- --one sun-0.hg "$PWD/new-sun.hg"
cmp art/sun-0.hg new-sun.hg
```

To replace the nine meshes after editing a copy of the scene, run the same Blender command on that copy with `-- --write` in place of `-- --one ...`. The exporter writes alongside the script. Re-embed the selected meshes and refresh the evidence after an edit.

## Isolated Heliograph study

[The turntable](turntable.txt) moves the camera through 360 bearings with a small pitch oscillation. Each view submits all three parts, clears color and depth and samples the court palette. Every run rejects a bad vertex index and an undersized radius for each mesh before drawing.

| Collection | 320 × 180 ms | 640 × 360 ms | Peak depth writes at 320 | Peak depth writes at 640 |
| --- | ---: | ---: | ---: | ---: |
| Flight | 0.188 | 0.347 | 14,146 | 56,511 |
| Gallery | 0.244 | 0.493 | 15,856 | 63,419 |
| Festival | 0.455 | 0.898 | 16,489 | 66,012 |

Times are the median of three Linux host batch averages per case on a host reporting AMD EPYC 9V74. Each batch starts a process, reads and checks the assets, renders 360 frames and exports counters. Tier order rotates between trials. Other tasks ran concurrently. These timings exclude the character, gameplay, other scenery, Tailorbird presentation and input. They cannot establish a guest frame rate or a maximum triangle budget. A depth write can replace an earlier write to the same pixel.

The richest scene submits 6.89 times as many triangles as Flight. Its measured batch cost rose by about 2.4 times at 320 and 2.6 times at 640. Some work is fixed per run. Screen coverage and overlap also change with the mesh.

[Raw counters](counters.csv.gz) contain 2,160 rows across six cases. [The measurement record](study.json) includes all 18 batch averages and digests. Counters matched on repeats. At every thirtieth view, the optimized and reference paths produced identical color and depth buffers, covering 72 comparisons. Those samples also stayed inside the frame and used the expected palette. Both renderers use the same game camera and input data, so agreement alone cannot validate the art direction.

To replace the measurements with a new local run, use `python3 -B art/study.py --record`. Update this table when publishing new measurements.

