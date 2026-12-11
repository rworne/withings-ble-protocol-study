# BeamO: protocol, provisioning and firmware

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

**Updated:** 2026-12-03
**Scope:** Factory-reset setup, BLE security, device authentication, regional and per-profile provisioning, measurement activation and firmware structure.
**Companion:** [WPP command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md).

This document follows BeamO from BLE connection through identification, authentication, configuration delivery, profile feature settings, and completion. It compares a confirmed US unit with a confirmed EU unit. It describes observed behavior, not an official specification or a universal setup sequence.

No MAC addresses, account/user identifiers, names, association keys, authentication challenges/proofs, session tokens, Wi-Fi credentials, or measurements are included. Packet numbers in this document are **one-based Wireshark frame numbers**. The older analyzer/example documents use **zero-based record indices**; for the same capture, frame number = record index + 1. Packet numbers refer to the private source captures and permit the owner to reproduce the analysis; the captures are not included with this document.

## 1. Evidence and terminology

| Label | Meaning |
|---|---|
| **Captured** | Directly observed in a decoded BLE exchange |
| **Firmware** | Established from a traced code/data path in the supplied firmware |
| **Owner-observed** | Behavior reported from experiments on the owner's units |
| **Unresolved** | Meaning or causal relationship not yet demonstrated |

### Evidence overview

| Exchange / artifact | Relevant contents |
|---|---|
| the factory-reset pairing exchange | Full factory-reset pairing, Wi-Fi setup, association installation and acknowledged provisioning |
| US identification exchange | US BeamO identification and existing-association handshake; no full provisioning |
| initial regional setup exchange | US probe, followed by EU setup including Wi-Fi and association-key installation |
| regional configuration-refresh exchange | Identification and configuration refresh for both confirmed regional units |
| Firmware artifact described below | BeamO firmware 781, used to trace storage, activation, algorithm selection and profile isolation |

Configuration refresh and firmware-image transfer are different operations.

The firmware is 1,326,820 bytes, SHA-256:

```text
e1da7439eda074c924e853d2c57ab178d8b36a6f1222d688c224f56484449052
```

Its header word at file offset `0x14` is `0x0000030D` (781). Its firmware getter independently reads 781 from the application image. Main-image file offset `0x6C` maps to runtime address `0x08008000`, with segment length `0xBDD80`. Addresses below use that mapping.

### Regional identity is not firmware version

| Field in the comparison capture | US unit | EU unit |
|---|---|---|
| Reported name | BeamO | BeamO |
| Manufacturing ID | `002E0080` | `002E0080` |
| Bootloader version | 4 | 4 |
| Firmware at capture time | 691 | 781 |
| Provisioned `body.ind.mcr` | 1 | 0 |
| Configured Wi-Fi country | `US` | `US` |

The owner confirmed the regional identity of both units. The owner also reports that the latest US and EU firmware versions are identical, and that EU provisioning temporarily changes the US unit's behavior until the official application restores US provisioning. Consequently **691 versus 781 is a capture-time observation, not a general regional identification rule**.

`002E0080`, shown beside the factory icon, matches the manufacturing ID reported over WPP. It does not distinguish these regional units. Wi-Fi country and language also must not be treated as feature-region identifiers.

## Contents

