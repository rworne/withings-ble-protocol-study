# Withings BLE Protocol Study

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

**Independent research into the Bluetooth Low Energy protocols used by Withings health-monitoring devices.**

## Scope and disclosure policy

This study documents BLE interoperability through packet captures, experiments on personally owned hardware and static firmware analysis. It describes credential roles, authentication exchanges and general storage characteristics. It omits secret values, device-internal credential identifiers, implementation addresses, retrieval procedures and privileged diagnostic operations. Protocol identifiers and byte offsets in transmitted messages remain part of the specification.

**Requests for firmware files, firmware download URLs, certificate contents, private keys or other secrets will not be fulfilled.**

**For practical answers about custom firmware, regional features and independent operation, see the [TL;DR / owner FAQ](docs/TLDR.md).**

This repository documents an educational investigation into how Withings devices communicate over Bluetooth Low Energy (BLE), including device discovery, authentication, provisioning, user configuration, measurement retrieval, and binary signal transfers.

The objective is to document observed protocol behavior and provide enough technical information for other developers and researchers to reproduce, verify, and extend the findings.

**This is an independent research project and is not affiliated with, endorsed by, or supported by Withings.**

**New tool:** [Body Scan 2 WPP Protocol Emulator for Raspberry Pi 4](tools/BodyScan-2-WPP-Emulator/README.md) — simulates an existing scale for pairing with the Withings app. Pairing only; private device inputs are not included.

For the device identity, local-access and firmware-approval trust boundaries, see the [Security Design overview and flowcharts](docs/SECURITY_DESIGN.md).

## What's New

- **December 31, 2026:** Corrected **Body Scan 2 (`WBS15`) spectral-fitting findings** across [claims vs. evidence](docs/WBS15_CLAIMS_VS_EVIDENCE.md), [technical comparison](docs/WBS08_VS_WBS15_COMPARISON.md), [executive summary](docs/WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md), and [BODY_SCAN_2.md](docs/BODY_SCAN_2.md): `WBS15 v1831` runs a **four-parameter Cole-form curve fitter as its main preprocessing path** (`1–250 kHz` magnitudes, `1–40 kHz` phase; raw `5 / 50 / 250 kHz` is the fallback on gate/fit failure) ahead of the shared `5 / 50 / 250 kHz` fat-regression backbone — partially supporting BIS preprocessing claims while **`500 / 800 kHz` remain omitted** from body composition (real-scan acceptance rate unproven).
- **December 30, 2026:** Added sanitized **Body Scan (`WBS08`) vs. Body Scan 2 (`WBS15`)** comparison documents ([executive summary](docs/WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md) · [technical comparison](docs/WBS08_VS_WBS15_COMPARISON.md) · [claims vs. evidence](docs/WBS15_CLAIMS_VS_EVIDENCE.md)), covering shared `MAX30009` / Wi-Fi hardware, `v1.6.3.0` → `v1.6.4.1` body-composition updates, `500/800 kHz` raw `0xAC` logging, `ICW`/`ECW` computation (`ECW = TBW − ICW`), handle sensor additions (`MAX86174` PPG, `DF880X` force gauge), itemized biomarker count (`54` strict / `58`–`59` incl. quality/error flags), and public BIS claims vs. observed stock firmware and export data.
- **December 25, 2026:** Synced **Sleep** (`1531`/`6201` comparison + live **`6251`** pairing trace and synthetic `0x010D` JSON in [SLEEP.md](docs/SLEEP.md)), **BeamO** (`691`/`771`/`781` tag `12`/`49`/`133`/`134` findings, no separate Afib tag, and `T21` thermometer-screen animation in [BEAMO.md](docs/BEAMO.md)), **Body Scan 2** (two-account certificate behavior, high-level BIA/raw `0xAC` audit, and live-tested emulator flows in [BODY_SCAN_2.md](docs/BODY_SCAN_2.md)), **BPM Vision** (shared `WPM08`/`WPM07` EU ECG e-labels and `mit` intervals in [BPM_VISION.md](docs/BPM_VISION.md)), **BPM Connect** (`0x0131`, `0x014A`, static shell note in [BPM_CONNECT.md](docs/BPM_CONNECT.md)), and shared WPP updates (`0x09D5`, `0x0131`, `0x014A`, `0x0106` `p_wifi` codes in [COMMAND_REFERENCE.md](docs/COMMAND_REFERENCE.md) · [PROTOCOL.md](docs/PROTOCOL.md)).
- **December 21, 2026:** Added **BeamO Extra menu / T-Rex on-device photos** ([Settings / Extra](docs/images/beamo/beamo_extra_menu.jpg) · [Extra submenu](docs/images/beamo/beamo_game_menu.jpg) · [Press to play](docs/images/beamo/beamo_press_to_play.jpg)), localized UI string tables for [Body Scan 2 (635)](docs/BODY_SCAN_2_LOCALIZED_STRINGS.md), [BeamO (550)](docs/BEAMO_LOCALIZED_STRINGS.md), and [BPM Vision (445)](docs/BPM_VISION_LOCALIZED_STRINGS.md), and updated [BPM_VISION.md](docs/BPM_VISION.md) (`121 → 221`, accounted-for 2,927-byte SPI flash diff, `ST7789V2` LCD, and resolved `STM32WB55` coprocessor FW `1.19.1.2`).
- **December 20, 2026:** Updated [BODY_SCAN_2.md](docs/BODY_SCAN_2.md) with `640 × 172` TFT/IPS display findings, embedded screen ID dispatch (`1–26`), regenerated glyph contact sheets, [runtime tints & animations](docs/images/body-scan-2/runtime-tints-and-animations.png), weather/AQI cloud-sync caching, and the Hall-sensor `0x3E` calibration check.

