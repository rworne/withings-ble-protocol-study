# Withings BLE Protocol Study

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

**Independent research into the Bluetooth Low Energy protocols used by Withings health-monitoring devices.**

## Scope and disclosure policy

This repository documents how Withings devices operate: their protocols, firmware structures, configuration, measurements and diagnostic interfaces. It includes findings from experiments performed on personally owned devices and supports investigation of your own hardware.

Where credentials, certificates, cryptographic keys or firmware-download mechanisms are relevant, the documentation explains their roles and structures. It does **not** publish secret values, certificate contents, usable firmware download URLs, firmware binaries, or instructions for manipulating Withings servers to obtain them. Redacted examples and public metadata may be included to explain a format or mechanism.

**Requests for firmware files, firmware download URLs, certificate contents, private keys or other secrets will not be fulfilled.**

**For practical answers about custom firmware, regional features and independent operation, see the [TL;DR / owner FAQ](docs/TLDR.md).**

This repository documents an educational investigation into how Withings devices communicate over Bluetooth Low Energy (BLE), including device discovery, authentication, provisioning, user configuration, measurement retrieval, and binary signal transfers.

The objective is to document observed protocol behavior and provide enough technical information for other developers and researchers to reproduce, verify, and extend the findings.

**This is an independent research project and is not affiliated with, endorsed by, or supported by Withings.**

**New tool:** [Body Scan 2 WPP Protocol Emulator for Raspberry Pi 4](tools/BodyScan-2-WPP-Emulator/README.md) — simulates an existing scale for pairing with the Withings app. Pairing only; private device inputs are not included.

For the device identity, local-access and firmware-approval trust boundaries, see the [Security Design overview and flowcharts](docs/SECURITY_DESIGN.md).

## Research Overview

The investigation explores several aspects of the Withings BLE protocol:

- **Device discovery:** BLE advertising, GATT services, characteristics, and device identification.
- **Authentication:** Device challenges, credential-based authentication, and session establishment.
- **Provisioning:** Device ownership, user registration, configuration, and feature settings.
- **Measurements:** Retrieval and decoding of stored physiological measurements.
- **Binary signals:** Downloading ECG recordings and digital stethoscope audio.
- **Synchronization:** Understanding how devices track and acknowledge downloaded recordings.
- **Protocol analysis:** Reconstructing application-level messages from Bluetooth packet captures.
- **Firmware:** Component memory maps, update authorization, configuration storage, and display graphics with recovered colors.

The research focuses on documenting actual protocol exchanges and distinguishing verified behavior from hypotheses and unresolved questions.

## Devices Investigated

| Device | Research Areas |
|---|---|
| Withings BeamO | Authentication, regional provisioning, ECG/stethoscope retrieval, signed updates, firmware memory map, graphics and hidden-menu findings |
| Withings BPM Vision | Pairing, provisioning, regional BP classification, per-user features, signed updates, firmware memory map, Sonix controller and display graphics |
| Withings Sleep (WSM02) | Firmware memory map, interval-data cross-reference, settings, status LED, native events, certificates and update integrity; live provisioning trace pending |
| Withings BPM Connect | Pairing, ownership provisioning, diagnostic export, regional BP classification, signed firmware and component memory map |
| Withings Body Smart | Provisioning, legacy feature lists, ordered screens, BIA processing, update paths, firmware memory map and color graphics |
| Withings Body Scan 2 | TLS-over-BLE, provisioning and menus, measurement retrieval, signed updates, firmware revision comparisons, memory maps and display graphics |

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

Hardware testing confirmed interactive serial debug shells on **Body Scan 2 and BeamO**, and **debug output only on BPM Vision**. The [USB-C serial debug guide](docs/USB_C_DEBUG_INTERFACE.md) includes a wiring schematic, the measured BS2 contact mapping, and terminal settings. This local TTL UART interface uses USB data contacts; it is separate from diagnostic export over WPP.

### Device database and native runtime findings

