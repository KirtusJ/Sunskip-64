# Palace Duet · WebSocket version 2

The browser requests a seat, sends held buttons and displays the latest server state. The service binds each connected socket to one seat. The room has one native worker, one monotonic clock and two input queues. Two actors share one mutable set of platforms, a course, a pickup ledger and a campaign. The authority owns movement, collisions, camera targets, checkpoints, timers, retries, progression and score. The client projects and draws both meshes, effects, HUD and local UI. It contains no running game step. See [the worker contract](server/DUET.md) and [the solo S3D1 layout](server/PROTOCOL.md).

## Joining

Connect to /play on the game host. Send exactly one JSON hello at connection time, within five seconds. This creates a room.

```json
{"type":"hello","version":2,"room":"create","resume":""}
```

Use the six-character code instead of "create" to join. The host returns a ready message containing version, room, seat (0 or 1), resume, restored, hz and horizon. The opaque resume value belongs in per-tab storage, scoped to the endpoint and room. The share link contains the room and any explicit server address. It excludes the resume value.

The seats messages carry connected and reserved arrays in seat order and grace in seconds. A room starts once both seats are connected. On a detected disconnect, a worker step already in flight may finish. The host clears input queues and freezes subsequent stepping. A normal close reserves the seat for 30 seconds. Detection of a lost connection can take longer than a clean close. Sending `{"type":"leave"}` releases the seat. An occupied room can continue with a replacement. Both seats empty and unreserved ends the room. An open waiting tab can keep a room alive.

Application errors report reason missing, full, occupied, busy or unavailable. Solo hello version 1 still selects an isolated session. The default service allows 16 duet rooms and 16 solo sessions as separate pools. A reverse proxy must keep both connections on the same host process. This implementation has no inter-process room registry.

## Input

One binary message is two unsigned 32-bit little-endian integers, sequence then button mask. Sequences increase per socket. The native program receives only the two masks, one per seat, in seat order. A client cannot set the clock, poses, awards or course directly.

| Bits from low to high | Meaning |
| --- | --- |
| 0 to 3 | Left, right, forward, back |
| 4 to 7 | Jump, retry, map, confirm |
| 8 to 11 | Turn left, turn right, zoom, court |
| 12 and 13 | Unused |
| 14 to 18 | Sprint, tilt up, tilt down, orbit left, orbit right |

**Live controls.** The game UI sends transitions immediately and refreshes held controls after 175 ms. The host consumes at most one queued transition per seat per tick. Consecutive identical queued masks collapse to the newest sequence. Overflow at 12 pending transitions clears stale changes and keeps the newest input. After 750 ms without a valid refresh, the host clears the held mask. Inactive rooms discard controls.

**Timed controls.** For scripted controllers with known future buttons, include `"controls":"timed"` in the hello. The server returns horizon 8. The same first integer now selects a future tick in the interval from current + 1 to current + 8 inclusive. Past, duplicate and out-of-window messages are discarded. The server consumes a scheduled value only at its tick. A gap keeps the previous held mask until its ordinary expiry. The server never waits for a plan or rewinds. Plans clear on disconnect. The production keyboard UI uses horizon 0. Eight ticks at 60 Hz are about 133 ms. Introducing that delay into human controls would have a responsiveness cost.

**Clock.** The host targets 60 steps/s. Its pacer resets the deadline after a delay over four periods, so it can fall behind wall time under pressure. The count of incoming messages never advances the clock. Each peer has a latest-state slot for unsent updates. This avoids an unbounded application queue of frames. Data already buffered by TCP or a browser can still be delayed.

## Output

Each binary WebSocket message contains a DUO1 body followed by two little-endian uint32 acknowledgements. The native pipe's leading size word is omitted. The body is ordered as follows.

| Offset | Value |
| --- | --- |
| 0 | ASCII DUO1 |
| 4, 8 | Lengths A and B of the two S3D1 views |
| 12 | Shared crystal mask |
| 16, 20 | Attempt credits for Gold and Teal |
| 24 | A bytes of Gold state |
| 24 + A | B bytes of Teal state |
| 24 + A + B | Last consumed sequence for Gold, then Teal |

Every client gets both views. Player 2 uses the second one as its camera. No special camera stream is sent. The game transmits a fresh full snapshot after seat events, including held ticks. Acknowledgements are connection metadata. The departing seat's acknowledgement resets to zero even if the world tick stays the same. Compare the DUO1 bodies separately when testing world equality. The tick counts simulation requests even when the map is open. Course clocks stop on the map. A missing player stops requests altogether.

The optional `--record DIRECTORY` service flag writes one JSONL file per room with tick, applied mask pair and SHA-256 of the DUO1 body. Tick zero has a null pair. This recording is disabled by default. A trace stores gameplay and should be treated as player data. It contains no invitation code, reconnect handle or network address. The server cannot load it through the game protocol.
