# Sustained courtyard rotation

[Window statistics](windows.csv) · [Timing driver output](orbit.log) · [Serial record](serial.log.gz) · [Pacing report](pace.log)

The run produced 10800 frames over 180.377062 measured seconds, averaging **59.87458 FPS**. The median gap was 16.663 ms, p95 was 17.974 ms and the longest gap was 54.45 ms. Of 10764 intervals, 15 exceeded 25 ms.

We booted a clean extraction of the game on the Linux host. The driver held W and E in Sun Court. Its only change from [guest.py](../../os/tests/guest.py) was increasing the number of running-orbit measurements from 3 to 36. Each sample spans just over five seconds of host time. The keys remain down during the short settling gaps between measurements. Those gaps do not enter the averages. A missing simulation tick, a long compositor interval and a reduction in host throughput are different observations.

This test overlapped the campaign replay, shortcut trials and camera visibility sweeps for part of its duration. It supplies an additional observation under varying load. It should be considered separately from the [controlled measurements](../../os/evidence/README.md). The serial log uses the guest clock. Acknowledgements are from the compositor. The experiment does not time physical scanout.

## Read the CSV

Rows 0 through 35 give individual windows. Each group row pools six consecutive windows. The final row pools all 36. Do not add group rows to the individual counts. The over-budget column counts active frame work longer than 1/60 s. Interval statistics omit the gap leading into each window. Percentiles use nearest ranks with no interpolation.

From the extracted root on Linux, recount with Python.

```sh
python3 -B review/long-run/tally.py > ../long-run.csv
cmp ../long-run.csv review/long-run/windows.csv
python3 -B os/tests/pace.py review/long-run/orbit.log review/long-run/serial.log.gz > ../long-pace.log
cmp ../long-pace.log review/long-run/pace.log
```

To repeat the experiment with the same input and window count, use the bundled firmware and an unused destination directory. The test below only changes the loop whose next line starts the native courtyard throughput measurement.

```sh
python3 -B prepare.py
sed '/for index in range(3):/{N;/court-native/s/range(3)/range(36)/;P;D;}' os/tests/guest.py > ../long.py
OVMF="$PWD/firmware" python3 -Bu ../long.py Sunskip-64.iso ../rerun orbit > ../rerun.log
python3 -B os/tests/pace.py ../rerun.log ../rerun/serial.log
```

The evidence directory was appended after exercising the extracted package. The final comparison requires every source file, model, executable, disk and launcher in that extraction to match the delivery byte for byte.
