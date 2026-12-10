# Copyright 2026 Omnipha Developers
# SPDX-License-Identifier: GPL-3.0-or-later

import subprocess
from pathlib import Path

import pytest

from debian_rootfs.builder import RootfsBuildError, build, mmdebstrap_command, parse_args


def _request(tmp_path: Path, *extra: str):
    return parse_args(["--output", str(tmp_path / "out"), *extra])


def test_defaults_generate_rootless_arm64_command(tmp_path: Path) -> None:
    request = _request(tmp_path)
    command = mmdebstrap_command(request, tmp_path / "archive.tar.xz")

    assert command == [
        "mmdebstrap",
        "--mode=unshare",
        "--format=tar",
        "--variant=minbase",
        "--architectures=arm64",
        "--components=main",
        "--include=ca-certificates,systemd-sysv,systemd-timesyncd",
        "trixie",
        str(tmp_path / "archive.tar.xz"),
        "http://deb.debian.org/debian",
    ]


def test_custom_suite_arch_and_packages(tmp_path: Path) -> None:
    request = _request(
        tmp_path,
        "--suite",
        "bookworm",
        "--arch",
        "amd64",
        "--component",
        "main",
        "--component",
        "contrib",
        "--package",
        "bash",
        "--package",
        "coreutils",
        "--package",
        "bash",
    )

    assert request.suite == "bookworm"
    assert request.arch == "amd64"
    assert request.components == ("main", "contrib")
    assert request.packages == ("bash", "coreutils")
    assert "--include=bash,coreutils" in mmdebstrap_command(request, tmp_path / "x")


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--suite", "unstable"),
        ("--suite", "../trixie"),
        ("--arch", "all"),
        ("--arch", "arm64;rm"),
        ("--package", "sudoers.d/evil"),
        ("--package", "openssh-server --evil"),
        ("--component", "nonexistent"),
        ("--mirror", "file:///tmp/debian"),
        ("--mirror", "http://example.test/debian;touch"),
    ],
)
def test_rejects_invalid_arguments(tmp_path: Path, option: str, value: str) -> None:
    with pytest.raises(RootfsBuildError):
        _request(tmp_path, option, value)


def test_rejects_duplicate_component(tmp_path: Path) -> None:
    with pytest.raises(RootfsBuildError, match="duplicate component"):
        _request(tmp_path, "--component", "main", "--component", "main")


def test_refuses_existing_archive_without_explicit_mode(tmp_path: Path) -> None:
    output = tmp_path / "out"
    output.mkdir()
    archive = output / "debian-rootfs-trixie-arm64.tar.xz"
    archive.write_bytes(b"already-built")
    calls: list[list[str]] = []

    def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    with pytest.raises(RootfsBuildError, match="already exists"):
        build(_request(tmp_path), runner=runner)
    assert calls == []


def test_reuse_returns_existing_archive_without_running(tmp_path: Path) -> None:
    output = tmp_path / "out"
    output.mkdir()
    archive = output / "debian-rootfs-trixie-arm64.tar.xz"
    archive.write_bytes(b"already-built")

    result = build(_request(tmp_path, "--output-mode", "reuse"), runner=_fail_if_called)
    assert result == archive


def test_failed_build_removes_partial_archive(tmp_path: Path) -> None:
    output = tmp_path / "out"

    def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
        Path(command[-2]).write_bytes(b"partial")
        return subprocess.CompletedProcess(command, 1, "", "mirror unavailable")

    with pytest.raises(RootfsBuildError, match="mirror unavailable"):
        build(_request(tmp_path), runner=runner)
    assert list(output.iterdir()) == []


def test_successful_build_replaces_partial_with_named_archive(tmp_path: Path) -> None:
    def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
        Path(command[-2]).write_bytes(b"rootfs-bytes")
        return subprocess.CompletedProcess(command, 0, "", "")

    result = build(_request(tmp_path), runner=runner)
    assert result.name == "debian-rootfs-trixie-arm64.tar.xz"
    assert result.read_bytes() == b"rootfs-bytes"
    assert list(result.parent.iterdir()) == [result]


def test_partial_target_keeps_xz_extension_for_mmdebstrap_compression(tmp_path: Path) -> None:
    seen: list[str] = []

    def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
        seen.append(command[-2])
        Path(command[-2]).write_bytes(b"x")
        return subprocess.CompletedProcess(command, 0, "", "")

    build(_request(tmp_path), runner=runner)
    assert seen[0].endswith(".tar.xz")
    assert seen[0] != str(tmp_path / "out" / "debian-rootfs-trixie-arm64.tar.xz")


def test_refuses_unsafe_output_directories(tmp_path: Path) -> None:
    with pytest.raises(RootfsBuildError, match="dedicated subdirectory"):
        build(parse_args(["--output", "/"]))
    with pytest.raises(RootfsBuildError, match="dedicated subdirectory"):
        build(parse_args(["--output", "/tmp"]))
    file_output = tmp_path / "not-a-directory"
    file_output.write_text("x", encoding="utf-8")
    with pytest.raises(RootfsBuildError, match="not a directory"):
        build(parse_args(["--output", str(file_output)]))


def test_missing_mmdebstrap_is_reported_without_installing(tmp_path: Path) -> None:
    with pytest.raises(RootfsBuildError, match="not installed"):
        build(_request(tmp_path, "--mmdebstrap", "mmdebstrap-definitely-missing"))


def _fail_if_called(_command: list[str]) -> subprocess.CompletedProcess[str]:
    raise AssertionError("mmdebstrap must not run")
