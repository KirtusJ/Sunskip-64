# A palace mesh over private Ethernet

The launchers attach one Virtio Ethernet card to QEMU user networking. Tailorbird's ordinary DHCP client obtains **10.0.2.15**. Open Terminal inside Tailorbird and type `net` to see the active link, address and byte counts. **No internet** is expected. The emulated LAN has no route to the public Internet. The player launches with no listening service or port forward. The game loads its own packaged meshes and works without a server.

## Run the transfer experiment

Use the release folder on x86-64 Linux with Python 3.9+, Pillow and a QEMU build with user networking. The live export experiment additionally uses Blender on the **host**. Run these commands from the root of a trusted checkout with a fresh destination directory.

```sh
python3 -B prepare.py
python3 -B os/network/transfer.py Sunskip-64.iso ../network-proof --blender
```

For a transfer control without Blender, repeat the second line with a new directory and omit `--blender`. Both runs use the same guest image, packaged geometry and isolated network. The export script must reproduce the packaged bytes for the live experiment to proceed.

1. The driver starts the supplied disk in a temporary snapshot. It waits for the guest's DHCP address and opens Terminal with ordinary keyboard events. The screenshots show `version`, `shop list`, `net` and the actual transfer.
2. Terminal issues `get http://10.0.2.4/sun-1.hg sun-1.hg`. The host answers that single fixed request over QEMU's private link. In live mode the request starts headless Blender with automatic scripts disabled. The bundled [exporter](../../art/export.py) reads [Concert.blend](../../art/Concert.blend) and writes a new mesh in a temporary directory. No guest-controlled command, path or export option is used.
3. After saving the file, the guest compiles a short Humboldt checker entered via Terminal and Text. It reads the downloaded mesh as **data**, computes its SHA-256 with Tailorbird's own library and returns the digest followed by the raw bytes to **10.0.2.5**. The host requires the hash and full byte comparison to match [sun-1.hg](../../art/sun-1.hg).
4. The two test destinations exist only for this run. They use inherited local socket pairs, with no host TCP listener, shared folder, external service or Internet dependency. The normal game has neither endpoint. Closing QEMU discards the checker and the downloaded copy.

Read `receipt.txt` for the disk and mesh hashes, guest request, export duration including startup when applicable, and final comparison. The output also includes `catalogue.png`, `download.png`, `readback.png`, `serial.log` and, in live mode, `blender.log`. A slow host can exceed the 23-second bake limit or miss simulated keystrokes. Inspect the last capture and logs before interpreting a failure. A transfer time here includes driver scheduling and is unsuitable for measuring gameplay frame rate.

## Native application boundary

The tested host installation of Blender 4.3.2 is an x86-64 Linux ELF executable with the interpreter `/lib64/ld-linux-x86-64.so.2`. Its 51 direct shared-library dependencies include glibc, X11 and Python 3.13. Check a local installation with `readelf -l /usr/bin/blender` and `readelf -d /usr/bin/blender`.

Tailorbird 2.0.0 reports Humboldt 0.6, Emperor EH02 and Canary CN02. Its bundled shop lists Focus, Convert and Tally. The Terminal `run` path in `/system/programs/terminal.txt` translates HB03 bytecode or compiles Humboldt source. See also the programming guide inside the guest. No compatible Linux application loader or native Blender package was found in this image. **Blender runs on the host.** The network demo exercises a guest file transfer and verification of exactly the mesh that ships in the game. It does not replace the running game's geometry.
