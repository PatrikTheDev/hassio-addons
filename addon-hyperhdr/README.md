# Home Assistant Add-on: HyperHDR

![Supports aarch64 Architecture][aarch64-shield]
![Supports amd64 Architecture][amd64-shield]

_Open-source ambient lighting with HDR tone mapping for Home Assistant._

## About

[HyperHDR](https://github.com/awawa-dev/HyperHDR) is an open-source ambient lighting implementation that synchronizes LEDs with your screen content. It started as a fork of Hyperion.NG and focuses on HDR and Dolby Vision (LLDV) sources: it has automatic tone mapping, LUT calibration for USB grabbers, and P010/NV12 video processing.

This add-on provides hardware-privileged access to video devices, SPI interfaces, and USB controllers for direct LED strip control from within Home Assistant. It uses the same container layout as the Hyperion.NG add-on in this repository.

## Web UI and ports

The add-on uses host networking. The Web UI is at `http://<host>:8090`, and HyperHDR also listens on 8092 (HTTPS), 19444 (JSON API), 19400 (flatbuffers) and, when enabled, 19445 (protobuf).

These are the same ports Hyperion.NG uses, so **stop the Hyperion.NG add-on before starting this one**. They cannot run at the same time.

## Data

HyperHDR stores its database in `/config/hyperhdr` (the `hyperhdr` folder in your Home Assistant configuration directory). The Hyperion.NG add-on's `/config/hyperion` folder is not touched.

## Admin password

Optionally set `admin_password` in the add-on configuration to bootstrap HyperHDR's administrator password on its first start. HyperHDR requires at least 8 characters. The add-on only changes the initial default password (`hyperhdr`); if HyperHDR already has a different password, it verifies the configured value and refuses to overwrite it when it does not match.

## Migrating from Hyperion.NG

There is no automatic import. HyperHDR forked from Hyperion.NG in 2020 and the two settings formats have diverged since, so a Hyperion database cannot be copied over. Set HyperHDR up from scratch in its Web UI; most settings have equivalents with similar names:

- **LED hardware**: choose the same controller type (WLED, Adalight, SPI, Philips Hue, ...) and enter the same host, port or device path.
- **LED layout**: both use the same geometry model, so entering the same LED counts per side, start position and direction reproduces the layout.
- **Image processing and smoothing**: these work differently in HyperHDR, so tune them again instead of copying values.

Keep the Hyperion.NG add-on installed (stopped) until you are happy with HyperHDR, so you can still look up your old settings.

## Support

- [HyperHDR discussions](https://github.com/awawa-dev/HyperHDR/discussions)
- [HyperHDR wiki](https://wiki.hyperhdr.eu/)

## License

MIT License

[aarch64-shield]: https://img.shields.io/badge/aarch64-yes-green.svg
[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
