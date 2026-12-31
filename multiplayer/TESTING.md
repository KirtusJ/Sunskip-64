# Building and testing Palace Duet

Run commands from `multiplayer/` on Linux x86-64. Use Python 3.12 for the recorded test configuration. Ordinary play only requires [the game dependency](game/requirements.txt).

## Verify the checkout

```sh
sha256sum --quiet -c SHA256SUMS
chmod +x game/server/duet game/server/sim game/upstream/tools/helio
python3 -B game/proof/world.py | cmp - game/proof/world.json
```

The last command reconstructs 4,204 pairs of inputs, runs the shared campaign twice, and checks that each seat alone falls short. Use [the worker tests](game/server/DUET.md#reproduce-the-linux-checks) from inside `game/` for collisions and simultaneous pickups.

## Build from source

Use a fresh copy of the tree for the build. The generator writes headers and binaries in place. Install GCC for the host and Zig for WebAssembly.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt ziglang==0.17.1
python game/rebuild.py
```

Use `--server` for a native-only build. The generator verifies the upstream subset, translates the game code, and emits separate simulation and rendering targets. To package a static browser client and a detached host separately, run

```sh
mkdir -p local-runs
python game/make_client.py local-runs/client.zip
python game/make_server.py local-runs/host.zip
```

The client defaults to the same origin at `/play`. For separate hosting use `--server` with the WebSocket URL when building the client and set the static page's exact origin with `--origin` on the host. HTTPS requires a working WSS endpoint and upgrade forwarding. All room members must reach the same process.

## Browser and network checks

With the test environment active, install Playwright Chromium or set `CHROME` to a compatible executable. The browser tests use software rendering.

```sh
python -m playwright install chromium
python -B tests/play_check.py
python -B tests/launch_check.py
python -B tests/firefox_check.py review/Firefox.mp4 | cmp - review/firefox-verified.json
```

The first check launches normal play from a different working directory and verifies two independent jumps. The second exercises the separate lab launcher with recording off and on. The last needs FFmpeg and FFprobe. See [recording details](firefox/README.md).

## Try a difficult connection

```sh
python lab.py --gold fixed --teal lossy --seed 610
```

Create the room in Gold's window and type the code in Teal's. Copying Gold's full link would route both players through the same adapter. Gold uses the supplied seed and Teal uses the next integer. Use `--no-browser` to print addresses, or `--record local-runs/my-test` to write to a new directory. Use Ctrl+C to stop.

| Preset | RTT, ms | Jitter per leg, ms | Random loss | Extra fault |
| --- | ---: | ---: | ---: | --- |
| loopback | 0 | 0 | 0% | |
| nearby | 24 | ±3 | 0.1% | |
| fixed | 50 | ±5 | 0.25% | |
| delay | 100 | 0 | 0% | |
| variable | 100 | ±20 | 0% | |
| lossy | 100 | ±20 | 2% | |
| distant | 180 | ±40 | 5% | |
| burst | 100 | ±20 | 0% | Drop five downstream first attempts |
| outage | 100 | ±20 | 0% | 350 ms blackout in both directions after 4.4 seconds |

These names refer to [lab settings](tests/scenarios.py). The lower-level [adapter](net/README.md) also accepts numerical overrides. Each browser connects over loopback. Only post-upgrade traffic crosses the controlled UDP link. The adapter models ordered recovery with acknowledgements and retries.

## Recreate the timing study

Choose fresh directories. Seeds select network decisions, while scheduling and rendering vary. The repository includes [pooled results](results/summary.json), [individual measurements](results/runs.json) and [the offline study](review/Network-study.html). Open the downloaded HTML locally. The full historical packet captures for the matrix are excluded. Rerunning these commands generates new captures.

```sh
python -B tests/trials.py local-runs/matrix 11923 27183 49451 73219 89357
python -B tests/analyze_runs.py local-runs/matrix local-runs
python -B tests/route.py local-runs/route loopback fixed delay variable lossy distant
python -B tests/route.py local-runs/route check
```

The campaign driver knows its future buttons. The [lookahead experiment](tests/lead.py) changes the test process only. The [movement expiry experiment](tests/lease_host.py) requires its matching test client. Neither changes the normal launcher. For the release and held-key comparison, run

```sh
python -B tests/release_key.py local-runs/release 322 641 955 1271 1604
LEASE=1 python -B tests/release_key.py local-runs/lease 322 641 955 1271 1604
python -B tests/held.py local-runs/held 322 641 955 1271 1604
```
