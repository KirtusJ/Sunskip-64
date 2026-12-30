UEFI firmware for Sunskip 64

Play.sh and Play.cmd use this pair automatically. The boot code is
read-only and the variable store uses a temporary overlay. You can set
OVMF to a directory with your own matching pair under the same names.

Unmodified files from /usr/share/OVMF in Debian's ovmf package
2025.02-8+deb13u1, source package edk2

https://deb.debian.org/debian/pool/main/e/edk2/ovmf_2025.02-8+deb13u1_all.deb

SHA256
78e0d54df11fc77406cb7a0bc9a39e5bca6d1cbe06556b91d9a73491c52decdf  ovmf_2025.02-8+deb13u1_all.deb
624e06de18b4fa535e90db7160d00d3d07d206422b89999bf1e27d920264e4e0  OVMF_CODE_4M.fd
5d2ac383371b408398accee7ec27c8c09ea5b74a0de0ceea6513388b15be5d1e  OVMF_VARS_4M.fd

The original package copyright and conditions are in OVMF-NOTICES.txt.
The Apache 2.0 text referenced there is also enclosed. The packaging
tests and development tools are not included.

This product includes software developed by the OpenSSL Project
for use in the OpenSSL Toolkit (http://www.openssl.org/)
This product includes cryptographic software written by Eric Young
(eay@cryptsoft.com).
This product includes software written by Tim Hudson (tjh@cryptsoft.com).
