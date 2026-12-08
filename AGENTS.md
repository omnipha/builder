# AGENTS.md — omnipha/builder

Python CLI tool (fork of pmbootstrap). Entry point: pmbootstrap.py / pmb/.

## Debian direction
- Target base is Debian. The pmbootstrap fork (pmb/, APKBUILD, Alpine/postmarketOS packages) is the old transitional path.
- pmbootstrap cannot build Debian. The separate `debian_rootfs` package builds only a root filesystem archive; never describe its output as a bootable image, package integration, or device test.
- Do not rewrite historical results that were produced with the Alpine/postmarketOS path.

## Layout
- pmb/ — package code (config, install, flasher, parse, build)
- pmb/config/ — defaults, device/UI selection
- Tests: pmb/test/ (pytest)

## Omnipha extensions (planned; open issues before implementing)
1. `--profile server|agent-host|console-ui` selecting package sets and services
2. `--ssh-pubkey <file|url>` injected into the image at install time
3. `--non-interactive` full CI mode (no prompts, fail-fast)

## Conventions
- The target mobile interface sources are omnipha/deck, omnipha/keel and omnipha/rudder. Do not add or claim package integration until an issue implements it.
- Keep diff to upstream minimal; upstreamable changes go upstream first when sensible.
- Run `pytest pmb/test` before committing (needs pmaports checkout).
- One feature per PR. Sign commits.
