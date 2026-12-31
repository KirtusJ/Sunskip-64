# Sunskip 64 · Two-player authority

Each room runs one native `server/duet` worker. It starts in Sun Court when the host launches it. A pair of held button masks advances the whole room by one tick. The worker never takes a position, item identifier, time delta or score as input. The host in `rooms.py` owns wall time, seating, reconnection and transport. It can freeze a room simply by withholding new pairs.

## Cooperative rules

- The two birds pass through each other. Each has its own velocity, camera, input history, checkpoint and effects. They can follow different paths through the same course.
- Either player can jump into a painting for both. If both enter different paintings on the same tick, P1 chooses. Either can reach the finish. A crystal picked up by the partner on the finish tick counts.
- A crystal pays once per attempt. Both birds test against the previous tick's ownership. The worker merges the two sets of pickups after both have moved. If both reach the same crystal on the same tick, P1 gets the credit when the running crystal count is even, P2 when it is odd. Distinct pickups both count. P1 and P2 contributions reset at the next attempt.
- A fall returns that bird to its own checkpoint. The shared tally keeps every pickup and counts both falls if both fall together.
- Each course banks the highest crystal count the team has finished with there. Repeat finishes only improve this best. During play, the visible total includes any improvement currently in progress. Returning or retrying before the finish discards unbanked gains.
- Either player can pause with **P**. Each controls a separate map view. **P** or **Enter** resumes. **R** retries the course, **X** returns both to court and **Enter** or **Space** leaves a result screen. If conflicting commands arrive together, leaving takes priority over retrying, which takes priority over pause.
- Clearing Aerie Pass, Rime Crown and Aurora Chute opens Starfall Vault behind the pair in Sun Court. The maximum total is 40. Duo has no disk save or mid-game solo continuation.

## How the worker shares state

`duet.c` uses the generated Palace helpers in `sim-game.h`. It replaces the solo top-level loop with one room update. Both motion records refer to the same course tables, active road, moving platform indices and high scores. The room owns the campaign clock, attempt clock, course selection, mode, fall count, crystal mask, credits and bank.

A moving platform advances once on the common attempt clock. Both riders inherit its displacement. The Aurora Chute gates record the first crossing time. Bells, seals, hatched eggs, medals and chute lights are shared. Jump timing, steering, camera and short-lived effects remain local to each actor. The server publishes the resolved values into both views before serialization.

## Native worker protocol

All integers below are unsigned little-endian 32-bit values. On startup the worker emits tick zero. Each subsequent 8-byte request is P1's held mask followed by P2's. Only bits in decimal 511999 are accepted. The worker rejects a partial request or an unsupported bit with exit code 2. A clean EOF between requests closes the worker.

Each reply begins with a 4-byte length excluding the length itself. The body is at most 2,656 bytes.

| Body offset in bytes | Value |
| --- | --- |
| 0 | Four ASCII bytes `DUO1` |
| 4 | P1 snapshot length A |
| 8 | P2 snapshot length B |
| 12 | Shared pickup bitset for this attempt |
| 16 | P1 credit count |
| 20 | P2 credit count |
| 24 | A bytes of P1's S3D1 snapshot |
| 24 + A | B bytes of P2's S3D1 snapshot |

The [S3D1 format](PROTOCOL.md) remains unchanged. Its two sequence numbers match. The sequence advances on every request, including paused frames. The active game clock stops while paused or at the result screen. The WebSocket host adds its own transport fields. Browsers receive both views for rendering.

## Reproduce the Linux checks

Run from the full source tree. These tests use the native process directly. Network and browser evidence is separate.

```sh
gcc -O3 -std=c11 -fwrapv -fno-strict-aliasing server/duet.c -o /tmp/duet-check
python3 proof/world.py --worker /tmp/duet-check > /tmp/world.json
cmp proof/world.json /tmp/world.json
gcc -O2 -std=c11 -fwrapv -fno-strict-aliasing proof/world.c -o /tmp/world-check
/tmp/world-check
```

`proof/world.py` checks tick-zero framing and both snapshot headers, then tests a contested pickup, a one-tick change of winner, walking through an already consumed crystal, pause, retry and conflicting portals. Its campaign reads `proof/team.tsv`, a sparse list of held mask changes. Rows start at tick 1. The sentinel at tick 4,205 ends the run. The script independently reconstructs the fixture by staggering the upstream solo inputs, alternating painting duty and changing P2's approach to the first bend in Aurora Chute. It never changes actor poses or game state.

| Course | Finish tick | P1 credits | P2 credits |
| --- | ---: | ---: | ---: |
| Aerie Pass | 1,073 | 2 | 7 |
| Rime Crown | 2,318 | 6 | 5 |
| Aurora Chute | 3,470 | 6 | 7 |
| Starfall Vault | 4,204 | 6 | 1 |
| Total | | 20 | 20 |

The masks differ on 1,926 ticks. Two fresh worker runs returned identical length-prefixed frame hashes, 40 crystals and zero falls. Replacing P2's input with zero produced a visible total of 10 at tick 4,204. Replacing P1's with zero yielded 9. Both controls matter to this particular replay. A skilled player can still complete a course while the partner waits.

`proof/world.c` separately places players at specific ledges to test edge cases. It covers simultaneous pickups, both riders on moving platforms through a full cycle on both axes, separate checkpoints, double falls, collection during finish, banking on replay, pause and chute timing. It then checks shared state and serialization across 100,000 deterministic dual-input ticks in five areas, forcing 1,035 heap relocations.
