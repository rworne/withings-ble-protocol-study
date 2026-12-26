# BPM Vision: protocol, provisioning and firmware

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

**Updated:** 2026-12-20

**Scope:** BPM Vision firmware 221: WPP setup, device authentication, configuration, regional classification, update security, component architecture and display graphics; retained package 121 and confirmed serial-shell behavior.

**Related:** [Body Scan 2 provisioning](BODY_SCAN_2.md), [WPP command reference](COMMAND_REFERENCE.md), [BeamO](BEAMO.md).

The document is not an official authorization specification. Device-supported tags, application feature lists, region settings and user eligibility are separate concepts. A supported tag is not proof that a particular device or user is authorized to use it.

## Contents

- [Configuration layers](#1-configuration-layers)
- [Device and version scope](#2-device-and-version-scope)
- [Provisioning stages](#3-provisioning-stages)

- [Main MCU and bootloader](#main-mcu-and-bootloader)
- [Security objects and firmware updates](#13-security-objects-and-firmware-updates)
- [Measurement and classification behavior](#14-measurement-and-classification-behavior)
- [Graphics, colors and composites](#15-graphics-colors-and-composites)
- [Diagnostics and unresolved capabilities](#16-diagnostics-and-unresolved-capabilities)

The setup and configuration sections below preserve the established provisioning findings. The firmware sections extend them with the package layout, independent controller images, security roles and illustrated display catalog. Described capabilities are not a claim that every retail unit or profile exposes them.

## 1. Configuration layers

| Layer | Purpose |
|---|---|
| Account/association | Establish ownership context and device association credentials |
| User profiles | Identify individual measurement users and supply profile configuration |
| Session indicators | Carry configuration such as language, classification region and application feature lists |
| Device profile 0 | Explicit target for device-level feature operations |
| Named-user feature profiles | Store selected per-user feature states |
| Blood-pressure classification region | Select EU or US classification behavior |
| Wi-Fi country | Configure radio country independently of classification |
| Language/locale | Configure presentation language independently of classification |

Do not combine all these layers into a single “country” or universal feature-enable switch. In particular, the radio country and the BP classification region use different stored settings.

## 2. Device and version scope

The device identifies as **BPM Vision**. Firmware version **221** is the version covered here. The image and protocol paths use **WPM08**; application firmware-check context also uses **WM08**. Those spellings occur in different namespaces and should not be silently treated as an error.

The [Withings BPM Vision product guide](https://support.withings.com/hc/en-us/article_attachments/40009329405841) lists regulatory model **WPM07**, reference **WPM07-08**, and FCC ID **XNAWPM07**. The [filing index](https://fccid.io/XNAWPM07) is titled **BPM Pro 2**, the medical-monitoring version of the Vision platform with an added **cellular daughtercard**. The common mainboard provides the CPU evidence below. Regulatory identifiers and firmware-family names retain their respective meanings.

Both `WPM08` (BPM Vision) and `WPM07` (BPM Pro 2) share the same three EU ECG regulatory/software entries: **Withings ECG App Display** (`2.2.3`, `AW_E_LABEL_ECG-APP-DSP_EU_B`, UDI `(01) 03700546711459`), **Withings ECG Device Display** (`1.0.0`, `AW_E_LABEL_ECG-DVC-DSP_EU_B`, UDI `(01) 03700546711466`), and **Withings ECG Monitor 2** (`6.4.1`, `AW_E_LABEL_ECGSW2_EU_B`, UDI `(01) 03700546711442`).

The identity response includes a firmware version, a bootloader value, a manufacturing identifier and a device address. The manufacturing identifier's market encoding is unresolved. Its presence is not evidence of an independently decoded US/EU retail designation.

The device's displayed **CE 0123** marking is not a demonstrated provisioning-region field and is not used here to infer its configuration.

## 3. Provisioning stages

The established Wi-Fi setup sequence has these logical stages:

1. Identify the device and query connection/battery state.
2. Exchange device challenges.
3. Negotiate the secure-update stage.
4. Discover/configure Wi-Fi and apply radio country and language.
5. Repeat the challenge operation around association setup.
6. Install association credentials.
7. Repeat the challenge operation after credential installation.
8. Transfer session/profile JSON.
9. Reapply Wi-Fi country and locale.
10. Apply a separate feature-profile transfer.
11. Complete setup and disconnect.

The sequence includes three `0x09B2` challenge stages. A separate BLE-only path can use a different number. They are not `0x0128` existing-association authentication exchanges. This is a representative setup sequence, not a requirement that every connection repeats all steps.

```mermaid
sequenceDiagram
    participant A as Official application
    participant D as BPM Vision
    participant S as Withings service
    A->>D: Identity, connection reason and battery
    A->>D: 0x09B2 host challenge
    D-->>A: Device proof and fresh randomness
    A->>D: 0x09C1 update negotiation
    D-->>A: Update mode and fresh challenge
    A->>D: Wi-Fi scan, country, language and credentials
    A->>S: Device association and session configuration
    S-->>A: Association context and configuration
    A->>D: 0x0134 association credentials
    A->>D: Additional 0x09B2 challenge stages
    D-->>A: Device proof responses
    A->>D: 0x010D session JSON chunks
    D-->>A: Transfer acknowledgement
    A->>D: 0x09C3 feature profile transfer
    A->>D: Completion and disconnect
```

The diagram groups related operations; the numbered stages above preserve their logical ordering, including repeated challenges. It does not imply that the service exchange happens only once or that every connection follows this entire sequence.

### 3.1 Framing and transport

WPP frames use:

```text
version:u8 | command:BE16 | payload_length:BE16 | payload
```

The version byte is `01`. The length excludes the five-byte header. Repeated structures inside the payload use:

```text
type:BE16 | value_length:BE16 | value[value_length]
```

The structure length excludes its four-byte header. Multi-byte integers in the documented wire layouts are big-endian.

A BLE write/notification boundary is not a universal application-frame boundary. Preserve direction and connection identity, check declared lengths and maintain transfer state across related frames. Discover services and characteristics rather than hardcoding an ATT handle.

BPM Vision's documented setup uses directly recognizable WPP messages. The Body Scan 2 TLS-over-BLE transport description must not be copied into this device's setup as though it had been established here.

### 3.2 Command map

| Command | Role | Important qualification |
|---|---|---|
| `0x0101` | Probe/device identity | Identifying fields omitted from examples |
| `0x0111` | Connection reason | Separate from feature authorization |
| `0x0105` | Battery | Operational state |
| `0x09B2` | Device challenge exchange | Repeated at multiple setup stages |
| `0x09C1` | Secure-update negotiation | Returns mode and challenge structures |
| `0x0102` | Wi-Fi scan | Network records contain private information |
| `0x0103` | Wi-Fi configuration | Credentials are omitted |
| `0x0104` | Wi-Fi operational stage | Exact role should retain context |
| `0x0109` | Wi-Fi operational stage | Do not infer feature eligibility from success |
| `0x0108` | Wi-Fi country | Structure `0x0108` |
| `0x011A` | Locale/language | Structure `0x0121` |
| `0x0134` | Association credential installation | Structures `0x0135` and `0x0136` |
| `0x010D` | Session/profile transfer | Length-prefixed `0x0112` chunks |
| `0x09C3` | Feature-profile transfer | Target `0x0145`, records `0x09D5`, completion `0x0100` |
| `0x014D` | Get classification region | Supported separately; not present as a standalone command in this setup |
| `0x014E` | Set classification region | Supported separately; session JSON supplies the region in this setup |
| `0x0113` | Setup completion | Does not establish every feature's usable state |
| `0x0110` | Disconnect | Distinct from feature application |

Command and structure identifiers are separate namespaces. For example, command `0x09C3` configures feature profiles, whereas structure `0x09C3` belongs to the `0x09B2` challenge response. Structure `0x0145` is a profile target here; it can mean a signal identifier under a different command.

### 3.3 Device challenge and secure-update stages

The `0x09B2` request carries structure `0x09C2`, 33 bytes long in this exchange. The device responds with a 70-byte `0x09C3` structure, followed by a 65-byte `0x09C4` structure and empty completion structure `0x0100`.

These values contain challenge/proof material and are omitted. The outer lengths and sequence alone do not establish the cryptographic primitive or which account/device attributes are covered by the proof.

An empty `0x09C1` request receives:

- Structure `0x0961`, length 1.
- Structure `0x09D3`, length 33.

This distinguishes the device's successful negotiation from devices that reject the stage. It does not by itself provide a firmware download URL, complete an update or establish a regional entitlement.

### 3.4 Association credentials

Command `0x0134` contains:

| Structure | Value layout | Length in this setup |
|---|---|---|
| `0x0135` | Owner/context `BE32`, then `length:u8`, then secret text | 37 bytes |
| `0x0136` | `length:u8`, then advertiser-key text | 33 bytes |

These lengths are consistent with a four-byte owner/context plus a length-prefixed 32-byte secret representation, and a separately length-prefixed 32-byte advertiser-key representation. Their textual representation must not be confused with the same number of decoded key bytes.

The device acknowledges with an empty `0x0100` structure. Account, association and measurement-user identifiers must remain distinct. Exact API-to-wire identity mapping is not asserted merely because fields have similar names.

The [association JSON illustration](examples/BPM_VISION_ASSOCIATION_RESPONSE_ILLUSTRATION.json) is a **constructed partial shape**, not a complete recorded transaction. It shows which identity categories and secret placeholders need to remain separate. It is not an executable association payload.

### 3.5 Session/profile transfer

Command `0x010D` carries repeated structure `0x0112`. Each value begins with a one-byte text length:

```text
chunk_text_length:u8 | chunk_text[chunk_text_length]
```

Remove the prefix from **each** chunk before concatenating. In this setup there are ten 64-byte structure values, each holding 63 text bytes, followed by one two-byte structure value holding one text byte: **631 JSON text bytes** in total.

The application then sends an empty `0x0100` structure under command `0x010D`; the device responds with an empty `0x010D` command payload. Transfer completion is not the same as proof that every included field controls a physical device feature.

The JSON has status 0 and a body containing session state, indicators, synchronization settings and three users. Its indicators include `mcr: 1`, so BP classification is supplied without a separate `0x014E` command in this setup.

The [sanitized session example](examples/BPM_VISION_SESSION_CONFIGURATION_SANITIZED.json) preserves the indicator values and feature lists, replaces identities, and omits demographics, measurements, time values and other fields. It is a **partial sanitized configuration**, not the complete 631-byte wire document. Its byte count and chunk count will therefore differ from the original transfer.

### 3.6 Feature-profile transfer

The separate `0x09C3` transfer in this setup contains only:

1. Target structure `0x0145`, length 4, with value **0**.
2. Empty completion structure `0x0100`.

There are **no `0x09D5` feature records** in that transfer. The device acknowledges with an empty `0x0100` structure.

The non-secret frame is:

```text
01 09 C3 00 0C
01 45 00 04 00 00 00 00
01 00 00 00
```

The payload is 12 bytes; the full frame is 17 bytes. The [structured JSON representation](examples/BPM_VISION_FEATURE_TRANSFER_SANITIZED.json) is an explanatory representation of this WPP transfer, not JSON sent over BLE.

This transfer selects/clears the target working slot and commits the resulting configuration. It must not be rewritten in documentation as an unseen list of ECG permissions. Nor does this one transfer prove that no later operation can update user features.

## 4. Supported device feature records

The profile insertion filter accepts these five feature IDs:

| ID | Application label | Qualification |
|---|---|---|
| **12** | ECG Requires Review | Separate from user ECG algorithm selection; exact BPM Vision display/review-clearing behavior is unresolved |
| **27** | ECG SW2 | Used by per-user ECG selection and distinct presence/enabled checks |
| **95** | Retake BP due to low HTN | Label identifies a retake-related feature; exact trigger policy remains unresolved |
| **96** | Retake BP due to medium HTN | Exact trigger thresholds/workflow remain unresolved |
| **97** | Retake BP due to low HTN | The application's label duplicates ID 95; do not silently relabel this as high HTN |

These are device-profile feature IDs, not measurement results or BP classification values.

The generic ECG selector also contains an older ID **4** (`ECG SW1`) fallback. However, ID 4 is not in this version's accepted insertion set. A reference in shared selection code does not establish that this provisioning route can install it.

For command `0x09C3`, a feature record uses structure `0x09D5` with a 12-byte value:

```text
start_time:BE32 | end_time:BE32 | feature_id:BE16 | status:BE16
```

The first two BE32 fields are `start_time` and `end_time` Unix timestamps (`0` when unset), and the final BE16 `status` uses bit `0` (mask `0x0001`) as the active flag (`0` inactive, `1` active). No such feature records occur in the separate transfer described above.

## 5. Per-user storage and lookup

There are six storage positions but five accepted IDs. Capacity and accepted-ID count are different properties.

Feature lookup uses an exact user identifier. Profile 0 is explicitly selectable; it is not automatic inheritance for every named user. The Boolean getter uses the stored value's low bit. A missing feature returns false in the Boolean lookup.

A separate presence-aware getter distinguishes “record missing” from “record present with value off.” This distinction is used in ECG-related eligibility logic; presence and permission must not be treated as synonymous.

The ECG selection order is:

```text
user's enabled ID 27 -> selection 27
otherwise user's enabled ID 4 -> selection 4
otherwise -> fallback 80
```

Fallback 80 is the selector's result; it is not proof that tag 80 can be installed through this profile filter. Eligibility also has separate profile/region-related conditions, so algorithm selection alone is not a complete user-authorization decision.

## 6. Application feature lists are not device entitlement lists

The session's `body.ind.ft` and `body.sp.users[].ft` arrays contain application feature identifiers. They are not the same representation as explicit device feature records with values.

### 6.1 Device-context/session indicator list

The supplied list is:

`57, 83, 84, 85, 106, 107`.

| ID | Application label |
|---|---|
| 57 | How to Use |
| 83 | Share Healthcare Professional |
| 84 | Share Family |
| 85 | Share Device |
| 106 | How to change the cuff |
| 107 | Hot [sic] to read your measurement |

ID 107 retains the application's spelling; its wording appears to be a typo. These labels concern tutorials/sharing rather than an ECG or Afib enable bit. The label of a sharing feature is not evidence that health data was actually shared.

### 6.2 Per-user session lists

| Synthetic profile | IDs in the supplied list |
|---|---|
| 100001 | 100, 114, 135 |
| 100002 | 100, 105 |
| 100003 | 100, 105 |

| ID | Application label |
|---|---|
| 100 | AI Health Assistant |
| 105 | New Home page |
| 114 | Zendesk SDK |
| 135 | AI Health Assistant Progressive Rollout |

These describe application capabilities/rollout state, not device-side ECG authorization. Do not reinterpret the absence of device tag 27 from these lists as a complete statement of the user's ECG eligibility.

## 7. Blood-pressure classification region

| Value | Classification selection |
|---|---|
| **0** | EU |
| **1** | US |

The standalone setter accepts 0 and 1 and rejects other values. A separate configuration route reads `body.ind.mcr` from session JSON and updates the stored classification selection when an accepted value is supplied. Missing or unsupported values bypass that update.

The documented session transfer has **`mcr: 1`**, which supplies US BP classification. No standalone `0x014D`/`0x014E` exchange appears in the same setup sequence.

The regional classifier applies different BP category tables. A classification-region setting is not equivalent to an ECG/Afib entitlement, and changing it alone is not established as a feature-unlock mechanism.

## 8. Wi-Fi country and language

The application sets Wi-Fi country **US** twice in the setup. Command and structure are both `0x0108`; the value layout is:

```text
operation:u8 | status:u8 | text_length:u8 | country_text
```

For the documented set operation:

```text
00 00 02 55 53
```

The Wi-Fi initialization path has an **FR fallback** if the country setting is absent. That is a radio default, not proof that an individual device was sold in France or has EU medical feature permissions.

Locale is supplied separately using command `0x011A`, structure `0x0121`. The setup sends **en**, while the session indicator contains **en_EN**. These are different representations in different configuration fields, not evidence that either determines retail market authorization.

The session indicators also contain `stp: 51` and `mit: 60`. **`mit`** is the **x3 (triple) measurement interval time** key (`measureInterval`), accepting only **`30`, `60`, `90`, and `120`** (explicit unit literal unverified, though `30/60/90/120` seconds aligns with triple-measurement rest intervals); the full semantics of `stp: 51` are not established here. The companion manual classification-region key is `mcru`.

## 9. Menus and user selection

The session provides three named profiles. Their real identities and demographic fields are omitted from the public examples. Per-user feature state must be associated with the correct profile alias, not applied indiscriminately to every user.

No Body Scan 2-style per-user metric-screen list or ranked menu configuration is established for BPM Vision by this setup. Its tutorial/sharing flags should not be documented as selectable measurement screens. No `0x050C`/`0x050D` menu transfer is established here.

A complete menu/page enumeration would require separate confirmation. In particular, the existence of ECG-related feature handling does not prove that an ECG page appears for every profile or market.

## 10. What determines the retail region?

This setup establishes that the application supplies US Wi-Fi country and US BP classification, and that named-user feature state is separately representable. It does **not** establish how the service chooses those values or the ECG/Afib permissions associated with a physical unit.

The following remain unresolved:

- Whether market-specific permissions are selected from the manufacturing identifier, registered device identity, a sales/SKU record, account properties or a combination.
- Whether another stored setting represents a manufacturing/sales-region designation.
- Whether US and EU retail devices differ in any initial identity field beyond what has been demonstrated here.
- The full eligibility/review workflow for each ECG-related profile.
- The exact behavior controlled by retake tags 95, 96 and 97.

The device address and manufacturing identifier can identify a registered unit, but their presence alone does not reveal the service's decision rules. Regulatory markings, Wi-Fi country, display language and BP classification must not be substituted for a demonstrated retail-market field.

## 11. JSON example guide

| File | Meaning |
|---|---|
| [Session configuration](examples/BPM_VISION_SESSION_CONFIGURATION_SANITIZED.json) | Partial sanitized session structure; actual non-secret indicators and feature lists retained, identities replaced, personal values omitted |
| [Association response illustration](examples/BPM_VISION_ASSOCIATION_RESPONSE_ILLUSTRATION.json) | Constructed partial example distinguishing account/association identifiers and redacted credentials |
| [Feature transfer representation](examples/BPM_VISION_FEATURE_TRANSFER_SANITIZED.json) | Explanatory JSON representation of the target-0/terminator WPP transfer; not an additional JSON API |

None of these examples contains sufficient credentials to associate with a device. The partial session document is not a wire-ready substitute for a complete session response. Illustrative fields must not be mistaken for a fully reproduced transaction.

## 12. Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

### Package identity

Public filename notation: **`wpm08_221_[REDACTED].bin`**. The download-access suffix is deliberately omitted.

- File size: **1,247,316 bytes** (`0x130854`).
- SHA-256: `51c582f252c52ddb15185970cf0d39986c8b6d5aff6fb086ecc1da8de55e1830`.
- Format: little-endian container version 1; 100-byte directory comprising five 20-byte entries.
- All five component CRC-32 values and the header CRC match their declared values. CRC is corruption detection, distinct from signature authorization.

### Verified retained firmware packages

Two complete reads of the tested unit's 8 MiB SPI flash contained the following packages:

| Bank | Application revision | Complete package bytes |
|---|---:|---:|
| 0 | 221 | 1,247,316 |
| 1 | 121 | 1,240,996 |

Both packages matched between reads and passed their header and all component CRC checks. The extracted **221 package matches the corresponding downloaded file byte-for-byte**. Package 121 uses the same native container format: a 108-byte header, five 20-byte directory entries, and component types 1, 4, 9, 12 and 13. Its header CRC is `31441CCD`. Unused bank padding is not part of either extracted package.

| Type | Length | Descriptor version | CRC-32 |
|---|---|---|---|
| 1 | `0x098E48` | 121 | `7B21F3F6` |
| 4 | `0x008000` | 1 | `C51582C9` |
| 9 | `0x010000` | 0 | `2EE568E9` |
| 12 | `0x01345C` | `0x01130102` | `0EF63C8B` |
| 13 | `0x06AC94` | 0 | `2ABEEC19` |

Between `121` and `221`, component 1 grows from **626,248 to 632,568 bytes** (`+6,320` B; build timestamps May 28 → November 5, 2025). Notable additions include **Italian (`it_IT`) UI localization**, updated English/French/German/Spanish ECG wording, chunked-update start logging, `ecg test <diag>`, `fake2 ... vasistas_type` (renamed from `activity_type`), and `[ADC]` channel-range text (`1-%d`). Components 4, 9, 12 and 13 are **byte-for-byte unchanged**.

The complete flash reads differed by **2,927 bytes outside both firmware packages**, accounted for by writable database state (`7` bytes and `9` bytes in the two ping-pong banks, including reset-context history, connection extras and BPM history/lab state), **64 bytes** in the WFTL persistent region, and **2,847 bytes** in the raw-recording region (both erased `0xFF` in Read 1 and written in Read 2). Both complete images were retained; unchanged packages do not imply that all device storage stayed constant. These observations establish retained firmware revisions and package integrity, not successful restoration or acceptance of an older revision by the normal update path. No firmware files or private flash images are distributed here.

### Main MCU and bootloader

The reported **`WB55VGY6`** mainboard marking in the [XNAWPM07 internal-photo exhibit 7840372](https://fccid.io/XNAWPM07/Internal-Photos/Internal-Photos-7840372), hosted by an FCC-exhibit mirror, identifies **STM32WB55VGY6**. It has a **Cortex-M4 application core** rated up to **64 MHz**, a **Cortex-M0+ wireless core** rated up to **32 MHz**, **1 MiB internal flash**, **256 KiB SRAM**, and a **WLCSP100** package. It is the same WB55VG device variant as the likely BeamO MCU, in a different package. These are chip specifications, not measured clocks or free application-memory capacity. [ST WB55VG specifications and ordering table](https://www.st.com/en/microcontrollers-microprocessors/stm32wb55vg.html).

The Vision firmware's WB register map and wireless-stack/FUS startup evidence agree with the processor family identified in the shared-mainboard photographs. WB55 supplies hardware cryptography, memory protections and FUS customer-key storage with protected AES key loading, but no Cortex-M4 TrustZone. Authenticated serial access and encrypted firmware updates are feasible in principle on the existing MCU; present use of protected key storage and complete boot-chain enforcement remain unverified. [ST FUS documentation](https://wiki.st.com/stm32mcu/wiki/Connectivity:STM32WB_FUS). See the [hardening addendum](SECURITY_DESIGN.md#existing-hardware-and-firmware-update-feasibility).

The type-4 bootloader (version 1, December 20, 2024 build timestamp) performs external-table and component CRC-32 checks (`[FWBLK]`), compares internal flash against both banks, and handles STM32WB55 wireless-coprocessor updates (`[WCO]`) via ST **FUS/SHCI** with FUS version checks. As on Body Scan 2 and BeamO, no public-key signature verification was identified in the traced boot-validation path. No DFU mode or unguarded alternate WPP firmware-transfer path was identified; see [alternate offline update paths and direct flash-manipulation risk](SECURITY_DESIGN.md#alternate-offline-update-paths-and-direct-flash-manipulation-risk).

### Sonix controller

The type-9 payload is not a second main Cortex-M bootloader; its header is non-Cortex-M (carrying `DFRM:01000` / `CRCFRM:07311b` markers). The main application updates it over UART through a **5-stage in-application programming (IAP) sequence**: IAP entry (38,400 / 115,200 bps, `GOIAP`) → key check → handshake → ROM update (`IAP 7`) → exit, followed by a post-update boot wait. Its internal instruction-set mapping and complete responsibility split remain unresolved. Blood-pressure controller commands and factory/calibration operations are present, but this document does not attribute every medical algorithm to a particular processor.

### Shared auxiliary and Wi-Fi images

Types **12 and 13 are byte-for-byte identical to the corresponding components in BeamO firmware 781**. Type 12 (`0x01130102`, `78,940` B, CRC `0x0EF63C8B`) ends with little-endian FUS footer magic **`0xD3A12C5E`**, identifying it as STMicroelectronics' encrypted **STM32WB55 wireless coprocessor firmware (`1.19.1.2`)**, installed by the bootloader via FUS/SHCI rather than executed as a plain Cortex-M image.

Type 13 identifies a Broadcom `43430a1` SDIO Wi-Fi build, `7.45.96_TOB (test)`. This is a component's internal build string, not a statement that the complete BPM Vision release is a test release. Its independent image/address space must not be interpreted with the main MCU mapping.

## 13. Security objects and firmware updates

### Separate security roles

| Object | Role and limits |
|---|---|
| Association secret and advertiser key | Association/advertising context; distinct from update-signing authority |
| Update challenge and approval state | Fresh challenge, approval flag and accepted hash; no values published |

### Device proof

This is a different operation from authorizing a firmware update. A certificate, association key, valid firmware file and device-proof signing material have separate roles; they must not be treated as interchangeable credentials.

### Signed update approval

```text
firmware SHA-512: 64 binary bytes
    || device MAC: 6 binary bytes
    || fresh device challenge: 32 bytes
```

The signature is 64 bytes. The signed message is therefore **102 bytes**, not the entire firmware file and not the textual hexadecimal spelling of its SHA-512. This matches the newer update family documented for Body Scan 2 and BeamO.

Consequences:

- Identical firmware files can have different valid approval signatures for different sessions.
- A signature from another challenge or device identity does not authorize the same file in a new session.
- Verifying the response signature directly against the `.bin` file uses the wrong message.
- A correct file checksum does not itself authorize installation.
- This establishes challenge-bound approval; it does not claim that every remaining update/boot check has been fully reconstructed.

### Update-request context

The native session builder includes `auth`, `hash`, `mfgid`, `currentfw`, battery and network context. The update request includes a session identifier, current firmware and challenge. These are authenticated, device-associated operations, **not anonymous public firmware queries**. A standalone client must satisfy the relevant identity/session and challenge requirements; a firmware image alone is insufficient.

No download-access suffixes, credentials, real request identifiers, proofs or nonce values are supplied here.

## 14. Measurement and classification behavior

### Blood pressure

The region selection described in section 7 chooses between two firmware tables. The classifier independently evaluates systolic and diastolic upper limits and returns the more severe resulting class. These are descriptions of firmware behavior, not medical guidance.

| Region | Ordered upper-bound pairs: systolic / diastolic → returned class |
|---|---|
| US (`1`) | `119/79 → 0`; `129/79 → 1`; `139/89 → 2`; `179/119 → 3`; `280/280 → 4` |
| EU (`0`) | `119/79 → 0`; `129/84 → 0`; `139/89 → 1`; `159/99 → 2`; `179/109 → 3`; `280/280 → 4` |

These pairs summarize each table row's upper bounds, not a requirement that both readings fall in the same row. Unsupported region values, or values outside the classifier's bounded tables, return an error. This low-level category code is not itself a notification, a complete diagnosis or proof of a long-term hypertension-risk assessment.

### ECG, Afib and eligibility

The firmware includes ECG recording, result-screen and eligibility handling. Present English presentation strings include:

- “No signs of AFib” and “Atrial fibrillation”.
- “To enable ECG, follow the tutorial in the app and wait for next sync.”
- “ECG not available due to age restrictions”.

ECG diagnostics describe a **500 Hz** input recording path. This confirms that ECG-related firmware is present; it does not prove universal hardware availability, medical authorization, activation for a given profile or a hidden user-accessible ECG mode. The per-user feature selection and review distinctions in sections 5–6 still apply.

Cuff connection, placement, air-leakage results, factory calibration and pressure-controller messages are also present. Actual proprietary measurement equations and confidential calibration material are not published.

## 15. Graphics, colors and composites

### Display hardware, localized strings and shell inventory (revision 221)

Although legacy shell commands retain `oled` naming, BPM Vision 221 drives an **`ST7789V2`** TFT/IPS LCD (`st7789v2 init/deinit/fill`) at **`320 × 240`** with a separate PWM **`backlight`** (`0–100%`). Panel initialization writes `GCTRL` (`0xB7 0x46`), `FRCTRL2` (`0xC6 0x0F`), `VDVSET` (`0xC4 0x20`), `VRHS` (`0xC3 0x0F`), `MADCTL` (`0x36 0xA0`), `VCOMS` (`0xBB 0x1B`), 14-byte negative/positive gamma tables (`0xE1`/`0xE0`), `0xD6 0xA1`, `PWCTRL1` (`0xD0 0xA4 0xA1`), `LCMCTRL` (`0xC0 0x2C`), `PORCTRL` (`0xB2 0x0C 0x0C 0x00 0x33 0x33`), `INVON` (`0x21`), `DISPON` (`0x29`), and `COLMOD` (`0x3A 0x55`, RGB565). All **15** RRE graphics tables (`1,580` nonempty glyphs) verified with **`0` out-of-bounds** rectangles.

Localized UI text covers **5 languages** (`en_EN`, `fr_FR`, `de_DE`, `es_ES`, `it_IT`) with **89 strings per language** (**445** total; see the [localized strings table](BPM_VISION_LOCALIZED_STRINGS.md)). The serial shell registers **70** commands, naming peripherals and subsystems including `st7789v2`, `backlight`, `oled`, `bq25170` (charger), `sonix` (daughterboard MCU), `bpm`, `ecg`, `rre_font`, `screen_test`, `timelimit`, `trace`, `wpp_trace`, `dblib`, `spiflash`, `wftl`, `sfs`, `uslib`, `wslib`, `vasistas`, `wlog`, and `wpm`.

### Catalog and rendering

The graphics are rectangle-run masks, not self-contained PNG images. Descriptor fields select packed rectangle formats, dimensions, code range, rectangle data and index arrays. Colors come from drawing state or a palette. A white mask sheet therefore does **not** mean the screen displays that image in white.

### Symbol and illustration sheets

![BPM Vision symbol masks, page 1](images/bpm-vision/icons-1.png)

![BPM Vision illustration and composite masks, page 2](images/bpm-vision/icons-2.png)

![BPM Vision heart layers, page 3](images/bpm-vision/icons-3.png)

Notable groups:

| Group | Interpretation |
|---|---|
| T09/033–038 | Measurement/history, settings, users, power and help-style menu symbols |
| T11/043–054 | Twelve radial segments; compatible with a progress/spinner drawing, not twelve independent capabilities |
| T11/062–068, 073, 094–098 | Bluetooth, Wi-Fi, LTE-M, signal strength and power/connectivity graphics |
| T12/033–036 | Phone/onboarding outlines and fixed QR graphics; not personalized user QR data |
| T13/033–042 | Instrument, cuff, arm and tubing illustration layers |
| T13/043–045 | Clock/seated-posture instruction graphics |
| T13/048–053 | Layered control/touch illustrations |
| T14/033–092 | Color layers of one heart logo; **not** an animation sequence |

An LTE-M icon is evidence of a UI asset, not proof that every retail hardware variant has an enabled cellular modem. The same caution applies to all capability-looking symbols.

### Recovered color information

![BPM Vision reconstructed color heart](images/bpm-vision/color-composites.png)

The reconstruction combines all 60 masks with the corresponding palette colors. Separate direct drawing paths also establish colored warning, status and cuff/control layers:

![BPM Vision directly traced symbol colors](images/bpm-vision/traced-symbol-colors.png)

Those colored samples are confirmed drawing uses, not a universal color assigned to each glyph. Some masks are deliberately drawn black to erase or cut out part of a composite. Colors can also be supplied dynamically, so the illustrated set is a lower bound on recovered color usage.

### Complete font/glyph listing

The complete sheets include text and nontext masks. They preserve every nonempty glyph in descriptor order; empty code slots are omitted.

- [All glyphs, sheet 1](images/bpm-vision/all-glyphs-1.png)
- [All glyphs, sheet 2](images/bpm-vision/all-glyphs-2.png)
- [All glyphs, sheet 3](images/bpm-vision/all-glyphs-3.png)
- [All glyphs, sheet 4](images/bpm-vision/all-glyphs-4.png)
- [All glyphs, sheet 5](images/bpm-vision/all-glyphs-5.png)
- [All glyphs, sheet 6](images/bpm-vision/all-glyphs-6.png)
- [All glyphs, sheet 7](images/bpm-vision/all-glyphs-7.png)
- [All glyphs, sheet 8](images/bpm-vision/all-glyphs-8.png)
- [All glyphs, sheet 9](images/bpm-vision/all-glyphs-9.png)
- [All glyphs, sheet 10](images/bpm-vision/all-glyphs-10.png)
- [All glyphs, sheet 11](images/bpm-vision/all-glyphs-11.png)
- [All glyphs, sheet 12](images/bpm-vision/all-glyphs-12.png)
- [All glyphs, sheet 13](images/bpm-vision/all-glyphs-13.png)
- [All glyphs, sheet 14](images/bpm-vision/all-glyphs-14.png)
- [All glyphs, sheet 15](images/bpm-vision/all-glyphs-15.png)
- [All glyphs, sheet 16](images/bpm-vision/all-glyphs-16.png)
- [All glyphs, sheet 17](images/bpm-vision/all-glyphs-17.png)
- [All glyphs, sheet 18](images/bpm-vision/all-glyphs-18.png)
- [All glyphs, sheet 19](images/bpm-vision/all-glyphs-19.png)
- [All glyphs, sheet 20](images/bpm-vision/all-glyphs-20.png)
- [All glyphs, sheet 21](images/bpm-vision/all-glyphs-21.png)
- [All glyphs, sheet 22](images/bpm-vision/all-glyphs-22.png)
- [All glyphs, sheet 23](images/bpm-vision/all-glyphs-23.png)
- [All glyphs, sheet 24](images/bpm-vision/all-glyphs-24.png)
- [All glyphs, sheet 25](images/bpm-vision/all-glyphs-25.png)

Machine-readable companion inventories: [tables](images/bpm-vision/tables.json), [glyphs](images/bpm-vision/glyphs.json), [heart palette and composition](images/bpm-vision/color-composites.json), and [direct symbol-color uses](images/bpm-vision/symbol-color-calls.json).

## 16. Diagnostics and unresolved capabilities

The firmware contains factory-test/calibration handling, ECG diagnostics, a serial diagnostic shell, USB charger/status handling and the internal Sonix programming path. Local hardware testing now confirms **readable output, an interactive `shell>` prompt and complete command responses through the USB-C connector**. The **10 kΩ resistor between 3.3 V and SBU**, initially added as a safety precaution, prevented reliable communication on the tested BPM Vision. Removing it and connecting verified 3.3 V directly to SBU restored shell operation. Earlier partial output and the “Withings (shell)” LCD state must not be interpreted as absence of the shell. See [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md) for the resistor findings, schematic and measured BS2 contact mapping. This is TTL UART routing on USB contacts, not USB serial enumeration.

### Console startup and runtime limit, revision 221

Hardware startup observation on firmware `221` confirmed the November 5, 2025 build timestamp, daughterboard/Sonix coprocessor firmware **`1.0.1`** with valid factory calibration and matching configuration, manufacturing/PLS test-station timestamps, and an LPC log entry following a `GPIO` wakeup.

No BeamO-style T-Rex asset group, hidden game menu or confirmed game entry path has been established in this firmware. No embedded audio bank or confirmed playback/codec path has been identified in this pass. These are bounded findings, not proof that all possible hidden features or sounds are absent. (Component 12 is now resolved as the STM32WB55 encrypted wireless-coprocessor image `1.19.1.2`.)

Remaining questions include the Sonix image's internal instruction-set mapping and exact processor/measurement responsibility split; complete screen transitions and dynamic color assignments; and service-side retail/eligibility policy. No conclusion about a hardware region should be drawn from a shared firmware image alone.

## 17. Evidence summary

Static analysis supports the behavior described in this report. Packet captures establish the messages exchanged, while device tests establish the observed effects. Conclusions apply to the revisions listed here.
