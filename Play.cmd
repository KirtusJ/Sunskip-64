@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 2
where py >nul 2>&1
if errorlevel 1 (
  python -B prepare.py
) else (
  py -3 -B prepare.py
)
if errorlevel 1 goto :noimage
if not defined OVMF set "OVMF=%CD%\firmware"
if not exist "%OVMF%\OVMF_CODE_4M.fd" goto :nofirmware
if not exist "%OVMF%\OVMF_VARS_4M.fd" goto :nofirmware
if not defined QEMU if exist "%ProgramFiles%\qemu\qemu-system-x86_64.exe" set "QEMU=%ProgramFiles%\qemu\qemu-system-x86_64.exe"
if not defined QEMU set "QEMU=qemu-system-x86_64.exe"
echo Tailorbird OS    /    In the guest open Menu, search for Sunskip, then press Enter.
"%QEMU%" -machine q35 -m 1024 -smp 2 -accel tcg,thread=multi -cpu max ^
  -drive "if=pflash,format=raw,readonly=on,file=%OVMF%\OVMF_CODE_4M.fd" ^
  -drive "if=pflash,format=raw,snapshot=on,file=%OVMF%\OVMF_VARS_4M.fd" ^
  -drive if=none,id=d0,format=raw,snapshot=on,file=Sunskip-64.iso ^
  -device virtio-blk-pci,drive=d0,bootindex=0 ^
  -vga none -device VGA,edid=on,xres=1280,yres=800,vgamem_mb=64 ^
  -netdev user,id=lan,restrict=on,ipv6=off -device virtio-net-pci,netdev=lan,romfile= -serial stdio
if errorlevel 1 goto :noqemu
popd
exit /b 0
:noimage
echo Check Python 3.9+ is installed and the whole Sunskip archive is extracted.
goto :fail
:nofirmware
echo Extract the firmware folder from the Sunskip archive.
echo Check OVMF_CODE_4M.fd and OVMF_VARS_4M.fd or set OVMF
echo to a directory containing a matching 4M pair.
goto :fail
:noqemu
echo QEMU could not start or closed with an error. Check the messages above.
echo Set QEMU to the full path of qemu-system-x86_64.exe if necessary.
:fail
popd
pause
exit /b 1
