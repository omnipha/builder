# Copyright 2026 Omnipha Developers
# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal Debian rootfs-only builder.

This package is intentionally separate from the transitional pmbootstrap path.
It builds only a Debian root filesystem archive and does not create, flash, or
test a phone image.
"""

from debian_rootfs.builder import RootfsBuildError, build, main, parse_args

__all__ = ["RootfsBuildError", "build", "main", "parse_args"]
