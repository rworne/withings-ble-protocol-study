# Body Smart: protocol, provisioning and firmware

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

**Updated:** 2026-12-04

**Scope:** WBS13 firmware 1311, representative BLE setup exchanges, retained feature profiles, ordered screens, local body-composition processing, update paths, security objects and color display assets.

**Companions:** [WPP reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md), [Body Scan 2](BODY_SCAN_2.md), [BeamO](BEAMO.md), [BPM Vision](BPM_VISION.md), [Sleep](SLEEP.md).

This is an independent interoperability reference, not an official specification. Captured setup behavior, firmware-supported code, retained configuration, medical eligibility and visible product capabilities are distinct claims. Shared code or an asset does not establish an enabled measurement on Body Smart.

## Contents

- [1. Scope and evidence](#1-scope-and-evidence)

- [3. BLE transport and setup sequence](#3-ble-transport-and-setup-sequence)
- [4. Authentication and security objects](#4-authentication-and-security-objects)
- [5. Feature configuration and retained profiles](#5-feature-configuration-and-retained-profiles)
- [6. Ordered screens and custom content](#6-ordered-screens-and-custom-content)
- [7. Measurement and body-composition paths](#7-measurement-and-body-composition-paths)
- [8. Service configuration and region](#8-service-configuration-and-region)
- [9. Firmware updates and recovery](#9-firmware-updates-and-recovery)
- [10. Color display, glyphs and composites](#10-color-display-glyphs-and-composites)
- [11. Diagnostics and console](#11-diagnostics-and-console)

- [13. Remaining questions](#13-remaining-questions)

## 1. Scope and evidence

| Evidence | Meaning |
|---|---|
| Captured | Present in the supplied Body Smart BLE exchanges |
| Firmware-established | Identified executable path, descriptor, data table or package component in revision 1311 |
| Correlated | Multiple representations agree, but not every downstream effect has been exercised |
| Unresolved | Meaning, activation or physical behavior remains unconfirmed |

Representative setup exchanges include different profile configurations. They establish command/TLV behavior without publishing profile identities. The firmware image is revision **1311**; this does not by itself establish that every earlier capture used that revision.

Only one Body Smart firmware revision is compared here. No release-to-release changelog or universal retail-region policy is inferred.

## 2. Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

### 2.1 Package identity

Public filename notation: **`wbs13_1311_[REDACTED].bin`**.

| Property | Value |
|---|---|
| File size | **1,213,984 bytes** |
| SHA-256 | `e9a98ceb50f18b5dc2e439296b6133fec9f33ae5362785763da232b9e92b6217` |
| Container format | 1 |
| Directory entry bytes | 80 (`0x50`) |
| Entries | Four, 20 bytes each |
| Header/directory CRC | `D0168DE2`, covering file `0x00–0x53` |
| Component data begins | File `0x58` |

The directory entry layout is little-endian:

```text
type:u16 | attributes:u16 | offset:u32 | length:u32 | crc32:u32 | version:u32
```

## 3. BLE transport and setup sequence

### 3.1 Framing

The supplied exchanges expose recognizable WPP frames over BLE. No BS2-style TLS wrapper is established for those captured setup operations.

```text
version:u8 | command:BE16 | payload_length:BE16 | payload
TLV: type:BE16 | value_length:BE16 | value[value_length]
```

The observed version is `01`. The payload length excludes the five-byte WPP header. ATT boundaries and logical WPP/configuration-transfer boundaries need not coincide. Discover the service/characteristics; capture-specific handles are not a universal interface.

A command ID, a TLV type, a stored-record number, a feature ID and a package-component type occupy different namespaces even when their numerical values match.

### 3.2 Representative provisioning responsibilities

```mermaid
sequenceDiagram
    participant A as Official application
    participant D as Body Smart
    participant S as Withings service
    A->>D: Identify, connection reason and battery
    A->>D: 0x09B2 device challenge
    D-->>A: Signed device proof
    A->>D: 0x09C1 update negotiation
    D-->>A: Error -3 in supplied exchanges
    A->>D: Wi-Fi scan, country, language and credentials
    A->>S: Association and configuration operations
    S-->>A: Account/session and configuration context
    A->>D: 0x0134 association material
    A->>D: Additional device-proof exchanges
    A->>D: 0x010D session chunks
    A->>D: 0x050D screen capabilities
    D-->>A: Screen count and protocol version
    A->>D: 0x050C ordered screen lists
    A->>D: 0x09C3 feature configuration attempt
    D-->>A: Error -3 in supplied exchanges
    A->>D: 0x0987 legacy feature lists
    D-->>A: Feature-transfer responses
    A->>D: Setup completion
```

The diagram groups observed responsibilities; it is not a packet-exact ordering for every attempt or proof that each service operation occurs at only one point. Authentication/ownership retries and multiple user lists occur.

### 3.3 Important compatibility differences

- The supplied setup exchanges each have three `0x09B2` proof stages.
- `0x09C1` returns signed error **−3**, and setup continues.
- The later `0x09C3` feature transfer also returns **−3**; an older `0x0987` transfer follows.
- Some earlier existing-association attempts return **−6** for `0x0128`, followed by a **−5** disconnect-related error. These are not automatically proof of wrong credentials, RF failure or a timeout.
- Error meanings are command/context-specific. Do not substitute Wi-Fi status-byte meanings for signed WPP errors.

Absence of successful `0x09C1` does not mean the scale lacks device authentication or cannot update firmware. Likewise, seeing `0x09C3` requests in a capture does not prove those feature settings were retained.

## 4. Authentication and security objects

### 4.1 Existing association versus device proof

1. Parses the supplied host challenge.
2. Generates **32 fresh device bytes**.
3. Forms `host_challenge || device_random_32`.
5. Invokes the Ed25519 signing path.
6. Builds the response metadata/signature and completion structures.

This establishes locally available device signing material. The distributed image does not include the individual unit's mutable record contents. No remotely readable private-key command is established here.

### 4.2 Proof structures

| Structure | Contents | Value length in captured 32-byte challenge form |
|---|---|---:|
| `0x09C2`, request | Length byte `20` plus host challenge | 33 |
| `0x09C3`, response | Host length/bytes, device length/bytes, four-byte metadata | 70 |
| `0x09C4`, response | Length byte `40` plus signature | 65 |
| `0x0100`, response | Empty completion marker | 0 |

| Property | Value |
|---|---|
| Subject and issuer | `CN=WBS13` |
| Algorithm | Ed25519 |
| Serial | 16 |
| Basic Constraints | `CA:TRUE` |
| Length | 230 bytes |
| Validity, UTC | 2022-11-03 through 2122-11-02 |

## 5. Feature configuration and retained profiles

### 5.1 Legacy transfer actually used

Body Smart's identified profile writer accepts command **`0x0987`**, using:

| TLV | Role | Identified form |
|---|---|---|
| `0x0145` | Target/profile identifier | Four-byte target |
| `0x099C` | Feature-list entry | Ten value bytes in captured records; the retained feature identifier is a BE16 field after two leading BE32 fields |
| `0x0100` | Finish/commit list transfer | Empty completion marker |

The complete meaning of the two leading fields is unresolved; do not invent a schedule interpretation. The consumer stores feature **presence**, not the newer 12-byte `0x09D5` tag/value form. A missing feature and an explicitly stored Boolean zero from another device family are not interchangeable representations.

The supplied exchanges contain acknowledged `0x0987` transfer stages after rejected `0x09C3` attempts. Runtime behavior is therefore better supported by the retained older lists than by assuming the rejected requests were applied.

### 5.2 Supported IDs

```text
48, 49, 50, 67, 59, 78, 87
```

| ID | Feature label | Firmware qualification |
|---|---|---|
| 48 | Pregnancy | Explicit measurement/UI mode consumer |
| 49 | Eyes-Closed Mode | Explicit branch announcing Eyes-Closed Mode |
| 50 | Pacemaker Mode | Explicit measurement-mode consumer; complete acquisition effects require confirmation |
| 67 | Athlete Mode | Queried while constructing body-composition inputs |
| 59 | Japan Mode | Shared ID meaning established in BS2; Body Smart accepts the ID. BS2’s specific weight-cap behavior is not independently assigned to Body Smart here |
| 78 | WBS Sudo Instant Result | Shared ID meaning: immediate-result control associated with Sudoscan/EDA. Body Smart accepts the ID; its actual sensor/result path is not established by that fact |
| 87 | PWV Instant Result | Shared ID meaning: immediate-result control associated with PWV/vascular results. Body Smart accepts the ID; **this is not proof of an enabled PWV measurement** |

Feature IDs use the shared Withings vocabulary: where supported, their established meanings carry across scale models. The labels above therefore use the [BS2 feature reference](BODY_SCAN_2.md#accepted-profile-tags), including its referenced Pregnancy and Eyes-Closed IDs. What varies by model is acceptance, storage format and consumer behavior—not an otherwise established ID’s name.

Body Smart accepts 48 and 49 in its seven-ID filter, while the reviewed BS2 insertion filter excludes them despite having consumers for those IDs. Conversely, BS2 accepts additional ECG/EDA/automatic-measurement IDs absent from Body Smart’s supported set. Body Smart’s legacy presence lists also differ from BS2’s tag/value records. None of these differences requires treating the common feature labels as unknown.

The shared name establishes feature identity, not sensor hardware, medical clearance or an enabled consumer measurement.

### 5.3 Profile storage and isolation

Persistent record **`0x013B`** stores **180 bytes**: nine 20-byte slots. Each slot contains a four-byte profile identifier followed by eight 16-bit feature IDs. Target zero selects slot zero; nonzero targets use matching or available profile slots.

Firmware support, list retention and actual consumer behavior must be evaluated separately. An acknowledgment is not a guarantee that every supplied feature ID survived filtering.

### 5.4 Owner-confirmed application modes

The owner confirms these Body Smart modes in the application:

| Mode | Relationship to identified firmware |
|---|---|
| Athlete | Supported profile tag 67; queried when constructing composition inputs |
| Eyes-Closed | Supported profile tag 49; explicit measurement/UI mode branch |
| Weight-Only | User-facing mode confirmed; exact feature ID or combination of screen/measurement settings remains unresolved |
| Pregnancy | Supported profile tag 48; explicit measurement/UI mode consumer |

This list describes modes exposed by the application, not every supported firmware tag. Pacemaker Mode and the other retained IDs above must not be presented as additional user-selectable modes merely because they exist in code. Weight-Only must not be equated with Pacemaker Mode, Eyes-Closed Mode or an invented numeric tag.

## 6. Ordered screens and custom content

### 6.2 Structured screen list

The previously unresolved Body Smart records can be aligned with the identified version-1 parser. Command **`0x050C`** carries repeated TLV **`0x0516`**, each with **18 value bytes**:

| Value offset | Width | Field |
|---:|---:|---|
| 0 | 4 | Screen/app identifier, BE32 |
| 4 | 4 | Target user identifier, BE32 |
| 8 | 4 | Start timestamp, BE32 |
| 12 | 4 | End timestamp, BE32 |
| 16 | 1 | Embedded screen identifier |
| 17 | 1 | Screen source |

The firmware parses the record into this structure and separates embedded-source entries from other screen/content sources. A list can contain multiple profiles, and transmission order matters. The complete source/parent/dependency policy must still be traced before treating every list as a flat set of enabled measurements.

#### Shared screen mappings established by BS2

Screen/app IDs and embedded screen IDs also have shared meanings where the same pair is supported. The following BS2-established mappings occur in the supplied Body Smart exchanges:

| Screen/app ID | Embedded ID | Source | Shared screen name |
|---:|---:|---:|---|
| 66 | 11 | 1 | Weight |
| 109 | 2 | 1 | BMI |
| 116 | 1 | 1 | Fat Mass |
| 54 | 16 | 1 | Muscle Mass |
| 302 | 22 | 1 | Visceral Fat |
| 118 | 3 | 1 | Heart Rate |

These are **screen identifiers, not feature tags**. The names come from the [BS2 menu alignment](BODY_SCAN_2.md#user-visible-menu-labels-and-selected-profile-alignment); the occurrence of the same pairs is confirmed in the Body Smart traffic. A profile can omit supported optional screens, so these six entries are not one universal ordered list.

One supplied Body Smart profile has the ordered pairs `66/11`, `68/6`, `116/1`, `54/16`, `40/14`, `302/22`, all with source 1. Other profiles include BMI, Heart Rate and further pairs, including source 2 entries.

The reviewed BS2 evidence does not resolve every remaining label. In particular, it explicitly leaves some Body Water/Bone Mass/Weather/Air Quality associations unresolved. Those IDs must not be assigned by guessing from the picker’s order. The shared namespace lets established mappings transfer; it does not supply mappings that were never established.

### 6.3 Custom content is distinct

The firmware supports separate custom-screen/content handling, including image type, dimensions, depth, content identifier, user context and start/end dates. It bounds transferred data and dimensions and has explicit store/failure paths.

A built-in glyph, a downloaded custom image, a configured screen record and a permitted measurement are different entities. A later synchronized connection can omit content already available; missing transfer traffic is not evidence that the screen system is absent.

### 6.4 Owner-confirmed selectable menu

The owner confirms the following application menu, in this order. **Weight**, **Body Composition**, **Heart** and **Lifestyle** are category headings, not separate selectable screens. Every listed screen can be toggled except **Weight**, which is required.

| Category | Screen, in displayed order | Can be turned off? |
|---|---|---|
| Weight | Weight | **No** |
| Weight | Weight Trend | Yes |
| Weight | BMI | Yes |
| Body Composition | Fat Mass | Yes |
| Body Composition | Muscle Mass | Yes |
| Body Composition | Body Water | Yes |
| Body Composition | Bone Mass | Yes |
| Body Composition | Visceral Fat | Yes |
| Heart | Heart Rate | Yes |
| Lifestyle | Weather | Yes |
| Lifestyle | Air Quality | Yes |
| Lifestyle | Personalized Insights | Yes |
| Lifestyle | Steps | Yes |

This confirms user-visible names, grouping, order and toggle availability. Established common screen IDs are mapped in section 6.2. The owner-confirmed picker does not alone resolve the remaining numerical pairs; unmatched labels must not be assigned by position because the recorded profiles can have different selections and ordering.

The user-facing requirement to retain Weight is not, by itself, proof that every low-level firmware list writer enforces the same constraint. Likewise, the Weight-Only mode and manually disabling optional screens are not assumed to be the same wire operation.

## 7. Measurement and body-composition paths

### 7.1 Acquisition

The firmware identifies a **MAX30009** analog front end for BIA/IPG-related acquisition. Identified paths configure current/gain, collect impedance data and check errors. The body-composition interface includes phase/magnitude inputs for **50 kHz and 6.25 kHz**; that interface alone does not prove every live session uses every available setting.

The acquisition code contains distinct checks for timeouts, PLL unlock, automatic error flags, unstable measurements, excessive impedance and high-/low-current disagreement. Retry and inconclusive-result handling occur separately from the final body-composition calculation.

A failed BIA attempt is therefore not automatically a failed weight reading, nor evidence that the previous composition value was remeasured successfully.

### 7.2 Local composition outputs

The identified computation/output path produces or stores:

- Fat mass and fat-free mass.
- Body water, muscle mass and bone mass.
- Visceral-fat-related value explicitly named `visceral_x10` in its diagnostic output.
- BMR and metabolic age.
- Algorithm identifier and return/status values.

Inputs include measured weight, height, age, sex/body mode and impedance-related inputs. Athlete Mode is queried while constructing calculation inputs. These outputs are algorithmic estimates with distinct acquisition/status handling; this document does not convert them into direct tissue measurements.

### 7.3 Modes and screen dependencies

Pregnancy, Pacemaker and Eyes-Closed settings have explicit consumers in the measurement/UI workflow. Screen-list filtering also creates measurement-selection flags, and a missing screen list can take a “skip measures” branch. Thus provisioning is relevant to what the measurement workflow attempts; it is not merely cosmetic screen ordering.

The full interaction among safety-related modes, pregnancy handling, stored profiles and every measurement must not be reduced to a universal enable-all feature recipe. The exact hidden-value behavior of Eyes-Closed Mode should be confirmed on-device rather than borrowed from BeamO's unrelated ECG review behavior.

## 8. Service configuration and region

Native session construction includes device authentication/hash, manufacturing context, current firmware and network information. The extended form declares `hashmethod=sha256`, requests weather/context information and includes a feature mask. Device and account/session context make these operations non-anonymous.

Separate native paths fetch user-screen configuration and feature lists. Session JSON transfer (`0x010D`), ownership installation (`0x0134`), legacy feature lists (`0x0987`), feature-mask operations and screen transfers are distinct layers.

Radio country and locale have their own handlers. Japan Mode is a supported profile feature, but its existence does not establish the full regional policy or prove that changing radio country changes medical/product eligibility.

## 9. Firmware updates and recovery

### 9.1 Older streaming path

Body Smart includes an older BLE transfer path based on **`0x0401`**, raw transfer data, **`0x0402` acknowledgments** and **`0x0403` completion**. Identified handlers track remaining bytes, sequence/progress and completion callbacks.

The application/package path uses component/version and CRC-based validation. This differs from the newer devices' demonstrated secure approval over **SHA-512 + MAC + fresh challenge**. No equivalent successful `0x09C1` negotiation or hash–MAC–challenge verifier is established for Body Smart by this work.

This is a characterization of the identified path, not proof that any arbitrary modified package would be accepted, that every component has identical policy, or that all installation checks are exhausted. No modified firmware was installed for this reference.

### 9.2 Native chunked update

A separate native download implementation contains chunked-update state and a **20-byte digest comparison** before advancing update state. File hashes, package/component CRCs, request authentication and connection security have separate roles. The existence of Ed25519 device proof does not make every image-download operation an Ed25519 firmware-signature check.

The exact streamed/native envelope, retry limits and complete per-component acceptance policy remain unresolved. Do not assume the flat `.bin` file is the exact bytes fed at every transport layer.

### 9.3 Bootloader

No universal boot-button procedure, physical service pinout or unsigned-flashing method is supplied here.

## 10. Color display, glyphs and composites

### 10.1 Display implementation

The firmware contains an ST7789-family color-display driver and rendering paths for a **320 × 240 logical framebuffer**. Some generic commands use the name “oled”; that label alone is not proof of an OLED panel technology.

The identified framebuffer packs two **4-bit palette indices** per byte. The display-flush routine resolves those indices through a **16-entry RGB444 palette**, then packs two 12-bit pixels into three output bytes. This differs from the RGB565 palette handling described for other models.

### 10.2 Identified catalog

The validated catalog contains **93 graphics/font descriptors** and **423 nonempty glyphs**: 268 text/numeric glyphs and **155 nontext layers**. The nontext layers assemble into **89 palette-backed images**. These are identified assets, not proof that every procedurally drawn or downloaded screen has been cataloged.

Seven packed rectangle-run formats are used (types 0 through 6). Their encodings include one-pixel-wide/tall runs as well as rectangles. Restricting extraction to the three rectangle formats used in the initial generic decoder would omit many of this device's illustrations.

### 10.3 Color reconstruction

Consequently, adjacent glyphs can be parts of one colored picture rather than animation frames. White-mask pages are geometry references, not assertions of white on-device appearance. Black layers can deliberately erase/cut out previous layers.

![Body Smart colored composites, page 1](images/body-smart/color-composites-1.png)

![Body Smart colored composites, page 2](images/body-smart/color-composites-2.png)

![Body Smart colored composites, page 3](images/body-smart/color-composites-3.png)

The recovered imagery includes body/user shapes, feet, Eyes-Closed-style imagery, pregnancy, activity, battery/network symbols, weather, success/error states, phone/QR graphics and layered heart illustrations. Weather or cardiovascular-looking imagery is not proof of an additional sensor or enabled medical feature.

No BeamO-style T-Rex/game asset group or confirmed hidden-game entry path is established in this firmware. Multiple pose images may support animation, but their ordering/timing must be traced before presenting a reconstructed sequence as exact gameplay or an exact device animation.

### 10.4 Mask and complete glyph sheets

![Body Smart glyph masks, page 1](images/body-smart/icons-1.png)

![Body Smart glyph masks, page 2](images/body-smart/icons-2.png)

![Body Smart glyph masks, page 3](images/body-smart/icons-3.png)

Complete font/nontext sheets:

- [All glyphs, sheet 1](images/body-smart/all-glyphs-1.png)
- [All glyphs, sheet 2](images/body-smart/all-glyphs-2.png)
- [All glyphs, sheet 3](images/body-smart/all-glyphs-3.png)
- [All glyphs, sheet 4](images/body-smart/all-glyphs-4.png)
- [All glyphs, sheet 5](images/body-smart/all-glyphs-5.png)
- [All glyphs, sheet 6](images/body-smart/all-glyphs-6.png)
- [All glyphs, sheet 7](images/body-smart/all-glyphs-7.png)

Machine-readable metadata: [table descriptors](images/body-smart/tables.json), [glyph index](images/body-smart/glyphs.json), [color composition/palette inventory](images/body-smart/color-composites.json).

## 11. Diagnostics and console

The firmware contains an interactive diagnostic shell, pressure/force-sensor and MAX30009 controls, network/service diagnostics, display diagnostics, calibration and factory-mode handling. Several diagnostic operations can change state; their presence is not a supported user-facing feature.

A serial debug console is present. Its physical routing, voltage and connector access remain under investigation. No USB-C UART mapping or external pin assignment is claimed by this document. The UART notes for other Withings products must not be transferred to Body Smart solely from similar commands.

There is no established embedded sound bank or speaker/audio-playback feature in this pass. BIA/IPG-related signal functions are not audio playback.

## 12. Evidence summary

Static analysis supports the behavior described in this report. Packet captures establish the messages exchanged, while device tests establish the observed effects. Conclusions apply to the revisions listed here.

## 13. Remaining questions

- Exact per-profile visual behavior and measurement dependencies across all retained mode combinations.
- Complete semantics of the leading `0x099C` fields and every legacy/new feature protocol compatibility choice.
- Complete mapping between the owner-confirmed menu names and Body Smart screen/app IDs, embedded IDs and source values, including custom-content dependencies.
- Exact protocol representation and acquisition effects of the owner-confirmed Weight-Only mode.
- Complete native session/configuration schema and service-side regional/product eligibility decisions.
- Per-component update/install policy and all streamed-envelope details.
- Opaque type-12 payload target/format.
- Remaining dynamic graphics, animation timing and exact display color/order configuration.
- Physical diagnostic routing/voltage and safe service access.
- Cross-revision and cross-retail-variant comparisons.

These gaps are not filled by assuming that Body Scan 2, BeamO or another scale behaves identically.
