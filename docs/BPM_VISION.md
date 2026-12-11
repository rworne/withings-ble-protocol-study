# BPM Vision: protocol, provisioning and firmware

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

**Updated:** 2026-12-03

**Scope:** BPM Vision firmware 221: WPP setup, device authentication, configuration, regional classification, update security, component memory map and display graphics.

**Related:** [Body Scan 2 provisioning](BODY_SCAN_2.md), [WPP command reference](COMMAND_REFERENCE.md), [BeamO](BEAMO.md).

This document reports independent interoperability findings. Examples omit or replace identifying and confidential values. There are no real account/user identifiers, user names, MAC addresses, credentials, download-access tokens or personal measurements. Numeric identity aliases are synthetic.

The document is not an official authorization specification. Device-supported tags, application feature lists, region settings and user eligibility are separate concepts. A supported tag is not proof that a particular device or user is authorized to use it.


## Contents

- [Configuration layers](#1-configuration-layers)
- [Device and version scope](#2-device-and-version-scope)
- [Provisioning stages](#3-provisioning-stages)
- [Firmware package and memory map](#12-firmware-package-and-memory-map)
- [Security objects and firmware updates](#13-security-objects-and-firmware-updates)
- [Measurement and classification behavior](#14-measurement-and-classification-behavior)
- [Graphics, colors and composites](#15-graphics-colors-and-composites)
- [Diagnostics and unresolved capabilities](#16-diagnostics-and-unresolved-capabilities)
- [Firmware location index](#17-firmware-location-index)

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
first_field:BE32 | second_field:BE32 | feature_id:BE16 | feature_value:BE16
```

The final tag/value pair is retained in the feature profile. The first two fields should not be assigned a complete expiry/scheduling interpretation without confirming their semantics in the relevant operation. No such feature records occur in the separate transfer described above.

## 5. Per-user storage and lookup

The feature table uses nine 28-byte profile slots, totaling 252 bytes under persistent key `0x013B`. Each slot consists of a four-byte user identifier and six `(feature_id:u16, feature_value:u16)` positions.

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

The classification region is stored separately under key `0x011F`, as one byte:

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

Operation 0 is set; the handler also supports get and delete. The country text can be up to three characters and is stored separately under key `0x0016`. The corresponding device responses repeat the country data/status.

The Wi-Fi initialization path has an **FR fallback** if the country setting is absent. That is a radio default, not proof that an individual device was sold in France or has EU medical feature permissions.

Locale is supplied separately using command `0x011A`, structure `0x0121`. The setup sends **en**, while the session indicator contains **en_EN**. These are different representations in different configuration fields, not evidence that either determines retail market authorization.

The session indicators also contain `stp: 51` and `mit: 60`. Their values are preserved in the sanitized example, but their full semantics/units are not established in this report.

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


## 12. Firmware package and memory map

### Package identity

Public filename notation: **`wpm08_221_[REDACTED].bin`**. The download-access suffix is deliberately omitted.

- File size: **1,247,316 bytes** (`0x130854`).
- SHA-256: `51c582f252c52ddb15185970cf0d39986c8b6d5aff6fb086ecc1da8de55e1830`.
- Format: little-endian container version 1; 100-byte directory comprising five 20-byte entries.
- Header and directory occupy `0x000000–0x00006B`, including their CRC word.
- Each entry is `type:u16, attributes:u16, offset:u32, length:u32, crc32:u32, version:u32`.
- All five component CRC-32 values and the header CRC match their declared values. CRC is corruption detection, distinct from signature authorization.

| Type | File offset | Length | Declared version | CRC-32 | Component |
|---|---|---|---|---|---|
| 1 | `0x00006C` | `0x09A6F8` | 221 | `9119D494` | Main Cortex-M application, UI, WPP, configuration and update logic |
| 4 | `0x09A764` | `0x008000` | 1 | `C51582C9` | Main-controller bootloader |
| 9 | `0x0A2764` | `0x010000` | 0 | `2EE568E9` | Sonix daughterboard/controller image |
| 12 | `0x0B2764` | `0x01345C` | `0x01130102` | `0EF63C8B` | Opaque auxiliary payload; target/purpose unresolved |
| 13 | `0x0C5BC0` | `0x06AC94` | 0 | `2ABEEC19` | Broadcom Wi-Fi image |

All directory attributes are `0x0010`; their full semantics are not assigned here. Component version fields are independent: type 9's zero must not be read as the controller's measured runtime revision.

The header CRC is `849CE6D7`, covering bytes `0x00–0x67`, with its stored word at `0x68`.

### Main MCU and bootloader

Main-image mapping:

```text
runtime_address = 0x08008000 + file_offset - 0x0000006C
main-image range: 0x08008000–0x080A26F7
initial stack pointer: 0x20030000
reset vector: 0x08015431 (Thumb entry 0x08015430)
```

The type-4 image has an initial stack pointer of `0x20030000` and reset vector `0x08000BB9`, consistent with a bootloader linked at `0x08000000`. Its packaged bytes are a separate image, not an extension of the main-image address conversion. The bootloader has distinct handling for boot/application blocks, external-flash access, version comparisons and CRC checks. Those checks do not replace the application's signed update approval.

### Sonix controller

Type 9 is selected explicitly by the Sonix image-information/update path (`0x08034572` and `0x080345AC`). The firmware describes a daughterboard MCU, a UART-based in-application programming exchange, handshake/key-check stages, ROM transfer and a post-update boot wait. This is an **internal controller update**, separate from the BLE WPP connection to the main processor.

The type-9 payload is not a second main Cortex-M bootloader. Its internal executable mapping and complete responsibility split remain unresolved. Blood-pressure controller commands and factory/calibration operations are present, but this document does not attribute every medical algorithm to a particular processor.

### Shared auxiliary and Wi-Fi images

Types **12 and 13 are byte-for-byte identical to the corresponding components in BeamO firmware 781**. Type 12 has no established decoded structure or target; shared bytes alone do not establish that it is BLE firmware, audio or graphics.

Type 13 identifies a Broadcom `43430a1` SDIO Wi-Fi build, `7.45.96_TOB (test)`. This is a component's internal build string, not a statement that the complete BPM Vision release is a test release. Its independent image/address space must not be interpreted with the main MCU mapping.

## 13. Security objects and firmware updates

### Separate security roles

| Object | Location | Role and limits |
|---|---|---|
| Embedded WPM08 certificate | File `0x099D5D`, runtime `0x080A1CF1`, 230 bytes | Ed25519 certificate, subject and issuer `CN=WPM08`, serial 48, `CA:TRUE`; its self-signature verifies |
| Certificate descriptor | Runtime `0x08075730` | Pointer to the certificate plus length `0xE6`; used by the origin-CA path |
| Firmware-approval verification key | File `0x090004`, runtime `0x08097F98`, 32 bytes | Public Ed25519 key consumed by update-approval verification; not a private signing key |
| Device-proof signing material | Persistent record `0x012C`, read as 64 bytes | Used to sign the device-proof response; device-specific contents are not included in the distributed firmware |
| Device identity | Persistent record `0x0001` | Address text consumed by identity and update logic; not published |
| Manufacturing identity | Persistent record `0x000B`, four bytes | Read independently of the address and classification region |
| Association secret and advertiser key | Installed by `0x0134` | Association/advertising context; distinct from update-signing authority |
| Update challenge and approval state | Volatile RAM | Fresh challenge, approval flag and accepted hash; no values published |

The embedded certificate is valid from **2024-12-19 to 2124-12-18 UTC**. `CA:TRUE` and a valid self-signature describe this certificate; they do not establish acceptance by a public trust store, a retail region, or possession of its private key. Public certificate/key contents are omitted along with all private material.

### Device proof

The `0x09B2` response path at `0x0803E830` combines the supplied host challenge with **32 bytes of freshly generated device randomness**, reads record `0x012C`, and invokes Ed25519 signing. Its response uses `0x09C3`/`0x09C4` TLVs and the completion marker described above.

This is a different operation from authorizing a firmware update. A certificate, association key, valid firmware file and device-proof signing material have separate roles; they must not be treated as interchangeable credentials.

### Signed update approval

The verifier at `0x0803625C` feeds these fields, in order, into Ed25519 verification using the embedded public key:

```text
firmware SHA-512: 64 binary bytes
    || device MAC: 6 binary bytes
    || fresh device challenge: 32 bytes
```

The signature is 64 bytes. The signed message is therefore **102 bytes**, not the entire firmware file and not the textual hexadecimal spelling of its SHA-512. This matches the newer update family documented for Body Scan 2 and BeamO.

The challenge generator at `0x0803622C` creates a 32-byte nonce and tracks whether one exists. Verification clears prior approval first, rejects a missing challenge, and on success stores the approved 64-byte hash and sets the approval flag. The subsequent getter refuses to return an approved hash when that flag is absent.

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

### Catalog and rendering

There are **15 contiguous graphics descriptors**, beginning at `0x080717EC`, with **1,580 nonempty glyphs**: 1,409 text glyphs and 171 symbols/image layers. Table numbers below are zero-based catalog labels; glyph codes are decimal.

The graphics are rectangle-run masks, not self-contained PNG images. Descriptor fields select packed rectangle formats, dimensions, code range, rectangle data and index arrays. Colors come from drawing state or a palette. A white mask sheet therefore does **not** mean the screen displays that image in white.

| Table | Descriptor address | Canvas | Code range | Role |
|---|---|---|---|---|
| 0 | `0x080717EC` | 7 × 11 | 32–127 | Small text |
| 1 | `0x08071800` | 33 × 34 | 32–255 | Text |
| 2 | `0x08071814` | 15 × 16 | 32–127 | Small text |
| 3 | `0x08071828` | 28 × 32 | 32–255 | Text |
| 4 | `0x0807183C` | 47 × 49 | 32–127 | Large numeric/text |
| 5 | `0x08071850` | 23 × 28 | 32–255 | Text |
| 6 | `0x08071864` | 28 × 32 | 32–255 | Text |
| 7 | `0x08071878` | 24 × 28 | 32–255 | Text |
| 8 | `0x0807188C` | 23 × 28 | 46–57 | Restricted numeric/punctuation |
| 9 | `0x080718A0` | 30 × 30 | 33–42 | Small menu symbols |
| 10 | `0x080718B4` | 16 × 16 | 33–50 | Tiny drawing primitives |
| 11 | `0x080718C8` | 64 × 64 | 33–112 | Status, connectivity and measurement symbols |
| 12 | `0x080718DC` | 256 × 170 | 33–40 | Phone/onboarding images and QR masks |
| 13 | `0x080718F0` | 256 × 80 | 33–56 | Cuff/arm instructions and composite parts |
| 14 | `0x08071904` | 90 × 86 | 33–96 | 60-layer color heart |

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

The heart drawing routine at `0x08056D50` selects table 14 and draws codes 33 through 92 in ascending order. Its palette begins at **`0x0807E48B`** (file `0x0764F7`), with four bytes per entry. The RGB channels are converted to RGB565 for rendering. The fourth source byte is not used as opacity in this path.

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

The firmware contains factory-test/calibration handling, ECG diagnostics, a serial diagnostic shell, USB charger/status handling and the internal Sonix programming path. Local hardware testing now confirms **serial debug output through the USB-C connector**, using the external breakout arrangement in [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md). **Interactive command execution has not been confirmed on BPM Vision.** A “Withings (shell)” display or byte echo alone does not establish an interactive shell. This is TTL UART routing on USB contacts, not USB serial enumeration. The guide separates the confirmed result from the BS2-specific internal continuity measurements and unresolved detection conditions.

No BeamO-style T-Rex asset group, hidden game menu or confirmed game entry path has been established in this firmware. No embedded audio bank or confirmed playback/codec path has been identified in this pass. These are bounded findings, not proof that all possible hidden features or sounds are absent. In particular, opaque type 12 remains unassigned.

Remaining questions include the Sonix image's internal mapping and exact processor/measurement responsibility split; the opaque auxiliary payload; complete screen transitions and dynamic color assignments; and service-side retail/eligibility policy. No conclusion about a hardware region should be drawn from a shared firmware image alone.

## 17. Firmware location index

All addresses here are main-MCU runtime addresses unless labeled otherwise. Persistent record identifiers are **not memory addresses**. The distributed package does not contain the device's complete mutable storage.

| Location | Identified purpose |
|---|---|
| `0x08014DB4` | Regional BP classification |
| `0x08071518`, `0x0807157C` | US and EU classification tables |
| `0x08014EBC` | Stored-region classification wrapper |
| `0x08017834` | Device address getter, record `0x0001` |
| `0x08017858` | Manufacturing identity getter, record `0x000B` |
| `0x08029612` | Origin-CA selection/fallback path |
| `0x080344D8` | Auxiliary image lookup used by Sonix operations |
| `0x08034572`, `0x080345AC` | Sonix type-9 image selection |
| `0x0803622C` | Fresh firmware challenge generator |
| `0x0803625C` | Signature verification over hash, MAC and challenge |
| `0x0803BD88`, `0x0803C5D4` | WPP classification-region get/set |
| `0x0803D0D8` | Wi-Fi country operation handler |
| `0x0803E830` | Device-proof response construction/signing |
| `0x08040484`, `0x0804052C` | Apply classification region from session indicators |
| `0x0804079C` | Initialize response/configuration state |
| `0x080407F8`, `0x080408B4` | Native session request format paths |
| `0x08040B38` | Native firmware-update request path |
| `0x08015A58` | Select glyph table |
| `0x08015A9C`, `0x08015AA8` | Drawing color-state setters |
| `0x08016B3C`, `0x08016C28` | Glyph-string and single-glyph drawing paths |
| `0x08056D50` | Layered heart-logo renderer |
| `0x080717EC–0x08071917` | Fifteen graphics descriptors |
| `0x0807E48B` | Heart palette |
| `0x08075730` | Embedded certificate pointer/length descriptor |
| `0x08097F98` | Public update-approval verification key |
| `0x080A1CF1` | Embedded WPM08 certificate |
| RAM `0x20009B02` | Challenge-present state |
| RAM `0x20009B03–0x20009B22` | Current 32-byte firmware challenge |
| RAM `0x20009B23` | Firmware-approval flag |
| RAM `0x20009B24–0x20009B63` | Approved firmware SHA-512 |
| Persistent `0x0016` | Wi-Fi radio country |
| Persistent `0x011F` | BP classification region |
| Persistent `0x012C` | Device-proof signing material; contents omitted |
| Persistent `0x013B` | Feature-profile storage |

The graphics sheets and address inventory contain no firmware binaries, real device identities, private keys or session material.