## Research Overview

The investigation explores several aspects of the Withings BLE protocol:

- **Device discovery:** BLE advertising, GATT services, characteristics, and device identification.
- **Authentication:** Device challenges, credential-based authentication, and session establishment.
- **Provisioning:** Device ownership, user registration, configuration, and feature settings.
- **Measurements:** Retrieval and decoding of stored physiological measurements.
- **Binary signals:** Downloading ECG recordings and digital stethoscope audio.
- **Synchronization:** Understanding how devices track and acknowledge downloaded recordings.
- **Protocol analysis:** Reconstructing application-level messages from Bluetooth packet captures.
- **Firmware:** firmware architecture, update authorization, configuration storage, and display graphics with recovered colors.

The research focuses on documenting actual protocol exchanges and distinguishing verified behavior from hypotheses and unresolved questions.

## Devices Investigated

| Device | Research Areas |
|---|---|
| Withings BeamO | Authentication, regional provisioning, ECG/stethoscope retrieval, signed updates, firmware architecture, graphics and hidden-menu findings |
| Withings BPM Vision | Pairing, provisioning, regional BP classification, per-user features, signed updates, firmware architecture, Sonix controller and display graphics |
| Withings BPM Connect | Pairing, ownership provisioning, regional BP classification, signed firmware and firmware architecture |
| Withings Body Smart | Provisioning, legacy feature lists, ordered screens, BIA processing, update paths, firmware architecture and color graphics |
| Withings Body Scan 2 | TLS-over-BLE, provisioning and menus, measurement retrieval, signed updates, firmware revision comparisons, architecture and display graphics |

Protocol behavior may vary by device model, firmware version, and configuration.

Findings for one device should not automatically be assumed to apply to other models.

## Key Findings

### Withings Proprietary Protocol (WPP)

The devices communicate using a structured application-level protocol over BLE.

Messages contain command identifiers and typed data fields (TLVs).

The research documents message framing, byte ordering, command structures, and the handling of fragmented transfers.

### Authentication

The investigation identified and reproduced a challenge-response authentication mechanism used by previously provisioned devices.

The documented implementation uses device-specific credentials and SHA-1 challenge-response calculations.

