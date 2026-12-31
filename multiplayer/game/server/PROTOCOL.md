# Sunskip Palace authority and S3D1

One live session owns a native process. The host in `serve.py` owns the clock and the in-memory checkpoint. The C process owns all simulation state. Its output consists of independent snapshots. If the host drops stale views for a slow reader, the next snapshot contains the authoritative camera, active world motion, course progress, effects and HUD values needed for drawing.

## WebSocket

All binary integers use little-endian byte order. Connect to `/play` and send the following text message. A reconnect may also include the previous `resume` string.

```json
{"type":"hello","version":1}
```

- The `ready` reply supplies `resume`, `restored`, `hasSave`, `hz` and `demo`. An unavailable host can answer `busy`. A detected disconnect suspends stepping once the outstanding step finishes. During the 120-second grace period an unattached session can resume with its last snapshot. Restarting the host clears sessions and checkpoints.
- Send an eight-byte binary message to update input. Word 0 is a strictly increasing, positive u32 input sequence per connection. Word 1 is the u32 held-key mask. Allowed bits are `0x7cfff`. The host runs at a target of 60 ticks/s, coalesces repeated masks, processes queued input transitions and expires a stale hold after 750 ms. No input packet sets the game clock, coordinates or score.
- Receive a binary message containing S3D1 followed by one u32 acknowledging the last consumed input sequence. Strip the final four bytes before invoking `render`. The input acknowledgement and server tick are independent. In demo mode the host supplies controls from the route instead of using the live held mask.
- Send a text message with a single `type` of `save`, `load`, `restart` or `demo`. Replies include the requested type, `ok`, `hasSave` and `demo`. Save works in the active court. Load and demo begin at the title. Restart creates a fresh title process while retaining the checkpoint on the host. The client displays availability from `hasSave`. The checkpoint bytes stay on the server.

The demo uses only the call and mask columns of the Palace route. It follows the same process and snapshot path. Live input and demonstration sessions are single-player. This test protocol does not provide accounts, permanent saves or a shared world.

## Private process

Run `server/sim` or `server/sim.exe` with binary pipes. Each reply is a u32 byte count followed by exactly that many bytes. The process immediately emits the title S3D1 at tick zero, then reads one u32 command per exchange.

| Command | Extra input | Reply |
| --- | --- | --- |
| Any subset of `0x7cfff` | None | One S3D1 after one `sk_step` |
| `0x80000000` | None | 32-byte SUNKEEP1 checkpoint or zero bytes |
| `0x40000000` | 32 bytes from host checkpoint | One byte, 1 on success or 0 on failure |

Save and load do not advance the simulation. The host continues sending masks on its own schedule. The restored game resumes in the court with the original game's saved clears, scores, zoom, elapsed active ticks and falls. Its transient pose is rebuilt. A successful save starts the game's notice timer. End of input between commands ends the process normally. Truncated commands, incomplete checkpoint payloads and undefined mask bits cause exit status 2.

## S3D1

The header uses fixed offsets in bytes, equivalent to Python `struct.Struct('<4sBBBBIIiiiHh')`.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0 | 4 bytes | ASCII S3D1 |
| 4 | u8 | Mode from 0 through 4, title, running, paused, stage clear, complete |
| 5 | u8 | Stage from 0 through 4, with the court at 3 |
| 6 | u8 | Total crystals as computed by the server |
| 7 | u8 | Current stage crystals |
| 8 | u32 | Total falls |
| 12 | u32 | Process step count, including paused and title calls |
| 16, 20, 24 | i32 each | Player X, Y, Z in Palace units |
| 28 | u16 | Orbit, 1024 units per turn |
| 30 | i16 | Player pitch input offset |

The body uses signed ZigZag integers. Map a nonnegative value to twice its value and a negative value to minus twice its value minus one. Emit seven low bits at a time, setting bit 7 if another byte follows. The decoder requires the shortest encoding, at most six bytes per word. Source indices are zero-based, with `a` the Sunskip root and `m = a[0]`.

1. Emit all 100 motion slots in ascending order except the four list references 16, 37, 42 and 51.
2. Emit five scores from `m[37]`, then 11 camera words from `a[8]`.
3. Emit root slots 7, 9, 12, 13, 14, 17, 18, 20, 21, 25 and 33 in that order.
4. Emit pairs of tile values from the active road `m[16]` according to the table below. There is no pair count on the wire.
5. Emit the trail counter `a[23][1]`. Append the first `12 * min(counter,32)` raw bytes of `a[23][0]` in ring-buffer order. Each record holds signed 32-bit X, Y, Z positions.

| Stage | Tile indices | Pair fields |
| --- | --- | --- |
| 0 | 3, 9 | 0, 2 for moving X and Z |
| 1 | 3, 22 | 0, 2 |
| 2 | 1 through 13 inclusive | 15, 16 for gate splits |
| 3 | None | None |
| 4 | 1, 6, 10 | 0, 2 |

The largest possible payload under these bounds is 32 + 150 × 6 + 384 = 1,316 bytes before transport framing. The decoder checks length, signature, word encoding, header mirrors and selected indices before installing the body. It expects the paired server and the pinned Palace layouts. These structural checks assume the server supplies valid gameplay values.

