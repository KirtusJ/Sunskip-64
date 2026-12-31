# Palace Duet publication review

**Question.** Can the two-player game be added alongside the [original Palace revision](https://github.com/KirtusJ/Sunskip-64/commit/8646e1d72a7728ef43e14994fab5aee7fab45ab3) without changing the original launchers, game, disk or save behaviour?

**Scope.** Focused adversarial claim review, 30 December 2026. This is an internal publication check. The gameplay and network study are earlier experiments. The release checks below were run on Linux against the staged multiplayer tree.

| Possible failure | Check and result |
| --- | --- |
| Selecting Palace unexpectedly starts a web service | The original entry points stay in the root. Only navigation in README.md and CATALOGUE.md and their two Palace checksums change outside multiplayer. Duet has separate dependencies, processes and storage. |
| The public launcher depends on scratch files | Started the launcher from another working directory. Two Chromium processes joined by code and jumped independently. All 148 common snapshots agreed in that run. |
| Two cameras conceal two independent worlds | Replayed the 4,204-tick team route twice. The team obtained 40 crystals and zero falls. Neither single input stream reached 40. Native edge cases and 100,000 dual-input stress ticks passed. |
| Generated files differ from their sources | Rebuilt both Linux workers and the WebAssembly view from the pinned inputs. Their bytes matched. Both detached ZIP builders passed archive checks. |
| The footage is a replay page | The [uncut Firefox recording](Firefox.mp4) shows browser identification, URL entry, room creation, joining and live play. The [checker](../tests/firefox_check.py) decoded the movie and reproduced 1,558 recorded server states. |
| Network tooling is required for normal play | The public launcher uses the game service directly. The lab uses separate loopback adapters. Its two-browser checks passed with recording on and off. The adapter fixture and readback both passed. |

## Network findings

The [interactive study](Network-study.html) shows five seeds across nine Chromium link conditions. All 41,129 common state bodies matched replay. One of Teal’s 450 jumps was missing from its own WebGL submission history despite all 53 airborne states reaching that browser. The other player saw it. Median send-to-submission latency rose from 25.6 ms on the local relay to 379.3 ms on the 180 ms, ±40 ms, 5% loss setting.

The [movement experiment](../results/lease.json) reduced delayed motion but cut intentional movement from a median of 85 ticks to 59 during a [held-key test](../results/holds.json). It remains outside normal play. The [scheduled controller](../results/lead.json) cannot establish human responsiveness. A previous Chromium target crash remains unexplained after nine original and six experimental handover attempts succeeded. The proposed admission change is excluded.

These tests used one Linux machine, software graphics and controlled local packet discards. They establish neither real internet performance nor competitive fairness. Windows execution, hardware GPU performance, physical LAN play and a public server remain unverified in this publication check. The Tailorbird guest was outside the execution scope. Its preservation is a Git tree comparison.

[How to repeat the checks](../TESTING.md) · [Game instructions](../README.md) · [Original Palace publication record](../../review/publication/README.md)