The device references now include separate firmware-derived DBLIB catalogues: [BeamO](docs/BEAMO.md#dblib-record-catalogue) (74 record IDs) and [Body Scan 2](docs/BODY_SCAN_2.md#dblib-record-catalogue) (78 record IDs), with per-device JSON/CSV companions and explicit confidence limits. The references cover certificate-container record 299, classification-region record 287, and persistent feature-table record 315 with its RAM cache.

The [BS2 monthly NHS/EDA context](docs/BODY_SCAN_2.md#per-user-monthly-nhs-and-eda-context) distinguishes guided/routine and current/previous-month inputs. [Boot observations](docs/BODY_SCAN_2.md#boot-and-native-synchronization-observations) document database banks, component startup, shell exit, native synchronization and diagnostic transfer categories. No credentials or proprietary scoring equations are included.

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

[BPM Connect firmware 1501](docs/BPM_CONNECT.md) covers the completed BLE setup sequence, failed existing-association exchanges, diagnostic database export, session configuration, blood-pressure classification tables and component memory map. Independent verification confirms its older firmware package is Ed25519-signed; the newer challenge-bound update flow is not assumed.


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

The device's internal queue-pointer implementation has not been established.

## Technical Documentation

### Device references

| Device | Consolidated reference | Firmware covered |
|---|---|---|
| Body Scan 2 | [Protocol, provisioning, menus and firmware](docs/BODY_SCAN_2.md) | Revision-specific findings identified in the reference |
| BeamO | [Protocol, provisioning and firmware](docs/BEAMO.md) | 781 |
| BPM Vision | [Protocol, provisioning and firmware](docs/BPM_VISION.md) | 221 |
| BPM Connect | [Protocol, provisioning and firmware](docs/BPM_CONNECT.md) | 1501 |
| Sleep (WSM02) | [Protocol, configuration and firmware](docs/SLEEP.md) | 6201 |
| Body Smart | [Protocol, provisioning and firmware](docs/BODY_SMART.md) | 1311 |

Each reference groups the device’s setup, configuration and firmware findings in one place. Graphics catalogs distinguish glyph masks from confirmed color rendering; firmware capabilities do not establish availability on every retail unit or user profile.

### Shared protocol references

**[Read the complete BLE protocol research report](docs/PROTOCOL.md)**

The report contains protocol structures, command identifiers, TLV definitions, authentication details, provisioning sequences, measurement formats, binary signal decoding, and reproduction guidance.

It also identifies unresolved questions and areas where further research is needed.

**[WPP Command & TLV Reference](docs/COMMAND_REFERENCE.md)**

A quick-reference guide to commands, data structures, authentication, provisioning, and measurement transfers.

### BeamO: protocol, provisioning and firmware

[BeamO protocol, provisioning and firmware](docs/BEAMO.md) documents the complete captured setup and refresh flows, regional feature lists, per-profile activation, feature-name mappings and firmware-781 precedence rules. It distinguishes Guest settings from inherited defaults and separates ECG Requires Review from user ECG activation.

Firmware 781 coverage includes:

- Component and memory maps, certificate/key roles, device proof and signed update approval.
- Regional and per-user provisioning, including the distinction between review requirements and ECG activation.
- Glyph tables, recovered color heart composites, symbol colors and animation/composite groupings.
- The hidden Extra menu, credits/T-Rex assets and renderer findings, with illustrative reconstructions clearly distinguished from confirmed on-device behavior.
- Audio support and its remaining uncertainties.

[View recovered color composites](docs/images/beamo/color-composites.png) · [View colored symbols](docs/images/beamo/color-symbols.png) · [View menu/intro reconstruction](docs/images/beamo/extra-menu-intro-reconstruction.png)


### BPM Vision: protocol, provisioning and firmware

[BPM Vision: protocol, provisioning and firmware](docs/BPM_VISION.md) covers the setup sequence, association and session transfers, supported device feature tags, per-user ECG selection, and the distinction between BP classification region, Wi-Fi country and language. Three sanitized JSON examples accompany the report, with application feature lists distinguished from device permissions.

Firmware 221 coverage includes:

- Five component images, their memory/file mapping, the Sonix controller image, and shared Wi-Fi/auxiliary payloads.
- Separate device-proof signing and firmware-update approval, including the signature binding to firmware hash, device identity and a fresh challenge.
- Certificate and public-key locations and roles, with secret contents omitted.
- US/EU BP classification tables and the distinction between firmware ECG/Afib capabilities and profile eligibility.
- **1,580 nonempty glyphs**, including **171 symbols/image layers**, complete contact sheets, and recovered color composites.

[View the color heart reconstruction](docs/images/bpm-vision/color-composites.png) · [View symbol and status glyphs](docs/images/bpm-vision/icons-1.png) · [View illustration layers](docs/images/bpm-vision/icons-2.png)

The earlier BPM Vision provisioning document now redirects to this consolidated reference.

### Body Scan 2: consolidated reference

[Body Scan 2: protocol, provisioning, menus and firmware](docs/BODY_SCAN_2.md) is the consolidated reference for TLS authentication, ordered setup, association and session transfers, device/user features, per-user menus, authenticated measurement retrieval, firmware approval and updates, ECG result codes, and revision-specific BIA/calibration findings. JSON examples are inline. Version scope and remaining gaps are explicit; proprietary BIA equations, credentials and other secrets are not published.

Firmware and protocol coverage includes:

- TLS-over-BLE transport, device proof, association, configuration delivery and ordered per-user menus.
- Authenticated local measurement retrieval and interpretation of recorded ECG/risk fields.
- Challenge-bound firmware approval, component memory maps, certificate/key roles and shared Wi-Fi components.
- Revision history for **1781, 1811 and 1831**, including high-level BIA and calibration changes.
- The separate display firmware, **86 graphics tables**, reconstructed color composites, glyphs and procedural celebration graphics.

The [Raspberry Pi 4 WPP emulator](tools/BodyScan-2-WPP-Emulator/README.md) reproduces selected discovery, TLS and WPP exchanges for pairing an existing scale identity. It does not take measurements, create additional device identities or replace the physical scale. Stop it with Ctrl-C once pairing succeeds.

[View the complete graphics sheet](docs/images/body-scan-2/glyphs-complete.png) · [View firmware revision history](docs/BODY_SCAN_2.md#firmware-revision-history) · [View memory map](docs/BODY_SCAN_2.md#firmware-package-and-memory-map)


### Body Smart: protocol, provisioning and firmware

[Body Smart firmware 1311](docs/BODY_SMART.md) combines captured setup behavior with the firmware component/memory map, authentication, retained feature profiles, ordered screens, local composition processing, update paths and display assets.

Coverage includes:

- The **legacy `0x0987` feature-list transfer** used after rejected `0x09C3` attempts, with seven supported profile IDs and target-specific storage.
- Decoded 18-byte screen records, screen capability/version negotiation and separate custom-content transfers.
- MAX30009 acquisition, BIA error/retry handling and high-level composition outputs; proprietary equations and calibration contents are omitted.
- Device-proof signing, certificate roles, older streaming updates and native integrity checks, with their limits stated explicitly.
- **93 graphics/font tables**, **423 nonempty glyphs** and **89 reconstructed color images**, using a 16-color RGB444 palette.

[View color illustrations](docs/images/body-smart/color-composites-1.png) · [More color illustrations](docs/images/body-smart/color-composites-2.png) · [View memory map](docs/BODY_SMART.md#2-package-and-memory-map) · [View feature protocol](docs/BODY_SMART.md#5-feature-configuration-and-retained-profiles)

### Sleep: protocol, configuration and firmware

[Withings Sleep firmware 6201](docs/SLEEP.md) covers the main application, Wi-Fi/Bluetooth components, bootloader, WPP interval retrieval, regional apnea configuration, Sound Sensor and Increase Sensitivity settings, native synchronization/events and IFTTT responsibilities, RGB status-LED behavior, certificates and update integrity checks. CSV/database cross-references confirm one-minute intervals and ten timestamp-aligned metric mappings; unresolved encoding and eligibility details remain explicit.

A complete Sleep BLE provisioning trace remains pending; firmware-supported paths are distinguished from verified live exchanges.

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

**Additional established result:** Custom association KL values were installed on BeamO and BS2 and used by matching independent clients to retrieve measurements. BS2 still required the Withings-issued TLS certificate and matching private key.

**Not yet established:** Arbitrary replacement of BS2 TLS certificate/key material, creation of a new factory-certified device identity, or complete factory-reset provisioning using entirely independently generated credentials. KL replacement is a separate, demonstrated capability.

The individual roles and necessity of each credential have not yet been independently isolated.

## Protocol emulator

The [Body Scan 2 WPP Protocol Emulator](tools/BodyScan-2-WPP-Emulator/README.md) is a Raspberry Pi 4 proof of concept for studying selected BLE, TLS and WPP exchanges with the official app. Its README describes installation, private configuration fields, simulated behavior and unsupported operations. Device-specific inputs are deliberately absent; the example configuration contains placeholders only.

A primary purpose is to observe the provisioning exchanges driven by the official Withings app, which are normally hidden by TLS-over-BLE encryption. Valid credentials can support both measurement retrieval and supported provisioning operations, but they do not reveal the required app-driven command sequence. Observing that sequence helps implement an independent provisioning client. Long-term credentials alone do not decrypt a passive TLS 1.3 capture because traffic keys depend on ephemeral key agreement. As a participating TLS endpoint, the emulator can inspect its own decrypted WPP exchanges; its default logs report protocol metadata with sensitive values omitted.

**The emulator uses an existing scale's identity and matching credentials for pairing experiments. It does not provide a way to create or register additional fictitious scales.**

**Pairing only:** the emulator does not produce measurements or upload measurement records. Stop it with Ctrl-C after successful pairing; leaving it running can cause the app to attempt pairing again.

The emulator does not contact Withings servers itself, but the official app can communicate with Withings services during a test. It is not a complete scale implementation or a standalone replacement for Withings. The repository's disclosure policy applies to the required private inputs.

## Research Methodology

The investigation used commercially available, unmodified Withings devices and standard Bluetooth development tools.

Authentication experiments used valid, pre-existing credentials associated with personally owned devices.

Local BLE experiments and app-mediated exchanges are distinguished in the relevant documentation. The emulator itself makes no backend requests; an official app used alongside it may contact Withings services.

Credential values, acquisition methods, and storage details are outside the scope of this publication.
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

Do not submit private credentials, personal measurement databases, or unsanitized Bluetooth captures.

## Acknowledgments

This project benefited from the publicly available research and source code of the **withings-local** project, particularly its work on Withings BLE communication, authentication, and protocol structures.

That work provided valuable reference material during the investigation. The findings presented here were further developed and validated through independent BLE packet captures, protocol analysis, and experiments with actual Withings devices.

Thanks to the withings-local contributors for sharing their work with the community.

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