- [Transport and message framing](#2-transport-and-message-framing)
- [End-to-end provisioning flow](#3-end-to-end-provisioning-flow)
- [Exact regional comparison](#4-exact-regional-comparison)
- [Feature-code map and actual precedence](#5-feature-code-map-and-actual-precedence)
- [Device-wide list versus user authorization](#6-device-wide-list-versus-user-authorization)
- [Country and market identity](#7-country-language-classification-and-market-identity)
- [Firmware evidence index](#8-firmware-evidence-index)
- [Factory-reset pairing](#9-factory-reset-pairing-observed-sequence)
- [Bluetooth security and BS2 comparison](#10-bluetooth-security-and-body-scan-2-comparison)
- [Firmware package and memory map](#11-firmware-package-and-memory-map)
- [Firmware updates and measurement records](#12-firmware-updates-and-measurement-records)
- [Hidden extra menu and T-Rex assets](#hidden-extra-menu-and-t-rex-assets)
- [Audio support and embedded sounds](#13-audio-support-and-embedded-sounds)
- [Remaining work](#14-remaining-work)

## 2. Transport and message framing

The study's Withings service UUID is `00000000-0000-5749-5448-494E47530000`; its WPP data characteristic UUID is `00000004-0000-5749-5448-494E47530000`.

In the analyzed captures:

| ATT operation | Observed handle | Purpose |
|---|---|---|
| Write Request, opcode `0x12` | `0x000C` | Application-to-device WPP data |
| Handle Value Notification, opcode `0x1B` | `0x000C` | Device-to-application WPP data |
| Write to CCC descriptor | `0x000D` | Enable/disable notifications |

Handles are capture-specific; discover characteristics by UUID rather than hard-coding handles across devices.

```text
WPP frame:
    version:u8 | command:BE16 | payload_length:BE16 | payload

Observed version:
    01

TLV within payload:
    type:BE16 | value_length:BE16 | value[value_length]
```

The five-byte WPP header is excluded from `payload_length`. Command IDs and TLV IDs are separate namespaces: command `0x09C3` is not TLV `0x09C3`, and command `0x0112` is not the JSON-chunk TLV `0x0112`.

Reassemble the BLE/ATT transport before parsing WPP. Then buffer until the declared WPP frame length is available. A larger logical transfer can span several complete WPP frames. An ATT packet, WPP frame, and complete configuration document are not necessarily the same boundary.

## 3. End-to-end provisioning flow

```mermaid
sequenceDiagram
    participant A as Official application
    participant D as BeamO
    participant S as Withings backend
    A->>D: BLE connection, GATT discovery, notifications
    A->>D: 0x0101 probe
    D-->>A: Identity or 0x0128 authentication challenge
    A->>D: Existing-association proof when required
    D-->>A: Identity and reciprocal proof when applicable
    A->>D: 0x0111 connection reason
    A->>D: 0x0105 battery
    A->>D: 0x09B2 / 0x09C1 negotiation
    Note over A,D: Initial setup may additionally configure Wi-Fi and install association keys
    Note over A,S: Backend provisioning acquisition is not directly visible in these BLE captures
    A->>D: 0x010D chunked session/configuration JSON
    D-->>A: 0x010D response
    A->>D: 0x09C3 profile-targeted feature records
    D-->>A: 0x09C3 response
    A->>D: Country, locale and additional settings/completion stages
    A->>D: 0x0110 disconnect
    D-->>A: Response
```

The diagram separates the observed BLE delivery from the inferred upstream backend transaction. The BLE capture contains the configuration forwarded by the application, not a packet capture of the application's HTTPS connection. The backend acquisition may occur earlier or overlap other work.

### 3.1 Identification and existing-association authentication

The application sends command `0x0101`, containing:

- TLV `0x012A`: six-byte application information structure.
- TLV `0x0976`: one-byte option observed as `01`.

An already-associated device can answer with command `0x0128`, TLV `0x0122`, instead of immediately returning its full identity. The application responds with command `0x0128`, including application information, an authentication proof in TLV `0x0123`, and a challenge structure in TLV `0x0122`. Successful continuation returns command `0x0101` with identity TLV `0x0101` and, where applicable, a reciprocal proof.

The companion reference documents the separately verified SHA-1 existing-association proof. That mechanism must not be confused with the `0x09B2` negotiation or the firmware's native server-session authentication.

The decoded identity includes the name, MAC address, manufacturing ID, bootloader and firmware values. Both regional units use the same initial command/TLV structure and field lengths. Their addresses and authentication material differ, as expected for distinct devices. A two-byte battery/status response also differs; that difference is not established as regional.

**No decoded initial-handshake field explicitly labels these units US or EU.** Opaque authentication fields have not been exhaustively assigned meanings.

### 3.2 Negotiation: `0x09B2` and `0x09C1`

| Command / direction | TLV | Observed value size and structure |
|---|---|---|
| `0x09B2`, app → device | `0x09C2` | 33 bytes: `20` followed by 32 bytes |
| `0x09B2`, device → app | `0x09C3` | 70 bytes of negotiation material |
| `0x09B2`, device → app | `0x09C4` | 65 bytes, including a length-prefixed 64-byte field |
| `0x09B2`, device → app | `0x0100` | Empty completion marker in the observed response |
| `0x09C1`, device → app | `0x0961` | One byte, observed as `01` |
| `0x09C1`, device → app | `0x09D3` | 33 bytes, including 32 opaque bytes |

Negotiation can repeat around setup stages. Packet sizes alone do not establish a signature algorithm; the device-proof signer and separate update-approval verifier are mapped in the firmware section below.

### 3.3 Initial setup: Wi-Fi and association credentials

The EU setup in initial regional setup exchange contains the following additional steps. These are not required to appear during every later configuration refresh.

| Operation | Command | Relevant packets |
|---|---|---|
| Wi-Fi-related preparation and scan | `0x0104`, `0x0102` | 3917–4325; another scan at 6278–6354 |
| Wi-Fi country | `0x0108` | 4327/4346; 6356/6361 |
| Language | `0x011A` | 4347/4356; 6362/6367 |
| Wi-Fi credential/result exchanges, including retries | `0x0103` | 4830–6030 |
| Interface settings / Wi-Fi enable controls | `0x0109` | 6947/6952 |
| Repeated negotiation | `0x09B2` | 6975–6984 |
| Association credential installation | `0x0134` | 7083/7085 |
| Repeated negotiation | `0x09B2` | 7092–7102 |
| Session/configuration JSON | `0x010D` | 7123–7152 |
| Country and language reapplication | `0x0108`, `0x011A` | 7153–7167 |
| Profile feature settings | `0x09C3` | 7169–7179 |
| Additional setup and completion | `0x0112`, `0x0113` | 7184–7210 |
| Disconnect | `0x0110` | 7291/7293 |

Credential installation command `0x0134` contains TLV `0x0135` (37 bytes: account ID and length-prefixed association key/KL) and TLV `0x0136` (33 bytes: length-prefixed advertiser key). Account identity, user identity and device identity are distinct. No credential values are reproduced here.

### 3.4 Session JSON transfer: `0x010D`

The application forwards the session/configuration document through repeated command `0x010D` frames containing TLV `0x0112`.

```text
TLV 0x0112 value:
    chunk_length:u8 | text[chunk_length]
```

Full observed chunks have a 64-byte TLV value: one length byte (`3F`) and 63 text bytes. **Remove the length byte from every chunk before joining the text.** Concatenating complete TLV values inserts length bytes into the JSON and corrupts reconstruction.

The application finishes the logical transfer with an empty TLV `0x0100`; the device responds with command `0x010D`. The reconstructed documents in the regional comparison both have `status: 0`.

The following are exact non-sensitive **excerpts**, not complete documents or replay payloads:

EU:

```json
{"ind":{"stp":19,"tmp":13,"mcr":0,"ft":[15,27,57,81,82,83,84,85,133,134]}}
```

US:

```json
{"ind":{"stp":19,"tmp":13,"mcr":1,"ft":[12,57,81,82,83,84,85]}}
```

In the complete document, `ind` is under `body`. Other fields include session information, time configuration, user records, duration and creation time. The named user objects in these particular documents **do not contain `ft` fields**. Per-profile feature settings are delivered separately in the subsequent WPP records.

The `mcr` values correlate with the confirmed regional units. BeamO persists the parsed classification-region field under key `0x011F`. The same key/field family selects EU/US blood-pressure classification in the separately studied BPM Vision firmware; BeamO should not be described as implementing blood-pressure measurement on that basis.

### 3.5 Feature configuration: `0x09C3`

| TLV | Value format | Interpretation |
|---|---|---|
| `0x0145` | `target_id:BE32` | Selects the target profile/group for following tag records |
| `0x09D5` | Two BE32 fields, then `tag_id:BE16`, `value:BE16` | Feature record; the first eight bytes are zero in these captures and their broader meaning is unresolved |
| `0x0100` | Empty | Ends the transfer and triggers application/persistence in the inspected path |

Target selection can change within one WPP frame and can continue across frames. **Do not reset the selected target merely because a new frame begins.** In the US capture, one profile's final tag is in the next frame, and guest records also span frames.

An empty device response is an acknowledgment, not evidence that every supplied tag was retained: the firmware filters unsupported IDs before storing records.

In this BeamO firmware, target **0** occupies the guest/no-selected-user slot. The older reference's shorthand “global target” must not be interpreted as automatic defaults inherited by every named user.

## 4. Exact regional comparison

### 4.1 Delivered profile settings

The table lists transmitted ID/value pairs. Unsupported IDs can be transmitted without being stored by firmware 781.

| Device and target | Delivered tag settings |
|---|---|
| EU: named profile A | `15=1, 27=1, 81=1, 82=1, 133=1, 134=1` |
| EU: named profile B | Same as A |
| EU: Guest (`0`) | Same as A |
| US: named profile A | `80=1, 81=1, 82=1` |
| US: named profile B | Same as A |
| US: named profile C | Same as A |
| US: Guest (`0`) | `12=1, 80=0, 81=1, 82=1` |

Thus the US guest's requires-review flag is **not** a device-wide flag applied to all named users. A user-level ECG activation state is distinct from guest mode and from the device-level JSON list.

### 4.2 Packet index in regional configuration-refresh exchange

The EU and US exchanges overlap in time on separate BLE links. Track the link as well as packet order.

| Stage | EU link `0x004C` | US link `0x004B` |
|---|---|---|
| Probe/authentication and identity | 17490–17520 | 17494–17527 |
| Connection reason / battery | 17521–17558 | 17529–17555 |
| `0x09B2` negotiation | 21623–21644 | 24016–24044 |
| `0x09C1` continuation | 21664–21671 | 24058–24063 |
| JSON chunks | 21683–21705 | 24086–24114 |
| JSON completion/response | Through 21710 | Through 24118 |
| Inventory / pending-signal requests | 21711–21718 | 24119–24128 |
| Profile feature settings | 21724–21734 | 24132–24153 |
| Additional raw-data-related operations (`0x0117`, `0x0118`, `0x0135`) | 21735–22345 | 24154–24482 |
| Wi-Fi country / language | 22346–22352 | 24483–24493 |
| Additional settings stage `0x0112` | 22353–22355 | 24494–24499 |
| Disconnect `0x0110` | 22438/22440 | 24573/24577 |

The raw-data-related commands are interleaved synchronization work, not established prerequisites for feature provisioning. Their contents are outside this document's scope. Command `0x0135` here is not credential TLV `0x0135` inside command `0x0134`.

A further firmware-781 probe appears at packet 23657 on link `0x004D`; it must not be mistaken for the US unit's link `0x004B`.

## 5. Feature-code map and actual precedence

The following feature IDs and names identify measurement, presentation, tutorial and sharing capabilities. A feature name does not establish that every firmware implements it.

| Decimal / hex | Established behavior | Qualification |
|---|---|---|
| **80 / `0x0050`** | **ECG No Library**; basic ECG activation and fallback selector | Present on the US named profiles; not by itself proof of a particular consent workflow |
| **27 / `0x001B`** | **ECG SW2**; ECG activation plus newer analysis variant | On selects algorithm version constant `0x01060401` (1.6.4.1) |
| **15 / `0x000F`** | **SpO2 Medical**; SpO₂ activation fallback | Used when legacy tag 3 is missing |
| **81 / `0x0051`** | **Body Temperature**; temperature activation | Associated with the temperature activation tutorial |
| **82 / `0x0052`** | **Heart Respiratory Sounds**; stethoscope recording | Associated with the sound-recording activation tutorial |
| **12 / `0x000C`** | **ECG Requires Review**; ECG recording hidden from the user | Owner-observed: records an ECG while hiding the waveform and results from the user. **Not ECG authorization**; full algorithm effects and the review-clearing workflow remain unresolved |
| **3 / `0x0003`** | **SpO2 Non-Medical**; legacy activation check | Takes precedence over tag 15 when present |
| **4 / `0x0004`** | **ECG SW1**; legacy ECG activation/algorithm fallback | Checked by some routines; not in firmware 781's accepted-tag table |
| **49 / `0x0031`** | **Eyes-Closed Mode** | Accepted by the firmware filter; no BeamO-specific consumer established |
| **57 / `0x0039`** | **How to Use** | Tutorial/help eligibility; precise behavior remains unresolved |
| **83 / `0x0053`** | **Share Healthcare Professional** | Healthcare-professional sharing feature, not a physiological measurement toggle |
| **84 / `0x0054`** | **Share Family** | Family-sharing feature |
| **85 / `0x0055`** | **Share Device** | Device-sharing feature |
| **133 / `0x0085`** | **StethoMe medical** | Medical stethoscope-analysis eligibility label; exact activation path unresolved |
| **134 / `0x0086`** | **eMurmur medical** | Medical stethoscope-analysis eligibility label; exact activation path unresolved |

The app's feature namespace includes tutorial, sharing and medical-analysis capabilities as well as hardware measurement activation. This explains why `body.ind.ft` must not be treated as a list of switches that all execute inside BeamO firmware.

IDs 57, 83, 84, 85, 133 and 134 remain outside the inspected firmware-781 per-profile allow-list. Their names do not contradict that filtering result: a feature can be understood by the app/backend while being ignored by this firmware handler. The names alone do not establish where StethoMe/eMurmur analysis executes.

Tag 12's name, **ECG Requires Review**, is a state/restriction label. It does not make tag 12 the per-user ECG authorization switch. The owner's corrected observation is that BeamO records an ECG while hiding the waveform and results from the user. This supersedes the earlier waveform-only description. The firmware display checks support a restricted presentation mode; they do not independently establish the complete review workflow or what clears the state.

### 5.1 Missing is not the same as off

The profile getter returns success for an existing tag, with its low bit written as the on/off value. Missing tags return `−1`. Consequently a tag can be:

1. Absent.
2. Present and off.
3. Present and on.

Higher bits of a stored value are not used by these boolean checks. Avoid generalizing that observation to every WPP setting.

### 5.2 ECG menu activation

```text
if selected profile has tag 27:
    use tag 27's on/off value
else if selected profile has tag 80:
    use tag 80's on/off value
else:
    leave the entry's existing activation state unchanged
```

Activation precedence examples:

| Profile tags | Menu activation result |
|---|---|
| `80=1`, no 27 | On |
| `80=0`, no 27 | Off |
| `27=0, 80=1` | Off: explicit 27 overrides 80 |
| `27=1, 80=0` | On: explicit 27 overrides 80 |

Both ECG and combined ECG/SpO₂ menu entries use this ECG activation path. The combined measurement's presentation is also affected by other feature checks; do not reduce the full combined mode to this one test.

The explicit activation/check routine has an additional legacy fallback: **27 → 4 → 80**, using the first present tag's value. The menu-state updater skips tag 4. These are separate paths, not contradictory implementations of one identical function.

### 5.3 ECG algorithm selection is a different rule

```text
if tag 27 is on:
    select variant 27, algorithm version 1.6.4.1
else if legacy tag 4 is on:
    select variant 4, algorithm version 1.1.2.0
else:
    select variant 80; this path reports algorithm version 0
```

Here an off tag permits the next algorithm choice, whereas the menu activation path stops at the first **present** tag. Therefore menu eligibility and algorithm selection must be analyzed separately.

A zero algorithm-version return is not proof that no signal processing of any kind takes place. A standalone “Afib Enable” ID has not been independently established.

### 5.4 SpO₂ and other activation checks

- SpO₂: use tag **3** if present, otherwise tag **15**.
- Temperature: check tag **81**.
- Stethoscope: check tag **82**.
- Tag **12** is checked separately from those activation flags and the ECG activation rule.

The measurement table links those checks to specific tutorial prompts, including “Visit the app tutorials to activate ECG recording.” This supports a user-activation workflow. It does not by itself identify the exact legal/consent conditions enforced upstream.

### 5.5 Profile isolation and persistence

The inspected implementation stores up to **nine profile slots**, each containing a user ID and up to **eight feature records**, under persistent key `0x013B`.

Lookup matches the selected user ID exactly. It **does not automatically fall back to target 0** when a named user's tag is absent. With no selected user, the current-user getter returns 0, causing the guest slot to be used.

The BLE parser assembles settings in a working buffer and applies them on the empty `0x0100` marker. A target declaration selects and clears that target's working slot before its feature records are added. This is not simply an append-only list of independent global flags.

The accepted per-profile IDs in firmware 781 are:

```text
80, 12, 3, 15, 81, 82, 27, 49
```

Both the inspected BLE and direct-server feature insertion paths use this filter. Its rejection of IDs 133/134 demonstrates why an acknowledged write must not be taken as proof of an enabled function. Other processors, firmware versions, or application-level uses remain possible.

## 6. Device-wide list versus user authorization

Three layers must remain distinct:

| Layer | What is established |
|---|---|
| `body.ind.ft` | Device-level list delivered in the session/configuration document; different between these US/EU units |
| WPP target-specific feature records | Effective per-profile values sent later by the application and stored by the inspected firmware |
| Measurement activation/display/algorithm checks | Firmware consumers use the selected profile and apply their own precedence rules |

The inspected session JSON schema enumerates `lg`, `stp`, `tmp` and `mcr` under `ind`; it does not enumerate `ft`. Its named-user schema likewise does not establish a session-JSON `ft` inheritance mechanism. The records in these captures contain no named-user JSON `ft` fields.

Therefore **“device-wide defaults, then user overrides” is a useful hypothesis for upstream policy, not a demonstrated generic firmware merge rule**. The application/server may resolve eligibility and authorization before sending effective WPP tags. The exact upstream policy remains unresolved.

The owner reports that US ECG use requires per-user authorization. The captured named-user `80=1` states are consistent with activation having been granted, but these captures do not contain a controlled before/after authorization comparison. Guest's `12=1, 80=0` must not be relabeled as that authorization.

## 7. Country, language, classification and market identity

Wi-Fi country command `0x0108` uses TLV `0x0108` with an operation byte, status byte, and length-prefixed country string. The captured set exchange contains:

```text
00 00 02 55 53
|  |  |  └── ASCII US
|  |  └───── string length 2
|  └──────── status byte, 0 in the observed response
└─────────── operation 0: set
```

Language command `0x011A` carries TLV `0x0121`, observed as `02 65 6E` (length 2, `en`).

The EU unit receives Wi-Fi country `US` while its JSON contains `mcr: 0`. These are demonstrably different settings. Neither English language nor a US Wi-Fi country establishes US medical-feature eligibility.

Firmware also contains a native server-session request builder using `auth` (MAC identity), an authentication hash, `mfgid`, `currentfw`, battery level, duration, trademark and network fields. Its hash input incorporates a persistent device secret. This establishes an authenticated per-device identity path that could support a manufacturing-record lookup.

**Unresolved:** the server's actual regional-selection rule. It could use a device identity/manufacturing record or additional policy inputs. Neither a matching manufacturing ID nor the absence of a readable region field proves which lookup is used. The native firmware request builder is not proof that the companion application constructs its BLE-assisted request identically.

## 8. Firmware evidence index

| Runtime address / location | Role |
|---|---|
| `0x0801400C` | Current selected user ID; 0 when no user selected |
| `0x080140D4` | Explicit measurement activation check, including legacy fallback |
| `0x080141A0` | Measurement-menu activation update |
| `0x08083180` | Measurement-to-activation-tag and tutorial table |
| `0x0803519C`; localization table `0x08082668` | Resolves labels such as ECG, temperature, SpO₂ and stethoscope |
| `0x080322E8` | Exact profile lookup |
| `0x08075B4A` | Tag presence/value getter |
| `0x08032508` | Supported-tag filter |
| `0x0808A216`; file `0x82282` | Eight accepted tag IDs |
| `0x08032534` | BLE profile/tag parser |
| `0x08032334` | Apply/persist profile-tag table |
| `0x0807E946` | Direct-server feature insertion using the same supported-tag filter |
| `0x0806EE62` | Tag-12 helper and its distinct mode-dependent result |
| `0x0806EE8E` | ECG algorithm selector |
| `0x080186C8` | ECG algorithm-version selection |
| `0x08049128`–`0x08049170` | Persist parsed classification region under key `0x011F` |
| `0x080858BC` → `0x080856C4` | Session JSON `ind` schema |
| `0x080493C0` | Native server-session request construction |

The firmware evidence establishes individual code paths; it does not establish physical-device behavior for every possible feature combination or every provisioning stage.

## 9. Factory-reset pairing: observed sequence

The factory-reset pairing exchange contains 7,393 PacketLogger records and 67 decoded WPP messages on the setup connection. The sequence below uses **one-based frame numbers**, matching the convention elsewhere in this document.

| Stage | Commands / contents | Frames |
|---|---|---|
| Identify | `0x0101`; direct identity response, without an intervening existing-association `0x0128` exchange | 4029–4038 |
| Connection context | `0x0111`, then battery `0x0105` | After identity, before first proof |
| First device proof | `0x09B2` challenge and two response frames | 4105–4122 |
| Update-start negotiation | `0x09C1`; response TLVs `0x0961`, `0x09D3` | 4342–4350 |
| Network setup | `0x0104`, scan `0x0102`, country `0x0108`, language `0x011A`, credentials `0x0103`, interface operation `0x0109` | Between update negotiation and second proof |
| Second device proof | Same `0x09B2` response structure | 5870–5883 |
| Install association | `0x0134`; account/KL and advertiser key, then acknowledgment | 5967–5969 |
| Third device proof | Same `0x09B2` response structure | 5973–5984 |
| Session configuration | Seven text chunks, then completion; 395 reconstructed JSON bytes | 5988–6013 |
| Configuration acknowledgment | Device `0x010D` response | 6030 |
| Reapply country/language | `0x0108`, `0x011A` | Before profile features |
| Profile feature transfer | Four `0x09C3` frames, then acknowledgment | 6056–6070 |
| Finish | `0x0112`, `0x0113`, then `0x0110` and response | End of setup |

A full factory reset therefore does **not** remove the later device-proof stage. Installing association credentials is also distinct from proving the device's identity.

### Device-proof wire structure

All three exchanges have the following structure:

```text
Application -> BeamO, command 0x09B2:
    TLV 0x09C2, length 33:
        0x20 | host challenge[32]

BeamO -> Application, first command 0x09B2 response:
    TLV 0x09C3, length 70:
        0x20 | 32-byte field | 0x20 | 32-byte field | 0x00000807

BeamO -> Application, second command 0x09B2 response:
    TLV 0x09C4, length 65:
        0x40 | proof[64]
    TLV 0x0100, length 0
```

The response is split across two WPP frames: payload lengths 74 and 73 bytes. Completion belongs to the logical exchange, not necessarily the first response frame. This matches the BS2 proof-field sizes and metadata. The BS2 implementation identifies host challenge, fresh device randomness and an Ed25519 signature; the capture alone does not establish its signing key or algorithm. The firmware signing path is described in the memory-map section below. Matching layouts are evidence of a shared protocol family, not proof of interchangeable credentials.

### Association and session configuration

Association installation carries:

```text
0x0135, 37 bytes: account_id:BE32 | 0x20 | KL[32]
0x0136, 33 bytes: 0x20 | advertiser_key[32]
```

The acknowledged JSON has top-level `status` and `body`. Body fields are `sessionid`, `syp`, `sp`, `ind`, `duration` and `creation_time`. Three profile objects are nested under `body.sp.users`; their field names are `id`, `sx`, `fn`, `bd`. Profile values and session identifiers are omitted here.

Exact non-identifying device-feature excerpt from this capture:

```json
{
  "ind": {
    "stp": 19,
    "tmp": 13,
    "mcr": 1,
    "ft": [12, 57, 81, 82, 83, 84, 85, 132, 134]
  }
}
```

This is an excerpt, not a complete session document. Its `mcr: 1` is consistent with the previously observed US classification value; it is not a substitute for independently establishing a unit's market identity.

The following effective profile records are sent separately:

| Target | Delivered feature values |
|---|---|
| Each of three named profiles | `80=1, 81=1, 82=1, 132=1, 134=1` |
| Guest, target 0 | `12=1, 80=0, 81=1, 82=1, 132=1, 134=1` |

The newer US configuration includes IDs 132 and 134, absent from the older US example. ID 134 has the established feature name **eMurmur medical**. ID 132's exact feature name and firmware consumer have not been established in this reference; it must not automatically be substituted for ID 133, **StethoMe medical**.

**Rollout timing:** the owner identifies **October 1, 2026** as the StethO rollout. That service rollout is separate from firmware delivery, which the owner reports occurred in batches. Capture differences must not be used to infer a firmware release date or to equate a firmware update with the service launch. Basic sound recording (`82`) is also distinct from the newer medical sound-analysis eligibility.

The firmware-781 allow-list documented above still applies to that inspected handler: neither 132 nor 134 is in it. The new capture shows what the application transmits; it does not by itself show a changed firmware storage filter or where medical sound analysis executes.

One incomplete lower-level L2CAP fragment was reported elsewhere in this capture. All three proof exchanges and the terminated, acknowledged JSON transfer reconstructed successfully. This is not a claim that every radio packet was captured without loss.

## 10. Bluetooth security and Body Scan 2 comparison

The captured BeamO WPP traffic is directly readable at the host-side ATT layer, without the BS2's additional TLS record wrapper. That does **not** establish that it crossed the air unencrypted.

A contemporaneous owner-supplied Bluetooth keychain entry contains a **Local Encryption / Long-term Key**, a one-byte key-length field `0x10` (16 bytes), and a **Remote IRK**. This establishes stored BLE bonding material. The LTK supports link encryption; the IRK resolves a peer's private addresses. The internal key-type value `0x03` is recorded without assigning an unverified Apple-specific enumeration meaning. No key values are reproduced.

Bonding material alone does not prove that link encryption was active at every point in this particular capture. That requires matching successful HCI encryption events to the connection. Host-side PacketLogger can expose plaintext ATT after the Bluetooth controller has decrypted radio traffic.

| Layer / operation | BeamO evidence | BS2 evidence |
|---|---|---|
| Application transport | Direct WPP over BLE in inspected pairing | WPP within TLS over BLE |
| Bluetooth bonding | Stored LTK and remote IRK reported at pairing | Not determined by this BeamO comparison |
| TLS account context and certificate | Not present as a WPP transport requirement in this capture | Account-context preamble and certificate-authenticated TLS |
| Device proof | `0x09B2`, same field lengths and completion structure | Separate proof, beyond TLS certificate acceptance |
| Association installation | `0x0134`, KL and advertiser key | Same command/field family |
| Session configuration | Chunked `0x010D` JSON | Same command/field family |
| Effective features | Targeted `0x09C3` feature records | Same general record family; device-specific consumers |
| User menus | Measurement activation and selected-profile checks documented here | Additional structured per-profile screen-list protocol |

Bluetooth LTK/IRK, association KL/advertiser key, TLS credentials and device-proof signing material have different roles. None should be treated as automatically interchangeable. No BeamO private signing-key extraction or proof forgery is established by this capture.

## 11. Firmware package and memory map

The supplied version-781 package is 1,326,820 bytes. The firmware filename may be represented publicly as `sct02_781_[REDACTED].bin`; its distribution suffix is deliberately omitted.

### Container directory

The 108-byte header contains format value 1, a 100-byte descriptor area, five 20-byte descriptors and a trailing CRC32. The header CRC32 over bytes `0x000000–0x000067` matches the stored value `0xE4EEF144` at `0x68`.

Each descriptor is little-endian:

```text
type:u16 | attributes:u16 | offset:u32 | length:u32 | crc32:u32 | version:u32
```

All five descriptors have attributes `0x0010`.

| Type | Package offset | Length | Descriptor version | CRC32 | Identification |
|---|---|---|---|---|---|
| 1 | `0x00006C` | `0x0BDD80` | 781 | `B0A2B501` | Main application |
| 4 | `0x0BDDEC` | `0x008000` | 4 | `0E3F818D` | Bootloader |
| 12 | `0x0C5DEC` | `0x01345C` | `0x01130102` | `0EF63C8B` | Auxiliary payload; precise role unresolved |
| 13 | `0x0D9248` | `0x06AC94` | 0 | `2ABEEC19` | Broadcom/Cypress Wi-Fi firmware |
| 15 | `0x143EDC` | 7 bytes, plus one padding byte | 0 | `8A766968` | `SCT02` family marker |

CRC32 values match the declared component bytes for types 1, 4, 12 and 13. Type 15's CRC matches its eight-byte padded extent. These checks validate package structure and accidental-error detection; CRC32 is not a cryptographic signature.

### Executable images

| Image | Mapping | Initial stack pointer | Reset vector, including Thumb bit |
|---|---|---|---|
| Main | File `0x6C` maps to runtime `0x08008000` | `0x20030000` | `0x080196CD` |
| Bootloader | File `0xBDDEC` maps to runtime `0x08000000` | `0x20030000` | `0x08000BA9` |

For the main image, `runtime = 0x08008000 + package_offset - 0x6C`. Stack-vector values are not a complete RAM-size determination. Package offsets are not live memory addresses. The type-12 payload does not begin with a conventional matching Cortex-M vector pair; its format and processor destination remain unresolved here.

### Shared Wi-Fi payload

Type 13 is **byte-for-byte identical** to the corresponding component in the inspected BS2 firmware 1831. The BS2 reference identifies that payload as Broadcom/Cypress **43430a1-family Wi-Fi firmware**, with an SDIO interface, version `7.45.96_TOB (test)`, build `gc019aadd`, and FWID `01-cb831533`.

This establishes a shared bundled Wi-Fi image, not identical main processors, identical boards, or a shared medical-feature region selector. Radio regulatory configuration must remain distinct from medical provisioning.

### Identified persistent records

A [sanitized diagnostic database inventory](BEAMO_DATABASE_INVENTORY.md) documents the exported record IDs, layouts, profile settings and runtime snapshots. Credential values and individual identities are omitted.

| Record | Established role | Qualification |
|---|---|---|
| `0x0001` | Device MAC identity | Getter uses an 18-byte string buffer |
| `0x0003` | Native server-session secret | Getter uses a 17-byte buffer; value not published |
| `0x000B` | Manufacturing identifier | Four-byte value |
| `0x011F` | Classification region | One-byte stored field |
| `0x013B` | Profile feature table | Up to nine profile slots and eight feature records per slot in the inspected implementation |

The downloadable firmware contains code that accesses persistent records; it does not imply that an individual unit's provisioned record contents are included in the firmware file. The following inventory identifies recovered public objects and graphics tables; it is not an exhaustive inventory of every cryptographic object or drawing primitive.

### Security objects and their locations

All offsets and runtime addresses below refer to firmware **781**. Public objects are identified by location and purpose; their raw bytes are omitted as well. Persistent record IDs are logical identifiers, **not fixed flash addresses**. Their physical storage locations are not established here.

| Object | Package offset / runtime location | Size | Role and limits |
|---|---|---|---|
| Embedded SCT02 CA certificate | File `0x0BCC78`; runtime `0x080C4C0C` | 230 bytes | Ed25519 certificate; subject and issuer `CN=SCT02`, serial 71, `CA:TRUE`. Self-signature verified. Valid June 28, 2022–June 27, 2122. A public trust object, not a private signing key. |
| Public key inside that certificate | File `0x0BCCDF`; runtime `0x080C4C73` | 32 bytes | Certificate's Ed25519 public key. Its presence does not imply the CA private key is on the device. |
| Default CA descriptor | File `0x08206C`; runtime `0x0808A000` | 8 bytes | Pointer and length for the embedded CA; used by the certificate-verification path. A separate redirected-CA path is also present. |
| Firmware-update approval public key | File `0x0B2E4E`; runtime `0x080BADE2` | 32 bytes | Passed to the update-signature verifier at `0x0803EAB4`; separate from the SCT02 certificate's public key. |
| Device-proof signing material | Persistent record `0x012C`; load at `0x08047300–0x08047304` | 64-byte record | Supplies signing material for the `0x09B2` response. The record itself is not included as per-device data in this firmware inventory. |
| Certificate-related persistent record | Record `0x012B`; queried at `0x0806FE96` | Query bound `0x202` bytes | Certificate-related availability check; full stored layout and installed contents are not established here. |
| Alternate CA record | Persistent record `0x0142`; reader `0x080772AE` | Read bound `0x11A` bytes | Supplies the redirected CA path when available; a read bound is not a claim that the record always occupies that many bytes. |
| Native session secret | Record `0x0003`; getter `0x0806FDC2` | 17-byte read buffer | Used by the native server-session authentication path. Not an embedded universal secret. |
| Device identity | Record `0x0001`; getter `0x0801B97C` | 18-byte read buffer | MAC identity used by native session authentication and update verification. |
| Association KL and advertiser key | Installation through `0x0134`, fields `0x0135` / `0x0136` | 32 bytes each | Separate ownership/association and advertising roles; physical persistent locations not established in this reference. |
| Bluetooth LTK and IRK | Bluetooth bonding storage | LTK length 16 bytes in supplied entry | BLE link encryption and address resolution; not the WPP signing key. Their device-side storage addresses are unresolved. |

The certificate verifier uses the default CA descriptor at `0x0808A000` when an alternate CA is unavailable. Another certificate-handling path reads record `0x012C`, verifies a supplied certificate and compares its public key with device-held material. This supports separating certificates, device-held signing material and firmware-update authorization keys rather than treating them as one interchangeable credential.

### Device-proof signing path

The BeamO firmware now supplies evidence beyond the matching packet lengths:

1. Handler `0x080472A4` takes the supplied challenge and generates 32 bytes of fresh randomness.
2. It assembles the challenge followed by the fresh randomness.
3. It loads the 64-byte persistent record `0x012C`.
4. Call `0x08047334` invokes signer `0x08074FD2`. Its key expansion and signing operations are consistent with Ed25519, including SHA-512 and the expected scalar clamping.
5. The resulting response is transferred using the previously documented `0x09C3` and `0x09C4` fields, followed by completion.

This identifies a firmware signing path and key-record dependency. It does not reveal a particular device's private key or constitute independent verification of the captured proof against a separately established device public key.

### Update approval and transient RAM

Verifier `0x0803EAB4` processes the supplied 64-byte hash, six decoded MAC bytes and current 32-byte update challenge, in that order, with the separate embedded update public key. This is the same message layout established for BS2:

```text
hash[64] | device_MAC[6] | current_update_challenge[32]
```

This is a firmware code-path finding for BeamO; a complete captured BeamO approval has not been independently verified against these inputs in this document. It must not be described as a signature directly over the whole firmware file.

| RAM address | Role |
|---|---|
| `0x200044C7` | Update challenge-generated flag |
| `0x200044C8–0x200044E7` | Current 32-byte update challenge |
| `0x200044E8` | Trusted-hash/approval flag |
| `0x200044E9–0x20004528` | Accepted 64-byte image hash |

Generator `0x0803EA84` creates the challenge. The verifier refuses an approval without a generated challenge, sets the trusted-hash state only after successful verification, and stores the approved hash. Image completion at `0x0803EEF4` requires a trusted hash and compares the received image's SHA-512 before continuing. These checks do not by themselves establish every bootloader enforcement path or all replay properties.

### Graphics tables and glyph inventory

The main application contains **25 contiguous 20-byte RRE descriptors**, from `0x080835A4` to `0x08083784`. Each identifies a rectangle encoding, canvas dimensions, first/last glyph code, rectangle-data pointer, index pointer and an additional layout word. That word must not be treated as a universal text-versus-icon flag: the small text font also has a zero value.

The catalog reconstructs **2,890 nonempty glyph entries**: 2,444 text-font entries in tables 0–15 and **446 symbol/image/animation-layer entries** in tables 16–24. Counts include repeated artwork at different sizes and separate layers; they are not counts of unique complete screens. Table numbers below are catalog indices, not WPP identifiers.

The decoder implements the rectangle formats used by the renderer at `0x0801A3C4`: two-byte packed rectangles (type 0), three-byte packed rectangles (type 3), and four-byte rectangles (type 6). Index boundaries, rectangle extents and firmware bounds were checked for every cataloged descriptor.

| Table | Descriptor runtime | File offset | Canvas | Glyph codes, decimal | Encoding | Nonempty entries |
|---|---|---|---|---|---|---|
| 0 | `0x080835A4` | `0x07B610` | 7 × 11 | 32–127 | 0 | 95 |
| 1 | `0x080835B8` | `0x07B624` | 33 × 34 | 32–255 | 3 | 222 |
| 2 | `0x080835CC` | `0x07B638` | 56 × 46 | 48–90 | 3 | 43 |
| 3 | `0x080835E0` | `0x07B64C` | 15 × 16 | 32–127 | 0 | 95 |
| 4 | `0x080835F4` | `0x07B660` | 28 × 32 | 32–255 | 3 | 223 |
| 5 | `0x08083608` | `0x07B674` | 47 × 49 | 32–127 | 3 | 95 |
| 6 | `0x0808361C` | `0x07B688` | 23 × 28 | 32–255 | 3 | 222 |
| 7 | `0x08083630` | `0x07B69C` | 20 × 23 | 32–255 | 3 | 223 |
| 8 | `0x08083644` | `0x07B6B0` | 18 × 22 | 32–255 | 3 | 223 |
| 9 | `0x08083658` | `0x07B6C4` | 28 × 32 | 32–255 | 3 | 223 |
| 10 | `0x0808366C` | `0x07B6D8` | 27 × 30 | 32–255 | 3 | 223 |
| 11 | `0x08083680` | `0x07B6EC` | 20 × 23 | 65–255 | 3 | 121 |
| 12 | `0x08083694` | `0x07B700` | 24 × 28 | 32–255 | 3 | 223 |
| 13 | `0x080836A8` | `0x07B714` | 26 × 30 | 32–255 | 3 | 189 |
| 14 | `0x080836BC` | `0x07B728` | 23 × 28 | 46–57 | 3 | 11 |
| 15 | `0x080836D0` | `0x07B73C` | 27 × 36 | 44–57 | 3 | 13 |
| 16 | `0x080836E4` | `0x07B750` | 40 × 40 | 33–46 | 3 | 14 |
| 17 | `0x080836F8` | `0x07B764` | 16 × 16 | 33–132 | 0 | 13 |
| 18 | `0x0808370C` | `0x07B778` | 64 × 64 | 33–132 | 3 | 99 |
| 19 | `0x08083720` | `0x07B78C` | 256 × 170 | 33–74 | 6 | 34 |
| 20 | `0x08083734` | `0x07B7A0` | 64 × 64 | 33–132 | 3 | 72 |
| 21 | `0x08083748` | `0x07B7B4` | 64 × 64 | 33–72 | 3 | 34 |
| 22 | `0x0808375C` | `0x07B7C8` | 90 × 86 | 33–96 | 6 | 60 |
| 23 | `0x08083770` | `0x07B7DC` | 41 × 39 | 33–96 | 3 | 60 |
| 24 | `0x08083784` | `0x07B7F0` | 21 × 20 | 33–96 | 3 | 60 |

### Identifiable glyph families

Visual labels describe artwork, not proof that a feature is enabled or implemented. In particular, a shared-library symbol such as LTE-M is not evidence that BeamO has a cellular modem.

| Table / code | Visible artwork |
|---|---|
| 16 / 33 | Stethoscope |
| 16 / 34 | Thermometer |
| 16 / 35 | Heart with waveform |
| 16 / 36 | Droplet / oxygen-style symbol |
| 16 / 37 | Combined waveform and droplet |
| 16 / 38–39 | Sharing/users and add-user symbols |
| 16 / 40 | Power |
| 16 / 41–46 | Heart, person, door/exit, lungs, atom-like symbol and settings gear |
| 18 / 75–77 | `bpm`, percent and `SpO₂` labels |
| 18 / 80 | Recording label |
| 18 / 88–92 | Circular-arrow animation variants |
| 18 / 93–95 | Globe, location and factory symbols |
| 18 / 107–109 | Bluetooth, Wi-Fi and LTE-M artwork |
| 18 / 120–123 | Battery outline/fill components and up/down arrows |
| 19 | Larger illustrations/layers, with a 256 × 170 canvas |
| 20 | Chrome-Dino-style ground, score lettering, cacti, pterodactyl and upright/ducking T-Rex assets |
| 21 | Repeated arc-shaped frames consistent with animation |
| 22–24 | Withings heart color-composite layers at three canvas sizes |

### Recovered colors and composite images

The Withings heart is a **60-layer composite**, not one monochrome glyph or 60 independent animation frames. Renderer `0x0806216C` selects a supplied descriptor and draws codes **33–92 in ascending order**, using a shared palette at runtime `0x08094AF1` (package offset `0x08CB5D`). Each four-byte palette entry supplies red, green and blue bytes; the drawing code converts those channels to RGB565. The fourth byte is not used as an alpha blend value by this path.

| Composite | Glyph table | Native canvas | Layers | Palette |
|---|---|---|---|---|
| Large Withings heart | 22 | 90 × 86 | 60 | Shared RGB-to-RGB565 palette |
| Medium Withings heart | 23 | 41 × 39 | 60 | Same palette |
| Small Withings heart | 24 | 21 × 20 | 60 | Same palette |

A separate rendering path at `0x080616EC` draws the large heart while interpolating its palette colors against a runtime color, supporting a changing appearance. The image below reconstructs the fixed-palette path; it does not invent intermediate animation states.

![BeamO Withings heart composites in recovered colors](images/beamo/color-composites.png)

The [composite color inventory](images/beamo/color-composites.json) records source palette channels, RGB565 values and layer order. These are graphic color values, not device credentials.

Ten additional fixed-color symbol uses were traced, including different colors for the same circle glyph in different contexts. Thus a glyph does not necessarily have one permanent color.

| Table / glyph | RGB565 | Drawing call site |
|---|---|---|
| 18 / 110 | `0x7C5F` | `0x8015a6e` |
| 18 / 36 | `0x8F94` | `0x806258e` |
| 16 / 34 | `0x643F` | `0x8064bbe` |
| 18 / 67 | `0xF800` | `0x80650d0` |
| 18 / 51 | `0xFFFF` | `0x80650ee` |
| 18 / 43 | `0x31B9` | `0x80653c2` |
| 18 / 65 | `0xFFFF` | `0x80653dc` |
| 18 / 43 | `0xC986` | `0x806658e` |
| 18 / 72 | `0x0000` | `0x80665a8` |
| 19 / 64 | `0xB4AD` | `0x8066f38` |

![BeamO symbols with traced colors](images/beamo/color-symbols.png)

The [symbol color inventory](images/beamo/color-symbols.json) preserves these call-site-specific values. This is a conservative set of directly resolved uses, not an assertion that every dynamic color has been recovered. Black symbols are shown against a contrasting background for visibility.

### Individual masks

The following sheets retain every nontext glyph/layer as a **monochrome mask** for indexing. Their white shapes are not claims about on-device colors. Use the recovered composites above for the complete heart images; other context-dependent colors and animation sequences remain unresolved.


![BeamO glyph masks, sheet 1](images/beamo/glyphs-1.png)

![BeamO glyph masks, sheet 2](images/beamo/glyphs-2.png)

![BeamO glyph masks, sheet 3](images/beamo/glyphs-3.png)

![BeamO glyph masks, sheet 4](images/beamo/glyphs-4.png)

![BeamO glyph masks, sheet 5](images/beamo/glyphs-5.png)

![BeamO glyph masks, sheet 6](images/beamo/glyphs-6.png)

![BeamO glyph masks, sheet 7](images/beamo/glyphs-7.png)

The [table inventory](images/beamo/glyph-tables.json) lists descriptor and data/index addresses. The [glyph index](images/beamo/glyph-index.json) lists every nonempty entry, including text glyphs. Individual mask files and the complete text-font contact sheets are supplied in the separately generated local glyph archive.

### Hidden extra menu and T-Rex assets

Firmware 781 contains a hidden **Extra 0** submenu with **Credits** and **T-Rex** entries. Its T-Rex screen displays **Press to play**. The recovered artwork corresponds visually to the Chrome Dino/T-Rex runner family: scrolling ground, cactus obstacles, flying pterodactyls, a running/ducking dinosaur, score digits, a high-score label and restart artwork.

This identifies the intended game style, not the provenance of its source code. Embedded community ports exist, but no particular development-kit demo or third-party implementation has been matched to this firmware. The custom menu and input integration do not establish whether a complete game was intended to remain in this release.

#### Menu and renderer paths

| Runtime address | Established role |
|---|---|
| `0x08066194` | Builds the Extra 0 submenu with Credits and T-Rex entries |
| `0x08066248` | Dispatches the T-Rex selection |
| `0x080663BC` | Installs the extra-screen descriptor |
| `0x08089AC0` | Screen descriptor labeled internally as extra 01 screen |
| `0x08089F28` | Callback table: event, initialization, background; two remaining entries zero |
| `0x08066280` | Intro initialization, text drawing and selection of table 20 |
| `0x08066360` | Intro button-event handler |
| `0x08066260` | Background callback; clears using the runtime screen color |
| `0x0801A3C4` | Generic RRE glyph renderer |
| `0x08019D28` / `0x08019D34` | Foreground/background color setters |

The intro clears the screen with RGB565 `0xDEF6` and draws its text in black using table 9. It then selects table 20 and sets colors `0x9223`, `0xDEF6`, `0x0262` and `0x245F` consecutively. **No sprite-drawing calls occur between those color changes**, so the constants cannot reliably be assigned to individual dinosaurs, cacti or other layers.

A whole-package search found only one direct pointer occurrence for table 20's descriptor, in the intro initializer. The traced screen disables its timers. Its event callback arms on a button press and handles a Left-button release through the screen-return path; it does not contain a jump, collision, scrolling, score-update or game-over drawing routine.

The supported conclusion is therefore **a hidden menu, intro and retained game assets, with no working gameplay renderer identified in the traced path**. An unfinished, disabled or stripped implementation is plausible. Absence of additional direct references is not a proof that no indirect code exists elsewhere.

#### Animation and composite groupings

| Table / codes | Interpretation | Confidence |
|---|---|---|
| T20 / 33–44 | Terrain strips suitable for scrolling ground | Visual identification; sequence unresolved |
| T20 / 45–47 | Segmented GAME OVER lettering | Visible text |
| T20 / 48–57 | Digits 0–9 | Visible text |
| T20 / 58–60 | HI label, restart icon and cloud | Visual identification |
| T20 / 61–64 | Pterodactyl poses; likely two silhouette/detail pairs | Visual pairing, not traced gameplay calls |
| T20 / 65–78 | Cactus obstacle variants and detail layers; some groups use more than two pieces | Visual composite candidates |
| T20 / 79–85 | Moon phases / scenery variants | Not established as a timed animation |
| T20 / 86–88 | Star variants | Twinkling is a possibility, not a verified sequence |
| T20 / 89–98 | Upright dinosaur poses, running variants and small detail masks | Visual identification; not all consecutive entries are independent frames |
| T20 / 99–103 | Ducking dinosaur poses and detail masks | Visual pairing; timing unresolved |
| T18 / 88–92 | Circular-arrow variants | Visually consistent with a rotating synchronization indicator |
| T19 / 36–58 | Device, hand and contact illustrations with separate detail components | Exact instructional combinations unresolved |
| T21 / 33–63 | Base/highlight shapes used in a changing layered graphic | Frame selection and movement supported by code |

The T21 renderer at `0x08064778` selects successive glyphs with a counter, advances through a position table at `0x08089DB8`, draws overlapping elements and interpolates colors. This establishes animation-related behavior independently of the unresolved T-Rex renderer. It must not be described as part of the dinosaur game solely because its descriptor is adjacent.

![Candidate game sprite pairings](images/beamo/game-sprite-pairings.png)

**The brown sprite colors and pairings in this illustration are inferred.** The source masks are extracted artwork, but no game-specific palette has been established. In contrast, the Withings heart palette and compositing order above are directly traced.

#### Hidden-menu input sequence and access limits

The splash-screen handler accumulates three-bit button values using:

```text
state = (state OR (button_code AND 7)) << 3
```

The six directional values **Up, Up, Down, Down, Left, Right** produce `0x000DC850`, matching the extra-menu check. The input accumulator is in RAM at `0x20002BC4`, initialized to zero when this screen starts. Ordinary button-down and double-click events are accepted; release events are ignored. Double-click classification replaces the second ordinary press event, rather than adding another event, so both classifications produce the same six-input result.

**This is a code-derived sequence, not a verified physical-device activation procedure.** The owner tried it repeatedly on firmware 781 without exposing the menu. No successful timing recipe is established.

The accepting screen is internally labeled **splash screen color logo**. Its call site checks the boot reason for **POWER ON** and skips this path for certain saved operating modes (3–6). The bootloader derives POWER ON from a hardware power/brownout-reset flag, separately from HARD RESET and SOFT RESET. A logo appearing during another path does not prove the unlock handler is active. No factory-reset, account, market or provisioning-feature condition was identified within the accumulator/menu check itself.

Earlier estimates of a fixed 1.8-second entry window are **not verified** and must not be used as instructions. The screen uses a fade counter and a 40-tick timer; orientation events and task scheduling affect progression. Startup also contains a center-button release barrier before normal event forwarding. How these interact on hardware remains unresolved.

#### Button holds and observed reboot behavior

| Threshold / action | Finding |
|---|---|
| Debounce | Driver waits 21 ticks before accepting a candidate press |
| Multi-click classification | Uses a 200-tick comparison after the preceding event/release |
| Long-hold reporting | Repeats at 1,000-tick intervals while held |
| Third long-hold report during startup | Selects a setup-related mode, subject to current-state checks |
| Seventh long-hold report during startup | Selects a mode routed to Settings after the startup barrier |
| Approximately 15-second center hold | **Owner-observed reboot**; implementing path and reset classification unresolved |
| Menu Off | Owner reports sleep behavior; not established as a full power disconnection |

The nominal three-/seven-second interpretations depend on the tick timebase and startup scheduling; they are not universal button actions on every screen. The owner's approximately 15-second reboot observation supersedes any implication that the shorter software thresholds exhaust all hold behavior. No full-power-off button combination has been verified.

#### Illustrative screen reconstructions

![Extra menu and intro reconstruction](images/beamo/extra-menu-intro-reconstruction.png)

Menu labels and intro text/font/background are recovered; menu geometry and exact text placement in this illustration are approximate.

![Illustrative game reconstruction](images/beamo/illustrative-gameplay.gif)

**This animation is a reconstruction, not captured or emulated device gameplay.** It uses the corrected running and ducking T-Rex masks and the flying pterodactyl artwork. Movement, obstacle placement, scores, layer pairings, game colors and timing are illustrative. It does not demonstrate a functioning game in firmware 781.

## 12. Firmware updates and measurement records

### Update negotiation versus installation

The reset capture includes `0x09C1` and a length-prefixed 32-byte response field. It does not show a complete firmware-image installation. The presence of update negotiation during setup is not evidence that a newer firmware was downloaded or installed.

BeamO firmware offers inspected in this study include an image URL, version, hashes, a 64-byte signature field and SHA-512. A signed offer and the BLE proof exchange are different protocol objects. Matching commands and field lengths alone would not establish the BS2's exact firmware-approval message for BeamO; the BeamO firmware trace above provides separate code-path evidence. The firmware verifier and trusted-hash checks are mapped above; independent captured-signature verification and complete bootloader enforcement remain separate questions.

The firmware's native server-session builder incorporates device MAC identity and a persistent secret-derived authentication hash. This is an authenticated device path, not an anonymous firmware lookup. The exact companion-app request construction is a separate question. Distribution URLs, individual identifiers, authentication values and private key material are omitted.

### Measurements and synchronization

BeamO's identified measurement families are ECG, SpO₂, temperature and digital stethoscope sounds. Feature eligibility, recording, analysis and presentation are separate stages. A recording can exist while its display or interpretation is restricted, notably under ECG Requires Review.

The wider study has recovered ECG and stethoscope recordings and documents pending-signal retrieval (`0x0147`) and acknowledgment/queue advancement (`0x0148`). Those operations are synchronization, not factory-reset setup prerequisites. See the [command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md) and the repository's existing ECG/stethoscope illustrations. This reference does not claim an exhaustive signal-container or measurement-algorithm specification.

Actual proprietary measurement and interpretation equations, private credentials and signing secrets are not published.

## 13. Audio support and embedded sounds

Firmware 781 contains stethoscope capture and sound-file handling, SAI digital-audio support, and a **TLV320AIC3104** audio-codec driver. Filter configuration includes left/right DAC processing. These support the device's audio functions but do not independently establish an embedded sound-effect player.

The stethoscope initialization path configures the internal codec and its analog headphone-output routing. Codec initialization is at `0x0803D578`, and output-routing configuration is applied through `0x0807821A`. No USB audio-device identification or negotiation was found in this traced path. This supports a passive analog adapter interpretation, but the USB-C contact routing and any separate accessory-detection circuitry remain unresolved. A specific resistor arrangement or universal passive-adapter compatibility is not established.

A whole-package signature scan found no recognizable RIFF/WAV, Ogg, FLAC, ID3-tagged MP3, AMR or MIDI headers. Text/code-reference searches found no obvious beep, buzzer, melody, playback or game-sound references. Stethoscope recordings are measurement data, distinct from embedded prerecorded clips.

**No embedded music or Easter-egg sound effects were identified.** Headerless sample data, less recognizable encodings and synthesized tones are not excluded by this scan. The auxiliary payload remains incompletely characterized, so this is a bounded negative finding rather than proof that every byte is non-audio.

## 14. Remaining work

1. Capture a controlled US user before and after ECG authorization, preserving target relationships while removing personal data.
2. Establish how eligibility and authorization correspond to effective WPP target/tag records.
3. Establish any BeamO-specific effect of Eyes-Closed Mode (49), the exact tutorial/sharing workflows (57/83/84/85), and the activation/execution paths for StethoMe/eMurmur medical features (133/134).
4. Establish whether a separate Afib permission exists or whether availability follows ECG algorithm selection and other policy inputs.
5. Determine whether tag 12 affects analysis execution in addition to its observed display behavior.
6. Repeat firmware analysis against another version before generalizing the accepted-tag list or profile rules.
7. Verify the hidden-menu entry procedure on hardware, including the actual POWER ON path, button-event delivery and startup timing.
8. Determine whether another release retains a complete dinosaur-game renderer and establish its sprite colors and layer composition if present.
9. Identify the remaining instructional composites and the T21 animation's exact user-visible role.

This document describes interoperability research. It does not establish medical validity, regulatory authorization, or clinical suitability of a function enabled by a configuration change. Withings and BeamO are trademarks of their respective owners; this study is independent and unaffiliated.


## DBLIB record catalogue

IDs are decimal DBLIB record IDs, with hexadecimal equivalents. They are separate from WPP command/TLV identifiers and are not physical memory offsets. Access sizes are requested read/write lengths: they can describe buffers, individual list elements, historical formats or complete structures. They are not universal dump lengths. “Established” identifies a supported purpose or subsystem, not complete decoding of every field; “Partial” and “Unresolved” retain the stated limits.

Constant-ID accesses to verified database helpers underpin the firmware catalogue. Computed IDs, indirect callbacks and variable lists can escape that enumeration. A firmware reference does not establish that a record is populated or exported on every unit. The catalogue remains incomplete.

Firmware scope: **SCT02 781**. This catalogue covers **74 record IDs**. Four entries additionally rely on the existing sanitized diagnostic export inventory. Machine-readable companions: [JSON](examples/beamo-dblib-records.json), [CSV](examples/beamo-dblib-records.csv).

### Certificate record 299


Record **299 (`0x012B`)** is a client-certificate container. The BeamO and BS2 handlers read 514 bytes, interpret the first two bytes as a native little-endian certificate length, and pass the certificate bytes beginning at offset 2 to TLS.

| Record offset | Size | Meaning |
|---|---|---|
| `0x000` | 2 bytes | Certificate length, little-endian unsigned 16-bit |
| `0x002` | Up to 512 bytes | DER-encoded X.509 certificate |
| After the declared DER length | Remaining container capacity | Outside the certificate; not interpreted here |

A locally decoded **BeamO** record yielded a **268-byte X.509 v3 certificate** with the following fields. Device-identifying values and cryptographic contents are omitted. These exact certificate dates and length are observations from that unit, not universal values for every BeamO or BS2.

| Certificate field | Observed value / interpretation |
|---|---|
| Serial number | 16-byte value; redacted |
| Issuer | `CN=SCT02` |
| Subject | `CN=<DEVICE_MAC_REDACTED>` |
| Valid from | November 4, 2025, 00:00:00 UTC |
| Valid until | June 27, 2122, 23:59:59 UTC |
| Public-key algorithm | Ed25519; public-key bytes omitted |
| Certificate signature algorithm | Ed25519; signature bytes omitted |
| Basic constraints | Critical, `CA:FALSE` |
| Key usage | Digital Signature, Non Repudiation, Key Encipherment, as displayed by OpenSSL |

This is an **endpoint device-identity certificate**, with the device MAC in its subject. `CA:FALSE` distinguishes it from a certificate-authority certificate. The firmware's `ptls_init_ed25519_client_certificate_dynamic` path loads record 299 as its TLS client certificate and record **300 (`0x012C`)** as signing material. This supports its role in authenticating the device when acting as a TLS client. The certificate itself contains a public key, not a private key.

The issuer name identifies the claimed issuing authority; matching `CN=SCT02` text alone does not verify the signature or establish a trust chain to the embedded SCT02 CA. That requires cryptographic verification with the appropriate issuer certificate. Likewise, OpenSSL's displayed Key Encipherment usage bit does not turn Ed25519 into an encryption algorithm.

This device certificate is distinct from account-specific BLE TLS access credentials and the firmware-approval verification key. No explicit region or feature-permission field appears in the supplied decoded certificate. No inference about server-side region-selection policy is made here.

### Feature table 315

Record **315 (`0x013B`)** stores per-profile feature-tag configuration. The firmware loads it into a RAM cache and persists changes through DBLIB; RAM residency and reboot persistence are compatible. It is distinct from an ordered screen list. The reviewed BeamO accesses use **324 bytes**: read `0x080322CA`, replacement `0x08032380`.

### Classification region 287

Record **287 (`0x011F`)** is a one-byte classification-region setting. The firmware compares its stored value with session configuration and can replace it. Device-side persistence does not make it independent of subsequently supplied configuration. Numeric country/region mappings are not assigned here.

### Record table

| Decimal | Hex | Access sizes, bytes | Purpose | Confidence | Example reference |
|---:|---|---|---|---|---|
| 1 | `0x0001` | 18 | Device MAC identity | Established | `0x0801B986` |
| 2 | `0x0002` | 64 | Web-service target / hostname buffer | Established | `0x08045F2E` |
| 3 | `0x0003` | 17 | Native device/server-session secret; 17-byte buffer permits 16 characters plus NUL | Established | `0x0806FDCC` |
| 4 | `0x0004` | 12 | Time configuration/constants | Established | `0x0803D2A2` |
| 5 | `0x0005` | 544 | User/profile table | Established | `0x08013F72` |
| 6 | `0x0006` | 288 | User/measurement identifier and attribute table; complete layout unresolved | Partial | `0x08012222` |
| 7 | `0x0007` | 6 | Locale / language preference | Established | `0x080350B2` |
| 9 | `0x0009` | 108 | Stored Wi-Fi configuration / SSID structure | Established | `0x08010A04` |
| 10 | `0x000A` | 16 | Static IPv4 configuration | Established | `0x08044224` |
| 11 | `0x000B` | 4 | Manufacturing identifier; user confirms INFO factory-icon value | Established | `0x0801B9AE` |
| 14 | `0x000E` | 36 | Last-connection state | Established | `0x0804A43A` |
| 15 | `0x000F` | 4 | Clock drift / time-delta correction | Established | `0x0803D1B4` |
| 16 | `0x0010` | 148 | Connection-extras configuration | Partial | `0x0802AFF6` |
| 19 | `0x0013` | Unresolved | Debug/trace or update-cleanup record; exact present-build role unresolved | Partial | `0x08010944` |
| 22 | `0x0016` | 4 | Wi-Fi regulatory country; distinct from classification region | Established | `0x0804365E` |
| 24 | `0x0018` | 80 | Stored WPA-key material/configuration | Established | `0x08043EAE` |
| 25 | `0x0019` | 8 | Battery state | Established | `0x08021472` |
| 27 | `0x001B` | 4 | Wi-Fi connection delay | Established | `0x08046078` |
| 28 | `0x001C` | 22 | Bluetooth connection configuration | Partial | `0x080273F6` |
| 35 | `0x0023` | 4 | BeamO persistent operating mode; enum unresolved | Partial | `0x08011210` |
| 39 | `0x0027` | 8 | RTC backup-register snapshot (diagnostic export evidence) | Established | [Diagnostic inventory](BEAMO_DATABASE_INVENTORY.md) |
| 45 | `0x002D` | 120 | Connection/device configuration block | Partial | `0x080272CC` |
| 49 | `0x0031` | 84 | Wake-up alarm-manager serialized state (diagnostic export evidence) | Established | [Diagnostic inventory](BEAMO_DATABASE_INVENTORY.md) |
| 51 | `0x0033` | 4 | Remembered selected user/profile ID | Established | `0x0806198A` |
| 55 | `0x0037` | 4 | Wake count before installation | Established | `0x08012FF0` |
| 56 | `0x0038` | 192 | LPC trend/log history; acronym not expanded | Established | `0x08011B6A` |
| 57 | `0x0039` | 4 | Connectivity mode | Established | `0x08010A14` |
| 68 | `0x0044` | 4 | Temperature-unit preference | Established | `0x08046554` |
| 71 | `0x0047` | 64 | 32-element uint16 accumulated counter table; individual counters unresolved | Partial | `0x08010F5A` |
| 76 | `0x004C` | 4 | Factory firmware version (diagnostic export evidence) | Established | [Diagnostic inventory](BEAMO_DATABASE_INVENTORY.md) |
| 88 | `0x0058` | 1 | Remembered bootloader version | Established | `0x0801BA34` |
| 89 | `0x0059` | 160 | Finger force-gauge factory calibration table | Established | `0x080153A6` |
| 91 | `0x005B` | 4 | Diagnostic/debug category mask | Established | `0x08030292` |
| 92 | `0x005C` | 16 | Thermometer room-temperature state | Established | `0x08012A04` |
| 102 | `0x0066` | 68 | Optical-sensor crosstalk calibration on BeamO; BS2 meaning unresolved | Model-dependent | `0x08015240` |
| 110 | `0x006E` | 260 | Versioned per-user measurement settings; layouts differ | Partial | `0x0804015C` |
| 118 | `0x0076` | 4 | 32 kHz quartz calibration/frequency | Established | `0x08019BE4` |
| 119 | `0x0077` | 364 | Reset-context history | Established | `0x08039254` |
| 121 | `0x0079` | 33 | Advertiser key | Established | `0x08020680` |
| 125 | `0x007D` | 2048 | PLS station-ID / timestamp table | Established | `0x0803758E` |
| 153 | `0x0099` | 8 | Auxiliary material in alternate device-secret transformation | Partial | `0x0803BC46` |
| 161 | `0x00A1` | 16 | 16-byte persistent Bluetooth random material; exact key role unresolved | Partial | `0x080726C6` |
| 162 | `0x00A2` | 1 | Factory/installation state flag | Established | `0x08032122` |
| 164 | `0x00A4` | 4 | Thermopile emissivity setting | Established | `0x0803E30A` |
| 167 | `0x00A7` | 20 | Event state/list, including user-deletion handling | Partial | `0x080474F6` |
| 168 | `0x00A8` | 4 | Charging target / hysteresis parameters | Established | `0x08021612` |
| 181 | `0x00B5` | 8 | Battery calibration | Established | `0x08021270` |
| 206 | `0x00CE` | 380 | Bluetooth SMP bonding storage | Established | `0x08027224` |
| 207 | `0x00CF` | 320 | Account-association/KL slots; eight 40-byte entries | Established | `0x08020618` |
| 227 | `0x00E3` | 22 | Hardware part identifier | Established | `0x0803B58E` |
| 235 | `0x00EB` | 2 | Log display/store level configuration | Established | `0x08034B2E` |
| 237 | `0x00ED` | 4 | WFTL format/version state | Established | `0x0804231E` |
| 246 | `0x00F6` | 12 | Firmware revision / post-update state | Established | `0x0801BA7A` |
| 255 | `0x00FF` | 4 | Connection-manager restore state/sentinel (diagnostic export evidence) | Partial | [Diagnostic inventory](BEAMO_DATABASE_INVENTORY.md) |
| 258 | `0x0102` | 72 | WFTL persistent state | Established | `0x080422E8` |
| 259 | `0x0103` | 4 | Vasistas format/version state | Established | `0x080403D4` |
| 262 | `0x0106` | 12 | Raw-recording storage format/geometry | Established | `0x0803858C` |
| 278 | `0x0116` | 16 | Stored signal/measurement storage-management structure | Partial | `0x080192B2` |
| 287 | `0x011F` | 1 | Classification region; one-byte session-driven persistent setting | Established | `0x08012DD8` |
| 289 | `0x0121` | 6 | Saved Bluetooth random static address | Established | `0x080299B0` |
| 290 | `0x0122` | 1 | Remembered peer operating-system identification | Established | `0x080255FA` |
| 299 | `0x012B` | 514 | Client-certificate storage structure; 514-byte request is a container, not necessarily DER length | Established | `0x0802E638` |
| 300 | `0x012C` | 64 | 64-byte device-proof/client signing material | Established | `0x0802E6A2` |
| 307 | `0x0133` | 4 | Power/boot state used around charger/button handling; exact enum unresolved | Partial | `0x0801BB3E` |
| 315 | `0x013B` | 324 | Per-profile feature-tag configuration table, cached in RAM and persisted through DBLIB | Established | `0x080322CA` |
| 321 | `0x0141` | 80 | Bootstrap/redirect configuration | Established | `0x08037212` |
| 322 | `0x0142` | 282 | Structured record accessed by generic loader; complete purpose unresolved | Unresolved | `0x080772BA` |
| 336 | `0x0150` | 1 | Installation/setup state | Established | `0x08033C5C` |
| 338 | `0x0152` | 20 | Firmware-update statistics/state, NOT WPP command 0x0152 | Established | `0x0803EBDE` |
| 359 | `0x0167` | Unresolved | Update-cleanup marker; zero-length accesses observed | Partial | `0x08010958` |
| 379 | `0x017B` | 8 | Stethoscope volume state | Established | `0x0801683E` |
| 388 | `0x0184` | 8 | Thermopile ambient-temperature calibration | Established | `0x0803E38E` |
| 389 | `0x0185` | 4 | Thermopile sensitivity calibration | Established | `0x0803E348` |
| 406 | `0x0196` | 24 | Force-gauge temperature compensation/calibration | Established | `0x080316DC` |

DBLIB record **338 (`0x0152`)** describes update statistics/state. The same numeric value as WPP custom-screen command `0x0152` does not connect their functions. Database caches, logical bank selection and physical backing are separate concepts.

Generated diagnostic records are documented separately in the [diagnostic database inventory](BEAMO_DATABASE_INVENTORY.md#generated-diagnostic-section). A generated export entry is not automatically a stored DBLIB record or an additional physical bank.

## Local USB-C serial debug interface

An interactive debug shell has now been confirmed on BeamO using the external USB-C breakout arrangement documented in [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md). The working setup uses 3.3 V TTL UART, adapter TXD to D+, adapter RXD to D−, common ground, and a 10 kΩ pull-up from verified 3.3 V to SBU1; VBUS is left unconnected. Terminal settings are 1,000,000 baud, 8N1, flow control off.

The detailed pad-to-contact continuity measurements in that guide apply to the BS2 daughterboard. BeamO's corresponding internal routing and exact accessory-detection conditions have not been independently mapped. This confirms a local serial shell, not an interactive shell over WPP. No persistent secrets or credential extraction procedures are published.
