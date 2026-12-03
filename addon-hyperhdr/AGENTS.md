# HyperHDR Add-on Guidance

## Structure

- `config.yaml` defines the 22.0.0 add-on metadata for `amd64` and `aarch64`.
- `Dockerfile` uses the explicitly pinned multi-architecture base `ghcr.io/home-assistant/base-debian:bookworm-2026.06.0`.
- `download-hyperhdr.sh` maps Home Assistant architectures to the upstream `HyperHDR-<version>.bookworm-<arch>.tar.gz` archives (`x86_64`, `aarch64`) from the `v<version>.0` release tag, and validates downloads before extraction. Its `DEBIAN_RELEASE` must match the base image.
- `run.sh` must remain a root entrypoint and store persistent configuration in `/config/hyperhdr`.

## Releases and Builds

- The generic published image is `ghcr.io/patrikthedev/addon-hyperhdr`.
- The GitHub Actions workflow builds supported architectures with `home-assistant/builder` composite actions and publishes the multi-architecture manifest only from `main`.
- Only stable releases are supported. Upstream tags them `vX.Y.Z.0`; betas carry a suffix and are sometimes not marked as prereleases. `update-hyperhdr-version.sh` picks the newest stable tag and validates both bookworm archives before changing `config.yaml`.
- Preserve the build-time `hyperhdr --version` and `ldd` checks. HyperHDR's archive bundles Qt and most libraries; `libasound2`, `libftdi1-2` and `libsystemd0` are loaded at runtime and must stay installed.

## Runtime Contract

- Host networking exposes HyperHDR's fixed listeners directly (8090, 8092, 19400, 19444, 19445). They collide with the Hyperion.NG add-on, so only one can run at a time.
- `admin_password` bootstraps only HyperHDR's initial default password (`hyperhdr`); preserve the refusal to replace an existing non-default password.
- On a fresh database HyperHDR accepts JSON API connections before it answers them, so readiness is a response to `newPasswordRequired`, not an open port.
- Preserve the existing privileged capabilities, UART/USB/video/GPIO settings, and device declarations.