Initial provisioning uses separate negotiation commands, including `0x09B2` and `0x09C1`. Captured behavior differs between devices: BeamO and BPM Vision successfully respond to `0x09C1`, while Body Smart returns error `−3` and continues provisioning.

BPM Connect captures also demonstrate an existing-association `0x0128` authentication exchange that returned error `−6` during repeated pairing attempts. The cause remains unresolved.

These observations establish device-specific differences in authentication behavior without establishing distinct formal WPP protocol versions.

#### Body Scan 2 TLS authentication

Body Scan 2 uses TLS 1.3 over BLE, with the scale acting as the TLS client and the local application acting as the TLS server.

An independent implementation successfully established authenticated communication using a valid, existing account-specific Ed25519 certificate and associated authentication credentials.

The same certificate was also accepted during TLS authentication after a complete factory reset, before the device was re-associated with its previous account.

These results establish that existing authentication material can be reused for local communication. They do not establish whether independently generated or replacement credentials can be installed.

The complete certificate validation policy and requirements for independent initial provisioning remain unresolved.

See [Body Scan 2 TLS Authentication](docs/BODY_SCAN_2.md).

### Local USB-C debug interface

The [USB-C interface report](docs/USB_C_DEBUG_INTERFACE.md) summarizes observations on BeamO, BPM Vision and Body Scan 2. These observations are independent of the BLE protocol.

### Verified retained firmware packages

Two complete SPI-flash reads preserved CRC-valid firmware packages in both banks of each tested device:

