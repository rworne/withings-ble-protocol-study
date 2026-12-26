# BeamO: protocol, provisioning and firmware

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

**Updated:** 2026-12-12
**Scope:** Factory-reset setup, BLE security, device authentication, regional and per-profile provisioning, measurement activation and firmware structure.
**Companion:** [WPP command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md).

This document follows BeamO from BLE connection through identification, authentication, configuration delivery, profile feature settings, and completion. It compares a confirmed US unit with a confirmed EU unit. It describes observed behavior, not an official specification or a universal setup sequence.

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
- [Factory-reset pairing](#9-factory-reset-pairing-observed-sequence)
- [Bluetooth security and BS2 comparison](#10-bluetooth-security-and-body-scan-2-comparison)
  - [Embedded WPPS / TLS 1.3 capability (firmware 781)](#101-embedded-wpps--tls-13-capability-firmware-781)
- [Main processor and hardware security capabilities](#main-processor-and-hardware-security-capabilities)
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

The companion reference documents the separately verified SHA-1 existing-association proof (`SHA1(challenge[16] || MAC_ASCII[17] || KL_ASCII[32])`). In firmware 781 (`0x08044660`), the device checks the host proof using the **device's** MAC, while computing the reciprocal device proof using the **host's** MAC from TLV `0x0122`. Before `0x0128` succeeds, the dispatcher (`0x080451ec`) permits only `0x0101`, `0x0128`, and `0x0155` (MTU exchange); other commands return `-5` (`0xFFFFFFFB`). That mechanism must not be confused with the `0x09B2` negotiation or the firmware's native server-session authentication.

The decoded identity includes the name, MAC address, manufacturing ID, bootloader and firmware values. Both regional units use the same initial command/TLV structure and field lengths. Their addresses and authentication material differ, as expected for distinct devices. A two-byte battery/status response also differs; that difference is not established as regional.

**No decoded initial-handshake field explicitly labels these units US or EU.** Opaque authentication fields have not been exhaustively assigned meanings.

### 3.2 Negotiation: `0x09B2` and `0x09C1`

| Command / direction | TLV | Observed value size and structure |
|---|---|---|
| `0x09B2`, app → device | `0x09C2` | 33 bytes: `20` followed by 32 bytes |
| `0x09B2`, device → app | `0x09C3` | 70 bytes: length-prefixed host challenge (33B), length-prefixed device randomness (33B), and trailing BE32 `0x00000807` (2055, Ed25519 signature-scheme identifier) |
| `0x09B2`, device → app | `0x09C4` | 65 bytes total when unfragmented (length-prefixed 64-byte Ed25519 signature); firmware 781 (`0x080472a4`) can split the 64-byte signature across multiple `0x09C4` TLVs if remaining packet space is smaller |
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

Credential installation command `0x0134` contains TLV `0x0135` (37 bytes: account ID and length-prefixed association key/KL) and TLV `0x0136` (33 bytes: length-prefixed advertiser key). In firmware 781 (`0x08020654`), `0x0135` updates an 8-slot association table (copying a 1-byte length plus up to 32 bytes for the secret), while `0x0136` updates a single advertiser-key entry. Account identity, user identity and device identity are distinct. No credential values are reproduced here.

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

### 3.5 Feature configuration: `0x09C3`

| TLV | Value format | Interpretation |
|---|---|---|
| `0x0145` | `target_id:BE32` | Selects the target profile/group for following tag records |
| `0x09D5` | `start_time:BE32`, `end_time:BE32`, `tag_id:BE16`, `status:BE16` | Feature record: start/end timestamps (`0` when unset), tag ID, and status (bit `0` / mask `0x0001` = active) |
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
| **15 / `0x000F`** | **SpO2 Medical**; SpO₂ activation fallback | Used when legacy tag 3 is missing |
| **81 / `0x0051`** | **Body Temperature**; temperature activation | Associated with the temperature activation tutorial |
| **82 / `0x0052`** | **Heart Respiratory Sounds**; stethoscope recording | Associated with the sound-recording activation tutorial |
| **12 / `0x000C`** | **ECG Requires Review**; ECG/PTT metadata + display gate | Records normally and stamps metadata attribute `9` (vs `0`) into the saved ECG/PTT record header while suppressing on-device result rendering. **Not ECG authorization**; does not block acquisition or analysis |
| **3 / `0x0003`** | **SpO2 Non-Medical**; legacy activation check | Takes precedence over tag 15 when present |
| **4 / `0x0004`** | **ECG SW1**; legacy ECG activation/algorithm fallback | Checked by some routines; not in firmware 691/771/781's accepted-tag table |
| **49 / `0x0031`** | **Eyes-Closed Mode** | Hides numerical body measurements on scale displays; accepted by the BeamO firmware filter with **0 callers** querying it in firmware 781 (no `eyes` strings in 691/771/781) |
| **57 / `0x0039`** | **How to Use** | Outside the 691/771/781 per-profile allow-list; 0 firmware callers (app/backend-only) |
| **83 / `0x0053`** | **Share Healthcare Professional** | Healthcare-professional sharing feature; outside allow-list, 0 firmware callers |
| **84 / `0x0054`** | **Share Family** | Family-sharing feature; outside allow-list, 0 firmware callers |
| **85 / `0x0055`** | **Share Device** | Device-sharing feature; outside allow-list, 0 firmware callers |
| **133 / `0x0085`** | **StethoMe medical** | Partner cloud lung-sound analysis (`StethoMe AI 3.3.0.1`, Class IIa EU / Wellness USA, UDI `(01)5903839024276`); outside allow-list, 0 `stethome` strings in 691/771/781 |
| **134 / `0x0086`** | **eMurmur medical** | Partner cloud heart-sound analysis (`eMurmur Heart AI 2.2.1.1`, UDI `(01)9120087560059(10)2.2.1.1`); outside allow-list, 0 `emurmur` strings in 691/771/781 |

The app's feature namespace includes tutorial, sharing and medical-analysis capabilities as well as hardware measurement activation. This explains why `body.ind.ft` must not be treated as a list of switches that all execute inside BeamO firmware.

In firmware **781**, all **15 direct callers** of the tag getter query only tags **`3`, `4`, `12`, `15`, `27`, and `80`** (plus `81`/`82` in the activation table). **Zero callers** query `49`, `57`, `83`, `84`, `85`, `132`, `133`, or `134`, and `stethome`, `emurmur`, and `eyes` strings do not appear in **691**, **771**, or **781**. IDs `57`, `83`, `84`, `85`, `133`, and `134` remain outside the per-profile allow-list in all three builds, so any effect they have must execute in the companion app or backend rather than BeamO's main MCU firmware.

Tag 12's name, **ECG Requires Review**, is a state/restriction label rather than a per-user ECG authorization switch. Its helper reads tag `12` (`0x0C`) for the current user and returns **`9` if bit 0 is set, else `0`**. Its **five** callers in firmware `781` split cleanly into two roles:

- **Measurement record tagging (no analysis block):** ECG and PTT recording paths store `9` or `0` into the saved measurement record header without blocking or altering acquisition/analysis.
- **On-device display suppression:** UI initialization inverts that return value into a display flag, and result rendering is skipped unless tag `12` is clear and the ECG algorithm tag is `27`.

This matches the owner-reported **US activation workflow**: during the Withings app tutorial on a US unit (`tag 12 = 1`), BeamO records an ECG and leaves the on-device result screen blank; after roughly 24–48 hours of review, approval unlocks normal ECG display. EU/ROW units have ECG unlocked from the start (`mcr: 0`, no `tag 12` in the EU `body.ind.ft`). A controlled before/after BLE capture has not yet been taken to record the exact packet-level delta.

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

Lookup matches the selected user ID exactly. It **does not automatically fall back to target 0** when a named user's tag is absent. With no selected user, the current-user getter returns 0, causing the guest slot to be used.

The BLE parser assembles settings in a working buffer and applies them on the empty `0x0100` marker. A target declaration selects and clears that target's working slot before its feature records are added. This is not simply an append-only list of independent global flags.

The accepted per-profile IDs are **identical across firmware `691`, `771`, and `781`**:

```text
80, 12, 3, 15, 81, 82, 27, 49
```

Both the inspected BLE and direct-server feature insertion paths use this filter. Its rejection of IDs `57`, `83`, `84`, `85`, `132`, `133`, and `134` demonstrates why an acknowledged write must not be taken as proof of an enabled on-device function. **No separate Afib feature tag or permission exists** in firmware `691`, `771`, or `781`: every `AFib`/`AFIB` string is a display or diagnostic label only, so AFib availability follows ECG algorithm selection (`27` / `80` / legacy `4`) and upstream policy. Other processors, earlier/later firmware versions, or application-level uses remain possible.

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

Language command `0x011A` carries TLV `0x0121`, observed as `02 65 6E` (length 2, `en`). In firmware 781 (`0x08035068`), matching compares the first two bytes against the supported locale list: `en_EN`, `fr_FR`, `de_DE`, `es_ES`, and `it_IT` (**110 strings per language**, **550** total; see the [localized strings table](BEAMO_LOCALIZED_STRINGS.md)).

The EU unit receives Wi-Fi country `US` while its JSON contains `mcr: 0`. These are demonstrably different settings. Neither English language nor a US Wi-Fi country establishes US medical-feature eligibility.

**Unresolved:** the server's actual regional-selection rule. It could use a device identity/manufacturing record or additional policy inputs. Neither a matching manufacturing ID nor the absence of a readable region field proves which lookup is used. The native firmware request builder is not proof that the companion application constructs its BLE-assisted request identically.

## 8. Evidence summary

Static analysis supports the behavior described in this report. Packet captures establish the messages exchanged, while device tests establish the observed effects. Conclusions apply to the revisions listed here.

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
| TLS account context and certificate | Not used in this capture; however, firmware 781 **does** ship the full WPPS/TLS 1.3 stack (Ed25519, ChaCha20-Poly1305, `0x09BF` `account:` preamble, characteristic `00000005-...`), conditionally registered when a client TLS certificate is provisioned (`0x0802a1ec` / `0x0806fe96`) | Account-context preamble and certificate-authenticated TLS |
| Device proof | `0x09B2`, same field lengths and completion structure; in firmware 781, `0x09B2` and the TLS 1.3 client `CertificateVerify` callback (`0x08075424`) load the same Ed25519 keypair and use scheme `0x0807` (2055) | Separate proof, beyond TLS certificate acceptance |
| Association installation | `0x0134`, KL and advertiser key | Same command/field family |
| Session configuration | Chunked `0x010D` JSON | Same command/field family |
| Effective features | Targeted `0x09C3` feature records | Same general record family; device-specific consumers |
| User menus | Measurement activation and selected-profile checks documented here | Additional structured per-profile screen-list protocol |

### 10.1 Embedded WPPS / TLS 1.3 capability (firmware 781)

Although the analyzed BeamO pairing captures exchanged WPP directly over BLE without a TLS wrapper, static analysis of firmware 781 confirms that BeamO **ships a complete embedded WPPS (WPP Secure / TLS 1.3 over BLE) stack** based on `picotls`, sharing the same general architecture documented for Body Scan 2.

- **Conditional GATT registration (`0x0802a1ec`, `0x0806fe96`)**: At BLE service setup, firmware 781 checks whether a client TLS certificate is provisioned.
  - When absent, only the direct `WPP v3` RX/TX characteristic is registered.
  - When present, it registers `WPP v3` (`00000004-0000-5749-5448-494E47530000`), **`WPPS`** (`00000005-0000-5749-5448-494E47530000`), `Bonding` (`00000006-...`), `Semaphore` (`00000007-...`), and `Service Data` (`00000008-...`).
- **WPPS state machine (`0x0802d758`)**:
  - **State `0` (init / SNI preamble)**: Skips the 5-byte prefix of the first plaintext write and parses a version-`1` WPP frame for command **`0x09BF`** (`0x08060b84`), containing:
    - Mode TLV **`0x0961`** (`u8`): accepts **`1`** or **`2`**.
    - Context string TLV **`0x0207`** (1-byte length-prefixed string, max 63 chars): mode `1` requires an `"account:"` prefix before a base-10 account ID; mode `2` parses the base-10 account ID directly with no prefix.
    - If the first write is shorter than 6 bytes or fails `0x09BF` validation, firmware 781 does **not** abort—it falls back to a default SNI and continues into `ClientHello`.
  - **State `1` (TLS 1.3 handshake)**: BeamO acts as the **TLS client** (`[WPPS] Handshake started`, `[WPPS] Unable to send Client Hello`, `[WPPS] Handshake success` / `WPPS_HANDSHAKE_SUCCESS_EVT`), using `CHACHA20_POLY1305` and dynamic Ed25519 client-certificate initialization (`ptls_init_ed25519_client_certificate_dynamic`).
  - **State `2` (established)**: Decrypts TLS application records and dispatches embedded version-`1` WPP frames. On `close_notify` or a TLS alert/error, it tears down the session (`WPPS_SESSION_CLOSED_EVT`).
- **Client certificate and key reuse (`0x08075484`, `0x08075424`)**:
  - Loads the provisioned client DER certificate (2-byte length prefix, up to 512 bytes) and 64-byte Ed25519 keypair (internal storage identifiers omitted).
  - The TLS 1.3 client `CertificateVerify` callback (`0x08075424`) accepts only signature scheme **`0x0807`** (decimal `2055`, Ed25519).
  - In firmware 781, `0x09B2` device-proof signing (`0x080473d8` / `0x080472a4`) loads the **same** provisioned Ed25519 keypair and scheme `0x0807`.
- **Server certificate verification (`0x0802e578`)**: Selects either a redirect CA (when configured) or the built-in origin CA (`[verify_cert] redir CA` / `[verify_cert] origin CA`) to verify the peer's certificate.
- **Scope caveat**: The presence of WPPS code establishes **firmware capability**, not that the analyzed captures negotiated TLS or that retail units necessarily ship with a provisioned TLS client certificate.

## 11. Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

The supplied version-781 package is 1,326,820 bytes. The firmware filename may be represented publicly as `sct02_781_[REDACTED].bin`; its distribution suffix is deliberately omitted.

### Main processor and hardware security capabilities

The reported mainboard marking is a high-confidence match for **STM32WB55VGQ6**. Hardware sources are the [XNASCT02 filing index](https://fccid.io/XNASCT02) and [internal-photo exhibit 7431301](https://fccid.io/XNASCT02/Internal-Photos/STC-Internal-photo-s01-7431301), hosted by an FCC-exhibit mirror. The firmware's WB register map and wireless-stack/FUS startup evidence corroborate the family. The exact ordering code remains qualified by the marking's legibility.

This MCU has a **Cortex-M4 application core** rated up to **64 MHz**, a **Cortex-M0+ wireless core** rated up to **32 MHz**, **1 MiB internal flash**, **256 KiB SRAM**, and a **UFBGA129** package. These are chip capacities shared with system/wireless software, not free application memory or measured operating clocks. BPM Vision uses the same WB55VG device variant in a different package. [ST WB55VG specifications and ordering table](https://www.st.com/en/microcontrollers-microprocessors/stm32wb55vg.html).

WB55 provides hardware cryptography, memory protections and FUS customer-key storage with protected AES key loading. It does **not** provide TrustZone on its Cortex-M4 core. Authenticated serial access, encrypted updates and protected boot are feasible in principle without changing the MCU, but this does not establish Withings' use of the protected key store or a successful field migration. [ST FUS documentation](https://wiki.st.com/stm32mcu/wiki/Connectivity:STM32WB_FUS). See the [hardening addendum](SECURITY_DESIGN.md#existing-hardware-and-firmware-update-feasibility).

### Cellular hardware variant

The BeamO platform also has a cellular-equipped variant. The [XNASCT02 filing](https://fccid.io/XNASCT02) lists a separate cellular schematic and its grant references certified transmitter **2AAGMGM02SA**. This is hardware evidence for a cellular configuration; it does not establish that every retail BeamO includes the modem. The main-MCU security assessment above does not characterize the modem's separate firmware or security configuration.

### Container directory

Each descriptor is little-endian:

```text
type:u16 | value_length:u16 | offset:u32 | length:u32 | crc32:u32 | version:u32
```

| Type | Length | Descriptor version | CRC32 | Identification |
|---|---|---|---|---|
| 1 | `0x0BDD80` | 781 | `B0A2B501` | Main application |
| 4 | `0x008000` | 4 | `0E3F818D` | Bootloader |
| 12 | `0x01345C` | `18022658` (`0x01130102`) | `0EF63C8B` | Unidentified auxiliary payload |
| 13 | `0x06AC94` | 0 | `2ABEEC19` | Broadcom/Cypress Wi-Fi firmware |
| 15 | 7 bytes, plus one padding byte | 0 | `8A766968` | `SCT02` family marker |

CRC32 values match the declared component bytes for types 1, 4, 12 and 13. Type 15's CRC matches its eight-byte padded extent. These checks validate package structure and accidental-error detection; CRC32 is not a cryptographic signature.

### Verified flash-bank packages and revision comparison

| Bank | Application revision | Package bytes | Header bytes | Component types |
|---|---:|---:|---:|---|
| 0 | 781 | 1,326,820 | 108 | 1, 4, 12, 13, 15 |
| 1 | 691 | 1,291,680 | 88 | 1, 4, 12, 13 |

Both packages matched between reads and passed the header and every component CRC check. The 781 package was also **byte-for-byte identical to the corresponding downloaded file**. The extracted 691 package retains its native container through the aligned end of its last component; unused bank padding is excluded. No independent downloaded 691 copy was available for the same comparison.

The 691 directory uses the same format as 781, with four entries instead of five. Its 80-byte descriptor area and trailing CRC produce an 88-byte header. The directory CRC is `6AF8849A`.

| Type | Length | Descriptor version | CRC32 |
|---|---|---|---|
| 1 | `0x0B5458` | 691 | `64FF91C4` |
| 4 | `0x008000` | 4 | `0E3F818D` |
| 13 | `0x06AC94` | 0 | `2ABEEC19` |

Between these packages, the application grows from **742,488 to 777,600 bytes**. The bootloader, type-12 auxiliary payload and type-13 Wi-Fi image are **byte-for-byte unchanged**. Revision 781 additionally carries the type-15 family marker. Type 12 remains unidentified; this result does not establish unchanged graphics, which are also present within the application.

The complete reads differed by 62 bytes in writable database banks, while both firmware packages remained identical. A nonmatching whole-flash snapshot must therefore be distinguished from a nonmatching firmware package. Matching CRCs and retained older packages do not demonstrate installation approval, rollback acceptance or successful restoration.

**Bootloader (component 4, v4):** performs external-table and component CRC-32 checks (`[FWBLK]`), compares internal flash against both banks, and handles STM32WB55 wireless-coprocessor updates (`[WCO]`) via ST **FUS/SHCI** with FUS version checks. As on Body Scan 2 and BPM Vision, no public-key signature verification was identified in the traced boot-validation path. No DFU mode or unguarded alternate WPP firmware-transfer path was identified; see [alternate offline update paths and direct flash-manipulation risk](SECURITY_DESIGN.md#alternate-offline-update-paths-and-direct-flash-manipulation-risk).

### Shared Wi-Fi payload

Type 13 is **byte-for-byte identical** to the corresponding component in the inspected BS2 firmware 1831. The BS2 reference identifies that payload as Broadcom/Cypress **43430a1-family Wi-Fi firmware**, with an SDIO interface, version `7.45.96_TOB (test)`, build `gc019aadd`, and FWID `01-cb831533`.

This establishes a shared bundled Wi-Fi image, not identical main processors, identical boards, or a shared medical-feature region selector. Radio regulatory configuration must remain distinct from medical provisioning.

### Device-held information

The device uses locally held credentials for authentication. The protocol description covers the role of each exchange. Internal credential locations and lookup procedures are omitted.

### Device-proof signing path

The BeamO firmware now supplies evidence beyond the matching packet lengths (`0x080473d8` / `0x080472a4`):

1. It reads the host challenge from TLV `0x09C2` and generates 32 bytes of fresh randomness.
2. It assembles the host challenge followed by the 32-byte device randomness and signs the concatenated buffer with Ed25519 (scheme `0x0807` / decimal `2055`, using the same provisioned key slot referenced by the TLS 1.3 client `CertificateVerify` callback).
3. It returns TLV `0x09C3` (host challenge, device randomness, and BE32 `0x00000807`), one or more `0x09C4` TLVs carrying the 64-byte signature, and the empty `0x0100` completion marker.

### Update approval and transient RAM

```text
hash[64] | device_MAC[6] | current_update_challenge[32]
```

This is a firmware code-path finding for BeamO; a complete captured BeamO approval has not been independently verified against these inputs in this document. It must not be described as a signature directly over the whole firmware file.

### Graphics tables and glyph inventory

The catalog reconstructs **2,890 nonempty glyph entries**: 2,444 text-font entries in tables 0–15 and **446 symbol/image/animation-layer entries** in tables 16–24. Counts include repeated artwork at different sizes and separate layers; they are not counts of unique complete screens. Table numbers below are catalog indices, not WPP identifiers.

### Identifiable glyph families

Visual labels describe artwork, not proof that a feature is enabled or implemented. In particular, a shared-library symbol such as LTE-M does not establish that a particular BeamO unit has a cellular modem; see the separate [cellular hardware evidence](#cellular-hardware-variant).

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

| Composite | Glyph table | Native canvas | Layers | Palette |
|---|---|---|---|---|
| Large Withings heart | 22 | 90 × 86 | 60 | Shared RGB-to-RGB565 palette |
| Medium Withings heart | 23 | 41 × 39 | 60 | Same palette |
| Small Withings heart | 24 | 21 × 20 | 60 | Same palette |

![BeamO Withings heart composites in recovered colors](images/beamo/color-composites.png)

Ten additional fixed-color symbol uses were traced, including different colors for the same circle glyph in different contexts. Thus a glyph does not necessarily have one permanent color.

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

The [table inventory](images/beamo/glyph-tables.json) summarizes glyph families and dimensions.

### Hidden extra menu and T-Rex assets

Firmware 781 contains a hidden **Extra** submenu (localized Settings entry `str[0x60]` at `0x0809175b`) with **Credits**, **T-Rex**, and **Quit** entries (`"Extra 0"` is only the debug log string emitted when **Credits** is selected in `0x08066194`). Its T-Rex screen displays **Press to play**. The recovered artwork corresponds visually to the Chrome Dino/T-Rex runner family: scrolling ground, cactus obstacles, flying pterodactyls, a running/ducking dinosaur, score digits, a high-score label and restart artwork.

This identifies the intended game style, not the provenance of its source code. Embedded community ports exist, but no particular development-kit demo or third-party implementation has been matched to this firmware. The custom menu and input integration do not establish whether a complete game was intended to remain in this release.

#### Menu and renderer paths

The intro clears the screen with RGB565 `0xDEF6` and draws its text in black using table 9. It then selects table 20 and sets colors `0x9223`, `0xDEF6`, `0x0262` and `0x245F` consecutively. **No sprite-drawing calls occur between those color changes**, so the constants cannot reliably be assigned to individual dinosaurs, cacti or other layers.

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
| T19 / 36–58 | Device, hand and contact illustrations with separate detail components | Screen owners located (15 refs in 781); exact per-glyph pairings unresolved |
| T21 / 33–63 | **Thermometer screen** animated layered graphic (base/highlight shapes) | **Confirmed** — thermometer-screen animation, not part of the dinosaur game |

In firmware `781`, **T21** is used solely by the **thermometer-screen animation** (plus the diagnostic `screen_test` handler), not the dinosaur game. **T19** has **15** references across UI screens: `thermometer screen`, `setup screen`, `stethoscope location screen`, `stethoscope recording area screen`, `pulse transit time screen`, `calibration screen`, `ecg screen`, `oximeter screen`, and two pre-`setup` splash/status helpers (exact per-glyph pairings remain untraced).

**Across all three available BeamO releases (`691`, `771`, and `781`), T20 holds the same intro-only stub** (single descriptor reference and consecutive color setters with no sprite-drawing calls). Firmware `771` shares the same main-application size, 8-tag allow-list, and `AFIB`/`T-Rex`/`Extra 0` counts as `781`; no earlier EU release (such as `601`) is available to check whether a pre-`691` build retained a complete renderer. On hardware, the owner confirmed that pressing **Left** on the **Press to play** screen exits back to the menu.

![Candidate game sprite pairings](images/beamo/game-sprite-pairings.png)

**The brown sprite colors and pairings in this illustration are inferred.** The source masks are extracted artwork, but no game-specific palette has been established. In contrast, the Withings heart palette and compositing order above are directly traced.

#### Hidden-menu input sequence and access limits

The splash-screen handler accumulates three-bit button values using:

```text
state = (state OR (button_code AND 7)) << 3
```

Firmware 781 maps the five button IDs (`0x80`–`0x84`) in its `[HMI] %s %s` table (`0x0801272c`) as `0 = Central`, `1 = Left`, `2 = Right`, `3 = Up`, and `4 = Down`, and dynamically remaps the four directional GPIOs whenever screen orientation changes (`0x08012468`). Shifting **`Up, Up, Down, Down, Left, Right`** (`3, 3, 4, 4, 1, 2`) produces the checked magic value **`0x000DC850`** (`0o3344120`, decimal `903248`). In Settings, the gate compares that volatile state against `0x000DC850` and increments the menu item count by `+1` on a match, exposing the fifth entry **Extra**, which opens the submenu containing **Credits**, **T-Rex**, and **Quit**.

Statically traced requirements in firmware 781:

1. **Wakeup reason (`0x080112fc`)**: Must be **`3` (`POWER ON`)** for `0x0800fef8` to launch the splash screen (`0x08061934`). Other wakeup reasons (such as `HARD RESET` / `4`, `SOFT RESET` / `5`, `GPIO` / `1`, `RTC` / `2`) skip the splash screen.
2. **Boot mode (`0x08011228`)**: Must **not** be `3`, `4`, `5`, or `6` (`3 < mode - 3U`).
3. **Splash input window (`0x08061888` / `0x08061784`)**: Enter `Up, Up, Down, Down, Left, Right` **relative to the current screen orientation** before the splash counter progresses from `0x800` to `0x8000` (30 steps of `0x400` on a 40-tick timer). Both `down` (`0x10f`) and `double` (`0x112`) events shift bits into `state`, so rapid double-taps register as extra inputs. Rotation events (`0x1d2` with `param_3` 2 or 5) step the counter back by `0x400` and remap the directions without clearing `state`.
4. **Confirmation and menu entry**: If `state == 0x000DC850` when the counter hits `0x8000`, the splash flashes RGB565 `0x5359` (`#5269cd`), redraws the logo, and pauses 500 ms. Opening the Settings menu (`0x08065868`) in the same power cycle (via normal UI state `8`, top-level state `4`, or boot mode `-3` from holding `Central` through 7 long-hold reports) then appends the hidden **Extra** item.

**The physical button sequence above is code-derived, not a verified button-only activation procedure.** The owner tried it repeatedly on firmware 781 without exposing the menu, and startup includes a center-button release barrier before normal event forwarding.

Because the Settings gate checks only a **volatile RAM flag** initialized to zero when the splash screen starts, setting that state via the local debug interface (serial command and memory address omitted) and exiting the shell returns BeamO to normal operation so **Settings** → **Extra** → **T-Rex** can be opened directly. This unlock is **non-persistent** and clears on reboot or whenever the splash screen re-initializes.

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

#### On-device photos

The photos below show the unlocked menus and intro screen on hardware (connected via a USB-C breakout board):

![BeamO Settings menu showing the unlocked Extra entry](images/beamo/beamo_extra_menu.jpg)

Settings menu displaying **Information**, **Update**, **Quit**, and the unlocked **Extra** entry highlighted.

![BeamO Extra submenu showing Credits, T-Rex, and Quit](images/beamo/beamo_game_menu.jpg)

**Extra** submenu displaying **Credits**, **T-Rex** (highlighted), and **Quit**.

![BeamO T-Rex intro screen displaying Press to play](images/beamo/beamo_press_to_play.jpg)

T-Rex intro screen in landscape orientation displaying **Press to play** (black text over the light-blue RGB565 `0xDEF6` background).

#### Illustrative screen reconstructions

![Illustrative game reconstruction](images/beamo/illustrative-gameplay.gif)

**This animation is a reconstruction, not captured or emulated device gameplay.** It uses the corrected running and ducking T-Rex masks and the flying pterodactyl artwork. Movement, obstacle placement, scores, layer pairings, game colors and timing are illustrative. It does not demonstrate a functioning game in firmware 781.

## 12. Firmware updates and measurement records

### Update negotiation versus installation

The reset capture includes `0x09C1` and a length-prefixed 32-byte response field. It does not show a complete firmware-image installation. The presence of update negotiation during setup is not evidence that a newer firmware was downloaded or installed.

BeamO firmware offers inspected in this study include an image URL, version, hashes, a 64-byte signature field and SHA-512. A signed offer and the BLE proof exchange are different protocol objects. Matching commands and field lengths alone would not establish the BS2's exact firmware-approval message for BeamO; the BeamO firmware trace above provides separate code-path evidence. The firmware verifier and trusted-hash checks are mapped above; independent captured-signature verification and complete bootloader enforcement remain separate questions.

### Measurements and synchronization

BeamO's identified measurement families are ECG, SpO₂, temperature and digital stethoscope sounds. Feature eligibility, recording, analysis and presentation are separate stages. A recording can exist while its display or interpretation is restricted, notably under ECG Requires Review.

The wider study has recovered ECG and stethoscope recordings and documents pending-signal retrieval (`0x0147`) and acknowledgment/queue advancement (`0x0148`). Those operations are synchronization, not factory-reset setup prerequisites. See the [command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md) and the repository's existing ECG/stethoscope illustrations. This reference does not claim an exhaustive signal-container or measurement-algorithm specification.

Actual proprietary measurement and interpretation equations, private credentials and signing secrets are not published.

## 13. Audio support and embedded sounds

Firmware 781 contains stethoscope capture and sound-file handling, SAI digital-audio support, and a **TLV320AIC3104** audio-codec driver. Filter configuration includes left/right DAC processing. These support the device's audio functions but do not independently establish an embedded sound-effect player.

### Recording duration and quality changes, 691 to 781

Revision 691 already supports basic stethoscope recording. The normal recording workflow changes its target from **15 seconds in 691 to 20 seconds in 781**:

The matching one-third increase in the timer and capture request establishes a firmware change to the normal recording target, rather than a presentation-only change. Interrupted or failed recordings need not have that exact duration. The diagnostic shell's duration-error message also changes from 15 to 20, but its inspected parser checks a larger range in both versions; that message is not used to establish the normal target.

New 781 diagnostics refer to **poor-quality cardiac windows**, **noise/cleanliness scores**, and **breath audibility with a probability score**. These establish additional quality-reporting paths, not the complete medical interpretation algorithm or where every StethO analysis stage executes. StethO eligibility and its October 1, 2026 service rollout remain distinct from firmware delivery and basic sound recording. A complete function-by-function revision changelog is not established here.

### Codec routing and embedded sounds

A whole-package signature scan found no recognizable RIFF/WAV, Ogg, FLAC, ID3-tagged MP3, AMR or MIDI headers. Text/code-reference searches found no obvious beep, buzzer, melody, playback or game-sound references. Stethoscope recordings are measurement data, distinct from embedded prerecorded clips.

**No embedded music or Easter-egg sound effects were identified.** Headerless sample data, less recognizable encodings and synthesized tones are not excluded by this scan. The auxiliary payload remains incompletely characterized, so this is a bounded negative finding rather than proof that every byte is non-audio.

## 14. Remaining work

Resolved across firmware `691`, `771`, and `781`:

- **No separate Afib feature tag:** all `AFib`/`AFIB` strings are display/diagnostic labels only; availability follows ECG algorithm selection and upstream policy.
- **Tag 12 analysis vs. display behavior:** tags saved ECG/PTT record headers (`9` vs `0`) without blocking acquisition or analysis, while suppressing on-device result rendering.
- **Cross-version allow-list:** `691`, `771`, and `781` share the identical 8-tag allow-list (`80, 12, 3, 15, 81, 82, 27, 49`).
- **Tags 49, 57/83/84/85, 133/134 (on-device scope):** zero callers query them in `781`, and zero `stethome`/`emurmur`/`eyes` strings appear in `691`, `771`, or `781`. Tag `49` (Eyes-Closed Mode) is a scale-display feature with no BeamO consumer; tags `133` (**StethoMe AI 3.3.0.1**) and `134` (**eMurmur Heart AI 2.2.1.1**) run off-device on partner cloud servers.
- **Dinosaur-game renderer (`691`/`771`/`781`):** all three contain the same intro-only `T20` stub.
- **`T21` role:** confirmed as the `thermometer screen` animation.

Still open:

1. Capture a controlled US user before and after the tutorial ECG review/unlock (24–48 h blank-display window reported on US units; EU/ROW unlocked from start), preserving target relationships while removing personal data.
2. Establish the upstream server/app rule mapping eligibility and authorization to effective WPP target/tag records (beyond what `body.ind.ft` delivers).
3. Establish the exact server-side activation/tutorial workflows for sharing/help tags (`57`/`83`/`84`/`85`) and the exact role of unknown tag `132` (`0x84`).
4. Confirm physical-hardware reproduction of the **button-only** hidden-menu entry procedure (`POWER ON` path, button-event delivery, and startup timing). The volatile debug unlock (`781`) and pressing **Left** on **Press to play** to exit are confirmed on hardware.
5. Inspect an earlier EU release (such as `601`, if obtained) to determine whether any pre-`691` build retained a complete dinosaur-game renderer, sprite colors, and layer composition.
6. Trace exact per-glyph composite pairings across the 15 located `T19` UI screen references in firmware `781`.

This document describes interoperability research. It does not establish medical validity, regulatory authorization, or clinical suitability of a function enabled by a configuration change. Withings and BeamO are trademarks of their respective owners; this study is independent and unaffiliated.

## Device-held information

The device uses locally held credentials for authentication. The protocol description covers the role of each exchange. Internal credential locations and lookup procedures are omitted.

## Local USB-C serial debug interface

An interactive debug shell has now been confirmed on BeamO using the external USB-C breakout arrangement documented in [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md). The working setup uses 3.3 V TTL UART, adapter TXD to D+, adapter RXD to D−, common ground, and a 10 kΩ pull-up from verified 3.3 V to SBU1; VBUS is left unconnected. Terminal settings are 1,000,000 baud, 8N1, flow control off.
