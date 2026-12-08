# omnipha/builder

Omnipha build tool. Fork of [pmbootstrap](https://gitlab.postmarketos.org/postmarketOS/pmbootstrap) (GPL-3.0), extended for the Omnipha goals:

- **Server profiles**: minimal headless target (sshd, no lockscreen, no UI required, optional console UI on the phone display)
- **Mobile interface sources**: future console UI builds use omnipha/deck, omnipha/keel and omnipha/rudder; their packaging is not implemented in this imported builder yet
- **Agent host profile**: adds container runtime, Node/Python toolchains, ready for Claude Code / Codex / OpenClaw / Hermes
- **SSH key injection at build time**: images boot reachable per SSH key, no password entry on the device ever
- **Headless CI mode**: non-interactive builds driven by GitHub Actions (see omnipha/images)

Upstream is tracked; we rebase our additions on upstream releases.


## Mobile interface stack

Omnipha's own mobile interface source projects are:

- [deck](https://github.com/omnipha/deck) — shell, fork of Phosh v0.59.0
- [keel](https://github.com/omnipha/keel) — Wayland compositor, fork of Phoc v0.59.0
- [rudder](https://github.com/omnipha/rudder) — on-screen keyboard, fork of Stevia v0.59.0

These are the sources for future mobile interface work. Existing device records that mention Phosh, Phoc or Stevia describe software that was actually tested or installed; they are not renamed by these repositories. Binary, package and session names in deck, keel and rudder are still the upstream names until a coordinated rename exists.

## Status
Imported at pmbootstrap 3.12.1. Omnipha extensions: planned (see issues).

## License
GPL-3.0-only (inherited from pmbootstrap).