| Device | Bank 0 package | Bank 1 package | Reference |
|---|---:|---:|---|
| BeamO | 781 | 691 | [Package format and revision comparison](docs/BEAMO.md#verified-flash-bank-packages-and-revision-comparison) |
| Body Scan 2 | 1831 | 1811 | [Verified retained packages](docs/BODY_SCAN_2.md#verified-retained-firmware-packages) |
| BPM Vision | 221 | 121 | [Verified retained packages](docs/BPM_VISION.md#verified-retained-firmware-packages) |

Each listed package matched between reads and passed its directory and component CRC checks. Extracted BeamO 781 and BPM Vision 221 packages also matched their corresponding downloads **byte-for-byte**. Other storage changed during acquisition, so whole-flash agreement and firmware-package agreement remain separate results. These observations do not establish a universal bank-selection policy or a validated restoration procedure. Firmware binaries and private flash images are not distributed here.

### Device-held information

The device uses locally held credentials for authentication. The protocol description covers the role of each exchange. Internal credential locations and lookup procedures are omitted.

### Device Provisioning

The investigation documents observed commands for:

- Device identification.
- Ownership credential installation (`0x0134`), including the Withings account ID, KL, and advertiser key.
- User configuration.
- Primary device configuration.
- Secondary per-user configuration.
- Feature settings.
- Provisioning completion.

Experiments demonstrated that device-level and per-user feature settings can affect which functions are available.

The meaning of some feature identifiers remains unknown.

Analysis of captured provisioning traffic established that the four-byte identifier in TLV `0x0135` is the Withings account ID, distinct from the user ID and device ID. TLV `0x0136` carries the advertiser key.

The detailed binary structures are documented in `docs/COMMAND_REFERENCE.md`.

### BPM Connect reference

[BPM Connect firmware 1501](docs/BPM_CONNECT.md) covers the completed BLE setup sequence, failed existing-association exchanges, session configuration, clarified WPP commands (`0x0131` feature/mask query returning `−3` on 1501, `0x014A` `measureInterval` get, `0x014B`/`0x014C` triple-measurement intervals `30`/`60`/`90`/`120`), blood-pressure classification tables and firmware architecture. Independent verification confirms its older firmware package is Ed25519-signed; the newer challenge-bound update flow is not assumed.

### Measurement Retrieval

Stored measurement records can be retrieved and decoded through the WPP interface.

The research includes the numerical measurement representation, measurement session identifiers, and user associations.

### ECG and Digital Stethoscope Recordings

The BeamO investigation successfully recovered ECG and digital stethoscope recordings over BLE.

The recordings were decoded independently of the official application.

**Example: Recovered ECG recording**

The ECG data contains two interleaved waveform streams, sampled at 500 Hz. Their interpretation as raw and filtered streams is provisional.

![BeamO ECG waveform streams](beamo_ecg_two_streams.png)

**Example: Recovered digital stethoscope waveform**

The stethoscope recording uses G.711 A-law encoded audio sampled at 4,000 Hz.

![BeamO stethoscope waveform](beamo_stethoscope_waveform_example.png)

The illustrations were generated from recovered recordings and contain no identifying information.

### Signal Download and Synchronization

The investigation identified the mechanism used to retrieve and acknowledge stored binary recordings.

| WPP Command | Function |
|---|---|
| `0x010F` | Retrieve stored measurement inventory |
| `0x0147` | Retrieve the next pending signal recording |
| `0x0148` | Acknowledge a recording and advance the pending-recording queue |

A recording can be associated with its parent measurement session using identifiers contained in the transfer metadata.

## Technical Documentation

### Device references

| Device | Consolidated reference | Firmware covered |
|---|---|---|
| Body Scan 2 | [Protocol, provisioning, menus and firmware](docs/BODY_SCAN_2.md) | Revision-specific findings identified in the reference |
| BeamO | [Protocol, provisioning and firmware](docs/BEAMO.md) | 691, 771 and 781; package and recording-duration comparison |
| BPM Vision | [Protocol, provisioning and firmware](docs/BPM_VISION.md) | 221; retained package 121 |
| BPM Connect | [Protocol, provisioning and firmware](docs/BPM_CONNECT.md) | 1501 |
| Sleep (WSM02) | [Protocol, configuration and firmware](docs/SLEEP.md) | 6201 (firmware); 6251 (live pairing trace) |
| Body Smart | [Protocol, provisioning and firmware](docs/BODY_SMART.md) | 1311 |

Each reference groups the device’s setup, configuration and firmware findings in one place. Graphics catalogs distinguish glyph masks from confirmed color rendering; firmware capabilities do not establish availability on every retail unit or user profile.

### Shared protocol references

**[Read the complete BLE protocol research report](docs/PROTOCOL.md)**

The report contains protocol structures, command identifiers, TLV definitions, authentication details, provisioning sequences, measurement formats, binary signal decoding, and reproduction guidance.

It also identifies unresolved questions and areas where further research is needed.

**[WPP Command & TLV Reference](docs/COMMAND_REFERENCE.md)**

A quick-reference guide to commands, data structures, authentication, provisioning, and measurement transfers — including resolved `0x09D5` feature-tag timestamps/status fields, `0x0131`, `0x014A`, and `0x0106` Wi-Fi connect-result status codes.

### BeamO: protocol, provisioning and firmware

[BeamO protocol, provisioning and firmware](docs/BEAMO.md) documents the complete captured setup and refresh flows, regional feature lists, per-profile activation, feature-name mappings and firmware **`691`, `771`, and `781`** comparisons. It distinguishes Guest settings from inherited defaults, separates ECG Requires Review (`tag 12` metadata + display gate) from user ECG activation, notes no separate Afib tag exists, identifies tags `133`/`134` as partner cloud AI (`StethoMe AI 3.3.0.1` / `eMurmur Heart AI 2.2.1.1`), and confirms tag `49` (Eyes-Closed Mode) is a scale-display feature.

Firmware 691/771/781 coverage includes:

- firmware architecture, certificate/key roles, device proof, signed update approval, and the shared 8-tag allow-list across all three builds.
- Regional and per-user provisioning, including the distinction between review requirements and ECG activation.
- Glyph tables, recovered color heart composites, symbol colors, `T21` thermometer-screen animation, and mapped `T19` screen references.
- The hidden Extra menu, credits/T-Rex intro-only `T20` stub across `691`/`771`/`781`, and on-device photos (`beamo_extra_menu.jpg`, `beamo_game_menu.jpg`, `beamo_press_to_play.jpg`).
- Audio support and its remaining uncertainties.
- A confirmed increase in the normal stethoscope recording target from **15 seconds in 691 to 20 seconds in 781**, with additional recording-quality diagnostics.

[View recovered color composites](docs/images/beamo/color-composites.png) · [View colored symbols](docs/images/beamo/color-symbols.png) · [View Extra menu photo](docs/images/beamo/beamo_extra_menu.jpg) · [View localized UI strings (550)](docs/BEAMO_LOCALIZED_STRINGS.md)

### BPM Vision: protocol, provisioning and firmware

[BPM Vision: protocol, provisioning and firmware](docs/BPM_VISION.md) covers the setup sequence, association and session transfers, supported device feature tags, per-user ECG selection, and the distinction between BP classification region, Wi-Fi country and language. Three sanitized JSON examples accompany the report, with application feature lists distinguished from device permissions.

Firmware 221 coverage includes:

- Five component images (`121 → 221` comparison and 2,927-byte SPI flash diff accounted for), bootloader CRC/FUS-SHCI checks, the Sonix 5-stage UART IAP update, shared Wi-Fi, and the resolved **STM32WB55 wireless coprocessor image (`1.19.1.2`)**.
- Separate device-proof signing and firmware-update approval, including the signature binding to firmware hash, device identity and a fresh challenge.
- Certificate and public-key roles in authentication and update approval.
- US/EU BP classification tables, shared `WPM08`/`WPM07` EU ECG e-label versions and UDIs, `mit` (`30`/`60`/`90`/`120`) triple-measurement interval clarification, and the distinction between firmware ECG/Afib capabilities and profile eligibility.
- **`ST7789V2` `320 × 240` LCD** + PWM backlight, **5 languages / 445 localized UI strings**, **70** shell commands, and **1,580 nonempty glyphs** across 15 verified tables (**171 symbols/image layers**, complete contact sheets, and recovered color composites).

[View the color heart reconstruction](docs/images/bpm-vision/color-composites.png) · [View symbol and status glyphs](docs/images/bpm-vision/icons-1.png) · [View illustration layers](docs/images/bpm-vision/icons-2.png)

### Body Scan 2: consolidated reference

Firmware and protocol coverage includes:

- TLS-over-BLE transport, device proof, association, configuration delivery, ordered per-user menus, and resolved embedded screen IDs (`1–26`, including `weather`, `WATER`, `BONE`, `aqi`, and `icg`/`ICG` vs. `VA`).
- Authenticated local measurement retrieval, introductory guidance tracking, and interpretation of recorded ECG/risk fields.
- Challenge-bound firmware approval, firmware architecture, certificate/key roles, shared Wi-Fi components, weather/AQI cloud-sync forecast caching (`v2/weather`), and high-level resolved internal behaviors.
- Revision history for **1781, 1811 and 1831**, including high-level BIA changes and force-gauge calibration diagnostics/Hall-sensor checking (`0x3E` vs. screen-ready `0x4C`).
- The separate display firmware (`640 × 172` backlit TFT/IPS LCD over SPI despite legacy `oled` naming), **86 graphics tables**, **14 text/number font tables**, localized UI strings (**5 languages, 635 strings**), runtime tints/composites/animation groups, regenerated glyph contact sheets, coprocessor subsystems, and procedural celebration graphics.

The [Raspberry Pi 4 WPP emulator](tools/BodyScan-2-WPP-Emulator/README.md) reproduces selected discovery, TLS and WPP exchanges for pairing an existing scale identity. It does not take measurements, create additional device identities or replace the physical scale. Stop it with Ctrl-C once pairing succeeds.

[View the complete graphics sheet](docs/images/body-scan-2/glyphs-complete.png) · [View runtime tints and animations](docs/images/body-scan-2/runtime-tints-and-animations.png) · [View firmware revision history](docs/BODY_SCAN_2.md#firmware-revision-history) · [View WBS08 vs. WBS15 executive summary](docs/WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md) · [View WBS08 vs. WBS15 comparison](docs/WBS08_VS_WBS15_COMPARISON.md) · [View WBS15 claims vs. evidence](docs/WBS15_CLAIMS_VS_EVIDENCE.md) · [View firmware architecture](docs/BODY_SCAN_2.md)

### Body Smart: protocol, provisioning and firmware

[Body Smart firmware 1311](docs/BODY_SMART.md) combines captured setup behavior with the firmware architecture, authentication, retained feature profiles, ordered screens, local composition processing, update paths and display assets.

Coverage includes:

- The **legacy `0x0987` feature-list transfer** used after rejected `0x09C3` attempts, with seven supported profile IDs and target-specific storage.
- Decoded 18-byte screen records, screen capability/version negotiation and separate custom-content transfers.
- MAX30009 acquisition, BIA error/retry handling and high-level composition outputs; proprietary equations and calibration contents are omitted.
- Device-proof signing, certificate roles, older streaming updates and native integrity checks, with their limits stated explicitly.
- **93 graphics/font tables**, **423 nonempty glyphs** and **89 reconstructed color images**, using a 16-color RGB444 palette.

[View color illustrations](docs/images/body-smart/color-composites-1.png) · [More color illustrations](docs/images/body-smart/color-composites-2.png) · [View firmware architecture](docs/BODY_SMART.md) · [View feature protocol](docs/BODY_SMART.md#5-feature-configuration-and-retained-profiles)

### Sleep: protocol, configuration and firmware

A live pairing and initial setup trace is confirmed on **firmware `6251`** (plaintext WPP over SMP legacy Just Works link-layer-encrypted GATT on handle `0x000C` / CCCD `0x000D`, no `WPPS`/TLS 1.3, `0x0131` → `−3`, and a `542`-byte `0x010D` session JSON confirming `mm`/`ps`/`apnea`/`highfreqsync`/`livezcr`). [View Sleep details](docs/SLEEP.md).

**Example: Anonymized Sleep intervals**

![Anonymized 20-minute Sleep interval excerpt](docs/images/sleep/interval-example.png)

This randomly selected continuous excerpt retains original values but replaces original dates/times with elapsed minutes and omits user/device identifiers. Sleep-state codes are shown as stored. [Anonymized CSV](docs/images/sleep/interval-example.csv).

### Body Scan 2: authenticated local measurement retrieval (October 2026)

An independent Python implementation successfully established authenticated communication with a previously provisioned Body Scan 2 (model 19) over BLE.

Using valid, existing authentication material associated with the device, including its TLS certificate, KL, and advertiser key, the implementation successfully:

1. Established a TLS 1.3 connection using `TLS_CHACHA20_POLY1305_SHA256`.
2. Completed the existing-association WPP authentication exchange.
3. Retrieved stored measurement data using `0x010F` GET_STATE and GET_ALL.
4. Decoded measurement metadata, numerical values, and associated attributes.

The retrieved data included session metadata (`0x0116`), numerical measurements (`0x0117`), additional attributes, and a transfer-completion marker (`0x0100`).

No explicit measurement acknowledgment, synchronization-completion, or deletion command was sent during the independent retrieval. Persistence of the retrieved records was not independently established.

**Established:** A previously provisioned Body Scan 2 can be accessed independently using its existing authentication credentials.

**Not yet established:** Arbitrary replacement of BS2 TLS certificate/key material, creation of a new factory-certified device identity, or complete factory-reset provisioning using entirely independently generated credentials. KL replacement is a separate, demonstrated capability.

The individual roles and necessity of each credential have not yet been independently isolated.

## Protocol emulator

The [Body Scan 2 WPP Protocol Emulator](tools/BodyScan-2-WPP-Emulator/README.md) is a Raspberry Pi 4 proof of concept for studying selected BLE, TLS and WPP exchanges with the official app. Its README describes installation, private configuration fields, simulated behavior and unsupported operations. Device-specific inputs are deliberately absent; the example configuration contains placeholders only.

**The emulator uses an existing scale's identity and matching credentials for pairing experiments. It does not provide a way to create or register additional fictitious scales.**

**Pairing only:** the emulator does not produce measurements or upload measurement records. Stop it with Ctrl-C after successful pairing; leaving it running can cause the app to attempt pairing again.

The emulator does not contact Withings servers itself, but the official app can communicate with Withings services during a test. It is not a complete scale implementation or a standalone replacement for Withings. The repository's disclosure policy applies to the required private inputs.

## Research Methodology

The investigation used commercially available, unmodified Withings devices and standard Bluetooth development tools.

Authentication experiments used valid, pre-existing credentials associated with personally owned devices.

Local BLE experiments and app-mediated exchanges are distinguished in the relevant documentation. The emulator itself makes no backend requests; an official app used alongside it may contact Withings services.

Methods included:

1. Capturing Bluetooth communications during normal device operation.
2. Examining application-level messages and their binary structures.
3. Comparing observed exchanges across devices and sessions.
4. Developing independent software to reproduce selected protocol operations.
5. Recovering and decoding stored measurement data.
6. Comparing experimental results against observed device behavior.

The research distinguishes among:

**Verified:** Behavior directly observed in captured communications or independently reproduced.

**Implemented:** Behavior demonstrated by experimental software but not necessarily validated across multiple devices.

**Unresolved:** Behavior that has not yet been conclusively established.

## Experimental Boundaries

This project was conducted for educational and interoperability research.

- No devices were jailbroken or physically modified.
- No device firmware was modified.
- No encryption protections were defeated or bypassed.
- Independent BLE experiments did not require direct communication with manufacturer-operated services.
- Devices subjected to experimental modifications were factory-reset and restored to their original manufacturer-supported configuration before being re-associated with Withings services. Modified experimental configurations were not connected to manufacturer-operated services.

Captured Wi-Fi provisioning exchanges may be discussed for protocol documentation, but the independent provisioning implementation was restricted to BLE communication.

The project does not provide or require access to another person's device credentials or private health data.

## Reproducing the Research

Researchers interested in reproducing these findings should begin with the [protocol report](docs/PROTOCOL.md).

The report describes the BLE transport, WPP message format, authentication, provisioning, measurement retrieval, and binary signal transfers.

Where possible, protocol findings are documented independently of the experimental application's source code.

Not all research software is included in this repository.

## Contributing

Additional protocol captures, independently verified command definitions, firmware comparisons, and documentation improvements are welcome.

Contributors should:

- Use only devices and data they are authorized to access.
- Remove personal information and credentials from submitted examples.
- Identify device models and firmware versions when known.
- Distinguish observed behavior from interpretations.
- Provide reproducible evidence for new protocol findings.

## Acknowledgments

This project benefited from the publicly available research and source code of the **withings-local** project, particularly its work on Withings BLE communication, authentication, and protocol structures.

That work provided valuable reference material during the investigation. The findings presented here were further developed and validated through independent BLE packet captures, protocol analysis, and experiments with actual Withings devices.

Thanks to the withings-local contributors for sharing their work with the community.

This project also acknowledges the **YourOwnWeigh** project, in particular for its firmware work, which provided valuable reference material for this study.

## License

Source code released in this repository is licensed under the **MIT License**. See [LICENSE](LICENSE).

## Disclaimer

**THIS PROJECT IS PROVIDED FOR EDUCATIONAL AND RESEARCH PURPOSES ONLY, WITHOUT WARRANTY OF ANY KIND.**

The information and software are provided *as is*, without warranties of merchantability, fitness for a particular purpose, or noninfringement.

Undocumented device behavior may change with firmware updates.

This research is not intended for medical diagnosis, treatment, or clinical decision-making.

Withings and associated product names are trademarks of their respective owners.

This project is independent and unaffiliated with Withings.

For the complete research disclaimer and experimental methodology, see [DISCLAIMER.md](DISCLAIMER.md).
