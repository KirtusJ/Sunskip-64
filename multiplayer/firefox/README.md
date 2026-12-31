# Opening the game in Firefox

[Session metadata](../results/firefox/session.json) identifies Mozilla Firefox ESR 153.9.0, different Linux process and window IDs, the application and browser engine digests, profile policy, game worker and relay digests, window placement, two endpoint addresses and final titles for room FM7323. [Independent readback](../review/firefox-verified.json) checks the movie, server and link records. This is separate from the Chromium sampling matrix.

| Approximate time | Evidence in Firefox.mp4 |
|---|---|
| 00:00–00:04 | Two troubleshooting pages and the Firefox About dialog |
| 00:05–00:09 | Keyboard navigation to 127.0.0.1 on two different ports |
| 00:09–00:12 | Create room on Gold and enter FM7323 on Teal |
| 00:13–00:18 | Both birds jump, then Gold enters Aerie Pass |
| 00:19–00:25 | Different paths on the same course, one Teal credit |
| 00:25–00:29 | Gold opens the map, Teal closes it and returns both to court |
| 00:30–00:37 | Teal chooses Aurora Chute. Two viewpoints show the slide |

One uncut FFmpeg X11 screen recording with browser toolbars and pointer. H.264 in MP4, 1920 × 960, 889 frames, 37.083 seconds, no audio. The requested capture cadence was 24 frames/s. X11 shared memory capture was unavailable, so FFmpeg fell back to ordinary capture. The maximum timestamp interval was 83.33 ms. Neither the cadence nor game frame rate was inferred from the other. The footage was automated via ordinary X11 input on a virtual display, with no code injected into either Firefox window. It is a live server session.

The original recording has SHA-256 `a4478d18a9c226dfb572e43460109aaead238d43911bab468b3f1c743020c052`. Run the following from the multiplayer directory.

```sh
python -B tests/firefox_check.py review/Firefox.mp4
```

This checks file identity, stream metadata, decoding, timestamps, window records, ordered transport counters and all 1,558 native states. Visual inspection is still required to identify what the film shows. File hashes bind these supplied records and do not constitute independent platform attestation.

## Repeating the capture

Use a dedicated, disposable Linux test environment with Firefox ESR, Xvfb with GLX and Mesa software graphics, xauth, xdotool, xwininfo, FFmpeg with libx264, FFprobe and the game's Python dependency. The test platform lacked local UNIX display sockets. The recorder starts an X server using a temporary Xauthority cookie and TCP display transport. Use an isolated machine with no inbound network access. The game links use loopback. Prepare a separate extracted Firefox ESR installation with libxul.so adjacent to its executable. The script requires its distribution/policies.json to match the supplied policy. Leave existing personal installations alone.

```sh
export FIREFOX=/path/to/disposable/firefox-esr
mkdir -p "$(dirname "$FIREFOX")/distribution"
cp firefox/policies.json "$(dirname "$FIREFOX")/distribution/policies.json"
python firefox/record.py new-take --display 93 --seed 610
python tests/firefox_check.py new-take/firefox.mp4 new-take
```

The recorder creates two temporary profiles from profile.js. This take used a dedicated local-only ESR setup with telemetry and updating disabled and external proxy destinations unavailable. English menus, the browser version, pixel coordinates and system timing matter. Check the new frames and server outcome before treating a retake as equivalent. Ports 8765, 8790 and 8791 must be available.
