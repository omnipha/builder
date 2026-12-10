# Copyright 2026 Omnipha Developers
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a minimal Debian root filesystem archive with mmdebstrap.

The implementation is deliberately rootfs-only. It accepts a suite, architecture,
and package set, writes a compressed tarball under a caller-selected output
directory, and never mounts or writes a block device. Device-specific paths,
firmware, SSH material, and flash operations do not belong here.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SUITE = "trixie"
DEFAULT_ARCH = "arm64"
DEFAULT_MIRROR = "http://deb.debian.org/debian"
DEFAULT_VARIANT = "minbase"
DEFAULT_COMPONENTS = ("main",)
DEFAULT_PACKAGES = ("ca-certificates", "systemd-sysv", "systemd-timesyncd")
ALLOWED_SUITES = frozenset({"trixie", "sid", "bookworm"})
ALLOWED_ARCHES = frozenset({"amd64", "arm64", "armhf", "i386", "riscv64"})
ALLOWED_VARIANTS = frozenset({"apt", "custom", "essential", "minbase", "buildd", "important", "standard"})
ALLOWED_COMPONENTS = frozenset({"main", "contrib", "non-free", "non-free-firmware"})
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")
PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")
MIRROR_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(?::\d+)?(?:/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,=%-]*)?$")
OUTPUT_MODES = ("auto", "overwrite", "reuse")
Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


class RootfsBuildError(RuntimeError):
    """A caller-controlled rootfs build cannot proceed safely."""


@dataclass(frozen=True)
class RootfsRequest:
    """Validated inputs for one rootfs-only build."""

    suite: str
    arch: str
    mirror: str
    variant: str
    components: tuple[str, ...]
    packages: tuple[str, ...]
    output: Path
    output_mode: str
    mmdebstrap: str


def _run(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        list(command), check=False, capture_output=True, text=True, stdin=subprocess.DEVNULL
    )


def _name(value: str, label: str) -> str:
    if not NAME_RE.fullmatch(value):
        raise RootfsBuildError(f"invalid {label}: {value!r}")
    return value


def _packages(values: Sequence[str]) -> tuple[str, ...]:
    if not values:
        raise RootfsBuildError("at least one package is required")
    packages: list[str] = []
    for value in values:
        if not PACKAGE_RE.fullmatch(value):
            raise RootfsBuildError(f"invalid package name: {value!r}")
        if value not in packages:
            packages.append(value)
    return tuple(packages)


def parse_args(argv: Sequence[str] | None = None) -> RootfsRequest:
    """Parse and validate command-line arguments without running a build."""
    parser = argparse.ArgumentParser(
        prog="python3 -m debian_rootfs",
        description="Build a minimal Debian root filesystem archive. This is rootfs-only and does not create a bootable phone image.",
    )
    parser.add_argument("--suite", default=DEFAULT_SUITE, help="Debian suite (default: trixie)")
    parser.add_argument("--arch", default=DEFAULT_ARCH, help="Debian architecture (default: arm64)")
    parser.add_argument("--mirror", default=DEFAULT_MIRROR, help="HTTP(S) Debian mirror")
    parser.add_argument("--variant", default=DEFAULT_VARIANT, choices=sorted(ALLOWED_VARIANTS))
    parser.add_argument(
        "--component",
        action="append",
        dest="components",
        default=[],
        help="Archive component; repeat to add more (default: main)",
    )
    parser.add_argument(
        "--package",
        action="append",
        dest="packages",
        default=[],
        help="Package to include; repeat for each package (default: ca-certificates systemd-sysv systemd-timesyncd)",
    )
    parser.add_argument("--output", required=True, help="Output directory for the rootfs archive")
    parser.add_argument(
        "--output-mode",
        choices=OUTPUT_MODES,
        default="auto",
        help="auto refuses a completed archive, overwrite replaces it, reuse returns it",
    )
    parser.add_argument("--mmdebstrap", default="mmdebstrap", help="mmdebstrap executable name or path")
    args = parser.parse_args(argv)

    suite = _name(args.suite, "suite")
    if suite not in ALLOWED_SUITES:
        raise RootfsBuildError(f"unsupported suite: {suite}")
    arch = _name(args.arch, "architecture")
    if arch not in ALLOWED_ARCHES:
        raise RootfsBuildError(f"unsupported architecture: {arch}")
    if not MIRROR_RE.fullmatch(args.mirror):
        raise RootfsBuildError(f"invalid mirror URL: {args.mirror!r}")
    components = tuple(args.components) if args.components else DEFAULT_COMPONENTS
    unknown_components = [item for item in components if item not in ALLOWED_COMPONENTS]
    if unknown_components:
        raise RootfsBuildError(f"unsupported component: {unknown_components[0]}")
    if len(set(components)) != len(components):
        raise RootfsBuildError("duplicate component")
    mmdebstrap = args.mmdebstrap
    if not mmdebstrap or any(char in mmdebstrap for char in "\x00\n\r"):
        raise RootfsBuildError("invalid mmdebstrap command")
    return RootfsRequest(
        suite=suite,
        arch=arch,
        mirror=args.mirror,
        variant=args.variant,
        components=components,
        packages=_packages(tuple(args.packages) if args.packages else DEFAULT_PACKAGES),
        output=Path(args.output),
        output_mode=args.output_mode,
        mmdebstrap=mmdebstrap,
    )


