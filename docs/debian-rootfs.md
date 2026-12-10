# Debian rootfs-only build path

This is a minimal Debian 13 (`trixie`) root filesystem builder. It sits beside the existing pmbootstrap code and does not replace it. pmbootstrap remains the transitional Alpine/postmarketOS path.

The builder calls `mmdebstrap` in rootless `unshare` mode and writes one compressed tarball:

```text
<output>/debian-rootfs-<suite>-<arch>.tar.xz
```

It does not create a disk image, partition table, kernel, initramfs, or flashable phone image. It does not mount or write a block device, install host packages, inject SSH keys, copy firmware, or perform a device test. A successful archive only means that mmdebstrap completed; it has not been booted.

## Requirements

- `mmdebstrap`
- for a non-native architecture, the user-mode emulator registered for that architecture, normally provided by `qemu-user-static`
- working unprivileged user namespaces and subordinate UID/GID mappings (`newuidmap`/`newgidmap` from `uidmap`)

The command does not install these dependencies. On a host without them it exits with an error before changing the output.

## Usage

```sh
python3 -m debian_rootfs \
  --suite trixie \
  --arch arm64 \
  --package ca-certificates \
  --package systemd-sysv \
  --package systemd-timesyncd \
  --output /path/to/dedicated-output-directory
```

Defaults are Debian `trixie`, `arm64`, the `minbase` variant, the `main` component, packages `ca-certificates`, `systemd-sysv`, and `systemd-timesyncd`, and mirror `http://deb.debian.org/debian`. Repeat `--package` or `--component` to change the selected sets. Supported suites are `trixie`, `bookworm`, and `sid`; supported architectures are `amd64`, `arm64`, `armhf`, `i386`, and `riscv64`.

## Safe reruns

- `auto` (default) refuses to replace a completed archive.
- `--output-mode overwrite` replaces that archive.
- `--output-mode reuse` returns the completed archive without running mmdebstrap.

A failed run deletes its temporary partial archive. Output must be a dedicated directory below a parent directory, so paths such as `/` and `/tmp` are refused. The implementation was adapted only from the generic mmdebstrap portion of the p3s rescue rootfs script in `omnipha/linux-samsung-s21-exynos2100` (`cca7fb38d49e6d634c3a2067a94951d006d7de39`); device paths, firmware, SSH material, image creation, mounts, and flash behavior were intentionally excluded.

## Limits

- No Omnipha profile, package repository, SSH-key injection, or mobile interface integration is implemented.
- No phone image is produced and no device or emulator boot test is performed.
- Host availability decides whether an actual bootstrap can run. On the development host checked with this change, `mmdebstrap`, `uidmap`, and `qemu-user-static` were not installed, and unprivileged user namespaces were not permitted (`unshare` failed writing `/proc/self/uid_map`). No host packages were installed. Unit tests cover argument validation, command generation, and failure handling independently of that availability.
