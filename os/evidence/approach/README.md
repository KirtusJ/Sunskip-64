# Why the first checkpoint attempt stopped

These are five additional diagnostics from the same disk as the [accepted suite](../README.md). None contributes to the timed frame windows. The only correction was in the host [keyboard driver](../../tests/guest.py).

At tick 160 of the [first attempt](stall.log), the bird was on island 1. By the next serial sample, at tick 166, it had stepped onto the rising grass labelled 15. The driver treated that label as a count of collectible crystals. It steered to the centre and released the controls at tick 181, waiting for an impossible pickup. The game continued to run until the driver's 180-second timeout. The [serial capture](stall-serial.log.gz) contains the full sequence. The traceback uses project-relative filenames. Python fetched its source excerpts after the driver edit, so the excerpts are offset. The line numbers refer to the earlier driver and its timeout.

The [unchanged retry](retry.log) jumped at tick 162 before reaching the grass and completed the recovery. See the [retry trace](retry-serial.log.gz). The different sampling sequences matter because the test steers from periodic observations.

The serial fields `gx` and `gz` in [the game wrapper](../../sunskip.txt) identify the next storage slot. On ramp 15 they point to slot 16. The route in [motion.txt](../../../game/motion.txt) actually leads to island 2. The [driver change](walk.patch) makes the recovery test walk both grass ramps and keeps the other Aerie pilots moving when they land on either ramp. The guest executable, input mapping and simulation are unchanged. The [accepted recovery](../checkpoint.log) reached floors 0, 14, 1, 15 and 2, deliberately fell after checkpoint 5 and finished with all nine crystals.

Three more corrected trials ran concurrently. Each used a separate fresh overlay. All three reached the same five floors in order, fell once, restored the checkpoint and finished with nine crystals.

| Trial | Host observations | Guest serial |
| --- | --- | --- |
| 1 | [Driver](repeat-1.log) | [Trace](repeat-1-serial.log.gz) |
| 2 | [Driver](repeat-2.log) | [Trace](repeat-2-serial.log.gz) |
| 3 | [Driver](repeat-3.log) | [Trace](repeat-3-serial.log.gz) |

The [runtime record](../runtime.log) lists both driver digests. The earlier driver produced the first attempt, unchanged retry and all accepted runs except `checkpoint` and `lab`. The patch records the complete difference.