def archive_name(request: RootfsRequest) -> str:
    """Return the stable rootfs-only archive filename for a request."""
    return f"debian-rootfs-{request.suite}-{request.arch}.tar.xz"


def mmdebstrap_command(request: RootfsRequest, target: Path) -> list[str]:
    """Build the exact mmdebstrap command without executing it."""
    return [
        request.mmdebstrap,
        "--mode=unshare",
        "--format=tar",
        "--variant=" + request.variant,
        "--architectures=" + request.arch,
        "--components=" + ",".join(request.components),
        "--include=" + ",".join(request.packages),
        request.suite,
        str(target),
        request.mirror,
    ]


def _require_mmdebstrap(command: str) -> None:
    if os.path.sep in command:
        if not os.access(command, os.X_OK):
            raise RootfsBuildError(f"mmdebstrap is not executable: {command}")
        return
    if shutil.which(command) is None:
        raise RootfsBuildError(
            "mmdebstrap is not installed. Install mmdebstrap and, for a non-native architecture, "
            "its registered user-mode emulator such as qemu-user-static. No packages were installed automatically."
        )


def _validate_output(output: Path) -> Path:
    if output.exists() and not output.is_dir():
        raise RootfsBuildError(f"output path exists and is not a directory: {output}")
    resolved = output.resolve(strict=False)
    if resolved == Path("/") or len(resolved.parts) < 3:
        raise RootfsBuildError(f"refusing output directory outside a dedicated subdirectory: {output}")
    return resolved


def build(
    request: RootfsRequest,
    *,
    runner: Runner | None = None,
    dry_run: bool = False,
) -> Path:
    """Create or safely reuse one rootfs archive and return its path."""
    output = _validate_output(request.output)
    destination = output / archive_name(request)
    if destination.exists():
        if request.output_mode == "reuse":
            return destination
        if request.output_mode != "overwrite":
            raise RootfsBuildError(
                f"completed rootfs archive already exists: {destination}. Use --output-mode overwrite or reuse."
            )
    if dry_run:
        return destination
    if runner is None:
        _require_mmdebstrap(request.mmdebstrap)
        runner = _run
    output.mkdir(parents=True, exist_ok=True)
    # mmdebstrap picks compression from the target extension, so the partial keeps .tar.xz.
    fd, temporary_name = tempfile.mkstemp(prefix=".partial-", suffix="-" + destination.name, dir=output)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        command = mmdebstrap_command(request, temporary)
        result = runner(command)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "mmdebstrap failed").strip()
            raise RootfsBuildError(detail)
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RootfsBuildError("mmdebstrap produced an empty rootfs archive")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def main(argv: Sequence[str] | None = None) -> int:
    """Run one rootfs-only build and report its archive path."""
    try:
        destination = build(parse_args(argv))
    except RootfsBuildError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"rootfs-only archive: {destination}")
    print("This is not a bootable phone image and has not been device-tested.")
    return 0
