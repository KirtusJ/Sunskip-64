# Duet network tests

This directory contains a loopback-only adapter for the Sunskip Palace service, a recording checker, a two-seat socket test and independent binary fixtures. The game requires no modifications. The adapter uses Python 3.11 or later and its standard library. The socket fixtures additionally use websockets 16.0.

**Scope.** Browser and service connections use the host's ordinary loopback TCP sockets. Between them the adapter sends real local UDP datagrams carrying the original WebSocket frames. The receiving endpoint deliberately discards selected datagrams before processing them. A small ordered delivery protocol adds acknowledgements, retries and buffering. This exercises real game traffic under controlled disruptions. All endpoints run on one computer. Kernel TCP packets and internet routing were outside this test. The process lacked the kernel capabilities required to configure netem on the host.

## Start a test

Run these in separate terminals from the directory that contains game and net. Choose unused ports. The server and adapter must be able to reach one another on the same loopback interface.

```sh
python game/serve.py --port 8765
```

```sh
python net/link.py --listen 8790 --target 8765 --profile mobile --seed 64 --log local.jsonl
```

Open [the local front door](http://127.0.0.1:8790/) in both browsers and join by code. To use a different connection for each player, run a second adapter on a different listen port and point it at the same target. Use different seeds for independent first-connection draws. The static page's own origin determines its default WebSocket URL. An explicit server override pointing directly at the service bypasses the adapter.

Stop the adapter with Ctrl+C or SIGTERM before checking the recording.

```sh
python net/analyze.py local.jsonl
```

The adapter records segment identifiers, event times, frame lengths, delivery statistics and impairment decisions. It does not record message bodies, room identifiers, reconnect handles or addresses. A selected log file is overwritten at launch. Keep just one run per log. The checker accepts gzip or plain JSON Lines and expects complete start, summary and stop markers.

## Parameters and assumptions

| Preset | Nominal round trip | Uniform jitter per direction | Independent loss per attempt |
| --- | ---: | ---: | ---: |
| clean | 0 ms | 0 ms | 0% |
| home | 40 ms | ±5 ms | 0.5% |
| mobile | 100 ms | ±20 ms | 2% |
| rough | 180 ms | ±40 ms | 5% |

These names are illustrative test conditions. They are neither measurements of a specific carrier nor empirical population averages. Override any value with `--rtt` and `--jitter` in milliseconds or `--loss` in percent. Jitter must be no greater than half of the base round trip. Delay is sampled independently for each transmission, including acknowledgements. Its nominal one-way value is half the supplied RTT. The two directions' jitter samples need not cancel. Actual measurements include scheduling and local CPU overhead.

- **Finite burst.** `--burst-at 150 --burst-count 5 --burst-direction down` discards the first attempt of segments 150 through 154 in each connection. It leaves their retry attempts subject to the other settings. IDs begin at 1 after the upgrade and include application text, binary and WebSocket control frames.
- **Time window.** `--blackout-at 5000 --blackout-ms 350 --blackout-direction down` discards all datagrams physically arriving on the downlink from 5,000 ms inclusive to 5,350 ms exclusive after each upgrade. This includes game snapshots and transport acknowledgements of the other direction's input. Use up, down or both. The window starts separately for every WebSocket connection. A reconnect creates a new connection. The measurement depends on actual receiver timing.
- **Repeatability.** The seeded random draw depends on seed, connection number, data direction, segment number, attempt and ACK flag. The same identities yield the same random choices on the tested Python version. A retry or the timing of new inputs can change which identities are generated. A timed blackout can affect different segments between runs. Compare observed traces as well as nominal settings.

## What each packet means

The HTTP request, static assets and WebSocket upgrade go straight to the game service. Once the server accepts /play, the adapter reads complete WebSocket frames without decoding their content. A frame is divided into consecutive chunks of at most 1,200 bytes. Each chunk crosses a pair of local UDP sockets with an additional 10-byte test header. The adapter uses separate data/ACK endpoints in each direction. It preserves the original frame header, masking and payload, and releases each byte in order once. The WebSocket size guard accepts payloads up to 65,535 bytes for these local tests.

The receiver acknowledges each valid chunk, including duplicates. The sender retransmits after three distinct later acknowledgements or on a timeout. The initial timeout in milliseconds is the larger of 100 and `RTT + 4 × jitter + 20`. It doubles on successive retries up to eight times that initial interval. There are at most eight transmission attempts per segment. Reaching the limit closes the flow. At most 64 unacknowledged segments and 64 positions beyond the receiver's ordered prefix may be outstanding.

The test link uses selective repeat with per-segment ACKs. It models ordered-stream blocking behind a missing chunk. It does not emulate a particular kernel's congestion window, adaptive RTT estimator, delayed ACKs, packetization, pacing, congestion response or queue discipline. No independent bandwidth limit is configured. The service can stop emitting snapshots if it is busy or waiting for a player. The browser may draw fewer frames than the number it receives.

## Reading the evidence

In each log, **direction** names the data leg. An ACK for up travels physically down. The ACKs in this adapter are separate from the two game input acknowledgements in DUO1 messages.

- **send** schedules a datagram. **selected** records the independent loss decision. **drop** is recorded when a receiving endpoint actually discards it. Additional burst or blackout drops carry a cause. Counts can differ at shutdown if scheduled transmissions never reach the receiver.
- **receive** marks the first valid copy. **duplicate** marks a later copy. **deliver** records the ordered onward write to the local stream. Its **ms** starts at first adapter intake of that segment. **wait_ms** starts at first valid receipt. A long wait can occur even for an intact packet when an earlier one was dropped.
- **ack** records the first successful transport acknowledgement for a segment. **retry** records a timer or sequence gap. Reordered ACKs alone can trigger a resend. Retry counts cannot be used as packet-loss counts.
- **summary** includes outstanding segments at shutdown. A lost ACK can leave a delivered segment unacknowledged. A closing peer can leave traffic in transit. These counters are distinct from how many complete snapshots each game page displayed.
- `analyze.py` checks seeded decisions, explicit fault bounds, ordered release, sizes and counters. It reports nearest-rank quantiles. The observed data loss rate divides data drops by data datagrams arriving at the test receiver, including retries and duplicates. The gap statistic includes quiet intervals at the sender. None of these numbers measures monitor presentation latency.

## Repeat the adapter checks

From the multiplayer directory with the test dependencies installed, use a fresh output path.

```sh
python net/exercise.py local-runs/controls
python net/exercise.py local-runs/controls --readback
```

[Browser tests and lab presets](../TESTING.md) · [Measured results](../review/README.md)
