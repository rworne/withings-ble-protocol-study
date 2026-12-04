# Withings Sleep: protocol, configuration and firmware

**Updated:** 2026-12-04
**Scope:** WSM02 firmware 6201: package structure, sensor processing, configuration, WPP paths, networking, update checks, security objects and stored/uploaded sleep data.
**Companions:** [WPP command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md), [Body Scan 2](BODY_SCAN_2.md), [BeamO](BEAMO.md), [BPM Vision](BPM_VISION.md).

This is an independent interoperability reference, not an official specification. Firmware-supported fields, configured eligibility, actual execution, server interpretation and user-visible features are separate claims. Unless otherwise stated, this document describes identified firmware paths rather than a completed live pairing or measurement-download experiment on Sleep.

No device addresses, account/user identifiers, names, Wi-Fi credentials, private keys, session material, personal measurements or firmware download-access suffixes are published. Proprietary medical/signal-processing equations, classifier coefficients and calibration contents are not published.

## Contents

- [1. Scope and evidence](#1-scope-and-evidence)
- [2. Package and memory map](#2-package-and-memory-map)
- [3. Sensor and processing architecture](#3-sensor-and-processing-architecture)
- [4. Settings, region and feature availability](#4-settings-region-and-feature-availability)
- [5. WPP and setup responsibilities](#5-wpp-and-setup-responsibilities)
- [6. Sleep records and synchronization](#6-sleep-records-and-synchronization)
- [7. Networking, events and IFTTT](#7-networking-events-and-ifttt)
- [8. Security objects and TLS](#8-security-objects-and-tls)
- [9. Firmware updates and recovery](#9-firmware-updates-and-recovery)
- [10. Display, sound and diagnostics](#10-display-sound-and-diagnostics)
- [11. Identified firmware locations](#11-identified-firmware-locations)
- [12. Remaining questions](#12-remaining-questions)

## 1. Scope and evidence

| Evidence category | Meaning |
|---|---|
| Firmware-established | Identified executable path, descriptor, component or format in revision 6201 |
| Owner-confirmed | User-visible setting or regional behavior reported by the owner |
| Official documentation | Public Withings/IFTTT description linked beside the claim |
| Unresolved | Meaning, exposure or execution not yet demonstrated |

The public filename notation is **`wsm02_6201_[REDACTED].bin`**. WSM02 identifies this firmware family; this document does not infer that every Sleep/Sleep Analyzer retail variant has identical hardware, medical eligibility or enabled features.

The owner confirms these settings in the current application:

- **Sound Sensor — On/Off**.
- **Increase Sensitivity — On/Off**, for presence detection.
- IFTTT integration settings.

The owner also confirms that medical sleep-apnea availability is region-dependent. These observations support the setting interpretations below; they do not expose the complete service-side eligibility policy.

Only one firmware revision is covered. No revision-to-revision changelog is inferred from this image.

## 2. Package and memory map

### 2.1 Package identity

| Property | Value |
|---|---|
| File size | **914,360 bytes** (`0x0DF3B8`) |
| SHA-256 | `d33481f3a0f6987c8e3f28182ccd5ecb87c6cea471e8ae21e6baf22716a413a3` |
| Legacy outer-header revision field | 1 |
| Outer-header firmware revision | **6201** (`0x1839`) |
| Main application offset | `0x000084` |
| Main application runtime base | `0x00004000` |
| Bootloader component version | **6** |

This is not the same bare directory layout as the newer BeamO/BPM Vision packages. It has a **44-byte legacy header**, followed by a component directory and its CRC, then the component bodies and a final package CRC.

### 2.2 Header layout

All fields in the following package tables are little-endian. WPP wire integers have their own byte order.

| File offset | Width | Identified role |
|---|---:|---|
| `0x00` | 4 | Complete file size: `0x0DF3B8` |
| `0x04` | 4 | Legacy header revision: 1 |
| `0x08` | 4 | Main firmware revision: 6201 |
| `0x0C`, `0x10`, `0x14` | 4 each | Main-image offset, length and CRC |
| `0x18`, `0x1C` | 4 each | Wi-Fi image offset and nominal length |
| `0x20`, `0x24` | 4 each | Bluetooth payload offset and nominal length |
| `0x28` | 4 | Legacy header CRC-32, `0A0683BA`, covering `0x00–0x27` |
| `0x2C` | 2 | Component-directory format: 1 |
| `0x2E` | 2 | Directory entry bytes: 80 (`0x50`) |
| `0x30–0x7F` | 80 | Four 20-byte component entries |
| `0x80` | 4 | Directory CRC-32, `EE0E8EF8`, covering `0x2C–0x7F` |
| `0x0DF3B4` | 4 | Final package CRC-32, `31CD1674`, covering all earlier file bytes |

Each directory entry is:

```text
type:u16 | attributes:u16 | offset:u32 | length:u32 | crc32:u32 | version:u32
```

### 2.3 Component map

| Type | File offset | Nominal length | CRC-covered length | Version | CRC-32 | Identified component |
|---|---|---|---|---|---|---|
| 1 | `0x000084` | `0x079A54` | `0x079A54` | 6201 | `47333D53` | Main MCU application |
| 2 | `0x079AD8` | `0x058D1D` | `0x058D20` | 0 | `8DC2465E` | Broadcom Wi-Fi image |
| 3 | `0x0D27F8` | `0x008BB9` | `0x008BBC` | 0 | `37E5FFFE` | Broadcom Bluetooth controller patch/download payload |
| 4 | `0x0DB3B4` | `0x004000` | `0x004000` | 6 | `9F1656E3` | Main-controller bootloader |

All attributes are `0x0010`; their complete semantics are not assigned here. Types 2 and 3 have three `FF` padding bytes after their nominal data. Their declared CRCs cover the **four-byte-aligned lengths**, including that padding. Checking only nominal bytes incorrectly reports corruption.

**All component CRCs, both header/directory CRCs, and the final package CRC match.** CRC correctness is corruption detection, not proof of cryptographic update authorization.

Component type numbers are package-family-specific. For example, Wi-Fi is type 2 here and type 13 in the newer references; type 3 here is not the main MCU's third execution bank.

### 2.4 Runtime mappings

```text
Main application:
    runtime = 0x00004000 + file_offset - 0x00000084
    packaged runtime range: 0x00004000–0x0007DA53
    initial stack pointer: 0x20010000
    reset vector: 0x0000DE9D
    Thumb entry address: 0x0000DE9C

Bootloader:
    packaged file offset: 0x000DB3B4
    nominal linked base: 0x00000000
    initial stack pointer: 0x20010000
    reset vector: 0x000009D9
    Thumb entry address: 0x000009D8
```

Main-image literal references independently agree with the `0x4000` mapping. Do not apply the newer devices' `0x08008000` convention to this file. A processor part number is not established here merely from the Cortex-M-style vector/code layout or RAM addresses.

The radio images have independent controller formats/address spaces. They must not be interpreted with the main application's address conversion.

### 2.5 Radio identities

The Wi-Fi component contains a Broadcom **43430a1** SDIO build identifying version **7.45.45.17**. Its string describes multiple compiled radio/network facilities; those names do not prove every facility is enabled by Sleep.

The Bluetooth payload identifies **BCM4343A1 UART 26 MHz**, a Withings WSM02 **BT4.2** controller build. This identifies the bundled controller payload, not a claim about every externally exposed Bluetooth profile or application-level transport.

## 3. Sensor and processing architecture

### 3.1 Functional pipeline

```mermaid
flowchart TD
    P[Pressure acquisition and calibration] --> F[Signal processing and feature extraction]
    M[Sound sensor acquisition] --> F
    F --> O[Presence and in-bed state]
    F --> R[Heart and respiratory estimates]
    F --> N[Snoring and breathing-event features]
    O --> L[Live sleep-activity state machine]
    R --> V[Timestamped interval records]
    N --> V
    L --> V
    V --> B[Temporary and main storage banks]
    B --> U[Session summaries and interval uploads]
    U --> S[Withings service]
```

The diagram groups identified responsibilities; it is not a complete call graph or a claim that all estimates use identical sensor inputs.

The acquisition code has separate pressure-data, sound-data, MCU-temperature and interval-computation events. Pump/valve control and pressure calibration are present. A microphone self-test path considers elapsed time and scheduling. These are pad-control functions, not evidence of a speaker/audio-playback feature.

### 3.2 Local classification and features

Identified processing paths include presence detection and forest-style classifier evaluation. Diagnostic field names distinguish presence probability, asleep probability, wake-up probability, snoring classifier output, snoring intensity, signal quality and movement features. An alternate presence forest can be selected by a diagnostic setting.

This establishes meaningful **on-device processing**. It does not establish that all final scores, medical interpretations or presentation decisions are completed exclusively on the pad. Actual equations, model coefficients and proprietary thresholds are not published.

### 3.3 Live activity and revision of recent state

The local activity state machine handles:

- Entering and leaving bed.
- Falling asleep and waking up.
- Returning to bed after an interruption.
- Completing an activity after a sufficiently long absence.
- Restoring an existing activity and associating a service activity identifier.
- Capturing HRV-related start/end state.

The firmware has **temporary and main interval banks**. When flushing temporary records into the main bank, an identified path can rewrite recent records to `AWAKE` based on the sleep-start state. Thus locally stored intervals are not necessarily irrevocable as soon as first created.

The exact temporal window, classifier cutoffs and correspondence to every later timeline shown by the service remain unresolved. “Vasistas” is the firmware's term for its timestamped interval records. The supplied CSV/database cross-reference confirms **60-second intervals** for the examined Sleep records (section 6.4); this does not establish the raw sensor sampling rate.

## 4. Settings, region and feature availability

### 4.1 Separate controls

| User-facing or semantic control | Firmware state | Persistent record | Width | Evidence |
|---|---|---|---:|---|
| **Sound Sensor On/Off** | `mic_mute` | `0x00F4` | 1 byte | User-facing name owner-confirmed; session response applies microphone mute state |
| **Increase Sensitivity On/Off** | Sensitive presence | `0x0117` | 1 byte | User-facing name owner-confirmed; independent presence-sensitivity setting |
| Regional medical apnea availability | Medical sleep-apnea enablement | `0x0134` | 1 byte | Firmware response application plus owner confirmation of regional availability |
| Higher-frequency synchronization | High-frequency sync | `0x018E` | 1 byte | Firmware-established response setting; exact policy/interval unresolved |
| Live signal option | Live zero-crossing rate | `0x018F` | 1 byte | Firmware-established response setting; full semantics unresolved |

These are **persistent record identifiers**, not WPP command/TLV IDs. In particular, record `0x0134` here is not association-installation command `0x0134`, and record `0x0117` is not numerical-measurement TLV `0x0117`.

The Sound Sensor control and the internal mute state have opposite naming polarity. Do not interpret `mic_mute = 1` as “sound sensor on.” The session-application path also performs microphone-related cleanup when muting is applied. This does not establish the complete effect on every derived measurement without further execution evidence.

Sensitive presence is independently configurable; it must not be described as the same setting as microphone/snoring enablement or medical apnea eligibility.

### 4.2 How settings arrive

The configuration-response application code compares parsed state with stored records and writes changes. The medical-apnea setting is specifically applied at `0x00031F8C–0x00031FB8`; the neighboring paths apply microphone mute, sensitive presence and synchronization options.

This demonstrates that configuration can be delivered through the service/session-response path. It does not establish that every UI toggle always takes the same route, or provide the exact complete JSON schema for a setup request. Semantic names above must not be mistaken for verified wire key spellings.

### 4.3 Region is not just Wi-Fi country

Medical sleep-apnea availability is region-dependent, as confirmed by the owner. The firmware consumes a medical-apnea enablement field separately from its radio country and ordinary settings.

The Wi-Fi country handler stores/configures radio country. No demonstrated mapping turns that radio country directly into medical-apnea eligibility. This report does not assign eligibility from manufacturing ID, current location, account country or SKU: the complete server-side decision policy remains unknown.

The presence of apnea code/data and a stored enablement flag is not an authorization procedure, a diagnosis or proof of activation on every WSM02.

## 5. WPP and setup responsibilities

### 5.1 Transport scope

WSM02 contains WPP dispatch, Bluetooth networking and a TLS-capable WPP service path. The TLS setup code configures a client connection, a name/context and certificate handling; it is more than a generic unused “TLS” string.

However, no Sleep pairing capture has been decoded as part of this reference. The presence of that path does **not** establish that every Sleep BLE connection uses BS2's exact TLS preamble, characteristics, handshake choices or setup ordering. A direct WPP fallback/bridge path also exists. Those routes must be confirmed against an actual Sleep exchange before claiming a universal transport.

The common WPP framing reference remains:

```text
version:u8 | command:BE16 | payload_length:BE16 | payload
TLV: type:BE16 | value_length:BE16 | value
```

Preserve command, TLV, storage-record and component-type namespaces independently. A firmware handler is not proof that a particular command has been successfully exercised on a live Sleep unit.

### 5.2 Identified Sleep-specific operations

The Sleep-specific dispatcher at `0x0002F210` handles a bounded command range beginning at `0x0801`. Several entries deliberately select an unimplemented/default path. It must not be published as a fully supported contiguous command family.

| Command | Identified behavior | Qualification |
|---|---|---|
| `0x0808` | Retrieve timestamp-selected interval records | Parser takes a starting timestamp and a maximum count; iteration and reply path established |
| `0x080B` | Apply general Sleep setting argument | Handler logs `WSM_GENERAL_SETTINGS`, extracts a byte, and stores a four-byte value under persistent record `0x007A` |
| `0x080A` | Reply used by the general-setting handler | Do not assume every response echoes the request's command ID |

The `0x0808` request parser selects a structure numbered `0x0808`; that equality of command and structure IDs is contextual, not a universal WPP rule. The return path sends command `0x0808`, using a separate interval serializer.

The setting argument's full bitfield/semantic interpretation is unresolved. It must not be labeled the Sound Sensor or Increase Sensitivity toggle without independently tracing that mapping. The known named settings in section 4 use different stored records.

### 5.3 Generic setup and ownership paths

Firmware includes identification, connection-reason, Wi-Fi country, interface settings, Wi-Fi enable, session-chunk parsing, setup completion and association/session machinery. The session parser recognizes scale-session structures, a completion marker, and JSON parse completion. The historical generic name “scale session” is not evidence that Sleep is a scale.

A defensible logical setup outline is:

1. Discover and identify the device.
2. Establish the selected transport/authentication context.
3. Supply ownership/account and network configuration through the appropriate supported path.
4. Transfer/apply session and user configuration.
5. Apply Sleep-specific settings and complete setup.
6. Calibrate and resume ordinary acquisition/synchronization.

This is a responsibility outline, **not a reconstructed packet-by-packet Sleep pairing trace**. It deliberately does not borrow BS2's private-proof stage or BeamO's regional feature-tag lists where no equivalent Sleep exchange has been established.

## 6. Sleep records and synchronization

### 6.1 Interval upload fields

The firmware constructs a device interval-upload format whose named columns include:

| Group | Identified field names |
|---|---|
| Identity/time | `userid`, `start_time` |
| Sleep state | `sleep_stage`, `sleep_stage_bef_rewrite`, `still_awake` |
| Cardiorespiratory | `hr_median`, `rr_median` |
| Sound | `snoring`, `mic_rms` |
| Acquisition context | `hrrr_gain`, `press_mean`, `mcu_temp` |
| Breathing/apnea | `breathing_event_probability`, `apnea_hypopnea_index` |
| Variability/quality | `hrv_sdnn_1`, `hrv_rmssd`, `hrv_quality_score` |
| Other classifier/feature outputs | `afib_proba`, `mvt_score` |

This is a **device upload schema**, not a claim about the customer's downloadable CSV headers. The exact unit, scaling and missing-data encoding of each field must be decoded separately. For example, `mcu_temp` is an internal acquisition field, not established as a core-body-temperature measurement.

An `afib_proba` column confirms an available field name. It does **not** establish clinically valid AFib detection, active execution, a user notification feature, a configured entitlement or medical clearance. Likewise, the named HRV fields do not establish that every account/export exposes them.

### 6.2 Session summaries and detailed metadata

The firmware builds separate summary/detailed representations with fields including:

- Light, REM and deep-sleep durations.
- Wake-up duration/count, time to sleep, and time to wake up.
- Snoring duration/episode count and microphone-muted state.
- Breathing-event probability and apnea–hypopnea index.
- `apnea_activated`, `apnea_medical_result`, `apnea_medical_status`.
- HRV-related start/end averages and `rmssd`.
- Sleep-stage and awake/asleep apnea accumulators.

These are distinct representations. A summary field must not be equated automatically with one interval sample or with the final value displayed in the service.

The medical-apnea result and status are separate fields. This document does not assign clinical meaning to undocumented status codes or publish the proprietary calculation.

### 6.3 Local storage, retry and acknowledgment

The synchronization code tracks the last sent interval timestamp and a separate last-sent diagnostic timestamp. Iteration can include or exclude `NOT_IN_BED` records, depending on the operation. Activity upload success can remove the local activity entry; specific non-transient rejections and old activities also have deletion paths. A transient failure follows a different path.

Therefore:

- Presence of a local record does not prove it has reached the service.
- Absence from one bank is not proof that no activity occurred.
- Diagnostic records and ordinary sleep records have separate paths/cursors.
- Upload completion and local retention behavior must be interpreted together.

None of this establishes that Sleep uses BeamO's signal-download `0x0147`/`0x0148` FIFO rules. The Sleep-specific interval getter must be characterized on its own.

### 6.4 CSV and database cross-reference

The supplied bed-data exports and sleep interval database provide an independent cross-reference for the named firmware fields. The examined database rows belong to the `VasistasSleep` entity in `ZVASISTAS`, with `ZDEVICEMODEL = 63`, category 1, and `ZDURATION = 60`. The firmware field is unpopulated in these rows, so their contents cannot independently prove that every historical sample was produced by revision 6201.

**Timestamp-aligned values match exactly across the overlapping supplied CSV/database records for all ten mappings below.** These mappings connect those two representations; assigning the corresponding firmware upload field is a semantic correlation unless its complete binary path has also been traced.

| Firmware upload field / concept | Export filename suffix after `raw_bed_` | Populated database column |
|---|---|---|
| `hr_median` | `hr.csv` | `ZHEARTRATE2` |
| `rr_median` | `respiratory-rate.csv` | `ZRESPIRATORYRATE1` |
| `sleep_stage` | `sleep-state.csv` | `ZSLEEPLEVEL` |
| Snoring interval value | `snoring.csv` | `ZSNORINGDURATIONRATIO` |
| `hrv_sdnn_1` | `HR SD NN.csv` | `ZHEARTRATESDNN1` |
| `hrv_rmssd` | `HR RMS SD.csv` | `ZHEARTRATERMSSD1` |
| `hrv_quality_score` | `HRV Quality score.csv` | `ZHEARTRATEVARIABILITYQUALITYSCORE` |
| `mvt_score` | `Movement score.csv` | `ZMOVEMENTSCORE` |
| `apnea_hypopnea_index` | `Apnea Hypopnea Index.csv` | `ZAPNEAHYPOPNEAINDEX1` |
| `breathing_event_probability` | `Breathing event probability.csv` | `ZBREATHINGDISORDERPROBABILITY1` |

Column suffixes such as `1`/`2` are literal schema names in this supplied version. Several similarly named unsuffixed columns are null for these rows. Choosing the first column containing “heart rate” or “apnea” would select the wrong storage slot. Other schema versions require independent column validation.

#### Timing and array expansion

The populated exports have `start,duration,value` headers. A CSV row can contain **arrays** of durations and values, rather than one scalar measurement. Expand the arrays together; sample `i` starts at the row's `start` plus the sum of preceding durations. The examined duration arrays and the database agree on **60 seconds per interval**. File row count is therefore not sample count.

The examined database timestamps use the **2001-01-01 reference epoch**. Adding `978307200` seconds converts them to Unix timestamps for matching the CSV's explicitly offset date/time strings. Match by normalized timestamp, not CSV row position: different metric files need not group their arrays into identical rows.

#### Values, availability and unresolved encoding

- Populated HRV files confirm actual exported data, beyond the firmware merely declaring field names. `HR RMS SD.csv` maps to the database's RMSSD field; `HR RMS NN.csv` is a different filename and is empty in the supplied export.
- Snoring ratios and HRV-quality values span a 0–100 representation in the examined database. Their exact interpretation and firmware-to-export scaling still require context; the numbers alone do not establish a medical confidence percentage.
- Both apnea-related raw columns contain negative values. **Do not treat a negative raw value as a valid clinical AHI or arbitrarily replace it with zero.** The complete missing/invalid/packed-value encoding is unresolved.
- After timestamp alignment, the supplied raw breathing-event value equals **twice the raw AHI value** throughout their overlap; the same relation holds in the examined database rows. This is an observed representation relationship, not a physiological conversion, an independently validated probability or a rule proven across every version.
- Several additional bed export files exist with headers but no samples, including other HR/RR statistical, sound-intensity and raw-signal channels. File presence alone does not establish collected data or an enabled feature.
- `Pressure.csv` is populated, but an exact database-column mapping is not established here. Its human-readable name alone does not establish physical pressure units or a calibrated mmHg quantity.

No timestamps, individual readings, user identifiers or personal sleep sessions are reproduced in this cross-reference. Only structural relationships and schema mappings are published.

### 6.5 Anonymized interval example

The following randomly selected **20-minute excerpt** illustrates aligned one-minute heart-rate, respiratory-rate and sleep-state records. Original measurement values are retained. Original dates/times, account/user/device identifiers and database record keys have been removed; the horizontal axis is elapsed time only. Selection required a continuous interval with more than one stored sleep-state code; it is illustrative, not a claim about a typical night or a clinical assessment.

![Anonymized Withings Sleep interval excerpt](images/sleep/interval-example.png)

The sleep-state panel deliberately displays the numeric codes as stored, without assigning stage labels from another model. [Download the anonymized interval CSV](images/sleep/interval-example.csv).

## 7. Networking, events and IFTTT

### 7.1 Native service traffic

The firmware has its own Wi-Fi/HTTP(S) service client. Native paths construct session, association, event, interval-data and activity-summary requests. Parameters include device identity, manufacturing context, account/user associations and session identifiers. These are not anonymous uploads or anonymous firmware queries.

The device can build and send its own records; this architecture does not require the phone to perform every ordinary upload. That does not imply that setup, account authorization or all presentation logic happens on the pad.

### 7.2 IFTTT responsibilities

The owner confirms IFTTT settings in the application. Withings states that Sleep emits short Wi-Fi bursts for IFTTT events when entering/leaving bed. The supported IFTTT triggers are entering bed and leaving bed, with selectable time constraints. Sources: [Withings radio-behavior explanation](https://support.withings.com/hc/en-us/articles/4411175659793-Sleep-U-S-Does-my-device-emit-Bluetooth-or-Wi-Fi-signals-while-I-sleep), [IFTTT enter-bed trigger](https://ifttt.com/WithingsSleep/triggers/bedin), [IFTTT leave-bed trigger](https://ifttt.com/WithingsSleep/triggers/bedout).

Firmware independently supplies the pieces expected for this architecture:

1. Local in-bed/out-of-bed state and events.
2. A native event request builder using `action=fire` against `v2/event`.
3. Parameters for event type, timestamp, optional user context, optional application TTL and event data.
4. Native Wi-Fi/service transport.

The supported interpretation is: **the pad detects occupancy and reports events; account/service integration delivers the IFTTT trigger; the application configures/link accounts and applets**. The exact internal event-type-to-IFTTT mapping has not been traced end-to-end. This document does not claim that every `v2/event` message is an IFTTT event or that the pad executes the applet itself.

There is no established direct pad-to-lightbulb automation engine here. The public setup describes linking Withings Sleep and IFTTT: [Withings linking instructions](https://support.withings.com/hc/en-us/articles/4411186183569-Sleep-U-S-Linking-my-device-to-IFTTT).

### 7.3 Safe structural event example

This illustrates **field names and redaction**, not a complete executable request. The event type and data schema are deliberately not invented:

```text
endpoint: v2/event

action=fire
sessionid=[REDACTED]
type=[UNRESOLVED EVENT CODE]
epoch=[REDACTED TIMESTAMP]
userid=[REDACTED, OPTIONAL]
ttl_app=[OPTIONAL DURATION]
data=[REDACTED EVENT DATA]
```

## 8. Security objects and TLS

### 8.1 Embedded certificates

Both identified embedded certificates are 230-byte Ed25519 X.509 certificates with `CA:TRUE`; each self-signature verifies.

| Certificate | Subject / issuer | Serial | File offset | Main runtime address | Validity UTC |
|---|---|---:|---|---|---|
| Product/origin CA | `CN=WSM02` / `CN=WSM02` | 63 | `0x078EF5` | `0x0007CE71` | 2019-10-24 through 2119-10-23 |
| Alternate trust CA | `CN=WUP01` / `CN=WUP01` | 100 | `0x06A9C0` | `0x0006E93C` | 2019-10-25 through 2119-10-24 |

The WSM02 descriptor at `0x0005FC0C` holds the certificate pointer and length. The WUP01 descriptor is at `0x0005DA5C`. The code has origin-CA, root-CA and EAP-TLS trust-selection paths.

Certificate presence, matching subject/issuer and a valid self-signature do not establish public trust-store acceptance, regional eligibility or possession of a private key. Certificate/key contents are omitted.

### 8.2 Dynamic certificate and stored keys

The dynamic Ed25519 client-certificate initializer at `0x0001D748` supports stored client certificate and signing-key records:

| Persistent record | Role in the identified path |
|---|---|
| `0x012B` | Client certificate storage, read into a bounded buffer |
| `0x012C` | 64-byte client signing-key material |

These mutable records are distinct from the two embedded public CA certificates. The downloaded firmware is not a dump of the device's persistent storage and does not supply its individual private key.

The initializer can be given certificate/key arguments or load stored records. This does not prove arbitrary replacement credentials would be accepted, and no remote command exporting the private material is established here.

### 8.3 TLS layers are context-dependent

At least three distinct contexts must remain separate:

- TLS-capable WPP service transport.
- Native HTTPS/service communication.
- Wi-Fi EAP-TLS code and exporter handling.

The firmware contains TLS 1.3 client/server handshake support. That alone does not establish the negotiated version/cipher for every live connection. EAP-TLS-related functionality is not proof that all consumer setup routes use enterprise Wi-Fi authentication.

No Sleep `0x09B2` proof or hash–MAC–challenge firmware-approval exchange is claimed solely because Ed25519 code/certificates are present.

## 9. Firmware updates and recovery

### 9.1 Native update flow

The main service response can supply a firmware checksum and update URL. The device stores those response values and follows a download/update path, including chunked-download retry handling.

Identified native session forms include device authentication/hash, manufacturing identity, current firmware, battery/network context, and an extended form declaring `hashmethod=sha256`. The corresponding hash formatter produces a 32-byte digest as 64 hexadecimal characters.

That request authentication hash is **not** the same thing as the firmware payload checksum or a signature over the firmware. Device/session context is required; no anonymous standalone download procedure is established.

### 9.2 Integrity checks actually identified

The chunked-update verifier initializes SHA-1 state, feeds downloaded data, finalizes a **20-byte digest**, and compares it with its expected checksum. Success and failure take distinct state transitions. The handler also uses staged external-flash update state.

This is separate from the CRCs in section 2:

| Check | Identified purpose |
|---|---|
| Header/directory/package CRC-32 | Container corruption detection |
| Aligned component CRC-32 | Individual component integrity, including radio padding |
| Chunked-update SHA-1 | Compare downloaded content with the expected 20-byte digest |
| Native request SHA-256 | Authentication/request construction context; not a payload signature |
| TLS certificate/signature checks | Connection trust/authentication context; not automatically firmware-signature enforcement |

The newer devices' Ed25519 approval over **SHA-512 + MAC + challenge** has **not been established** in this Sleep path. Conversely, the identified digest/CRC checks do not prove that arbitrary modified images would be accepted: a complete installation/trust chain has not been demonstrated.

The `CHKD` magic comparison in the chunked-update machinery also shows that update/download framing can differ from the flat on-disk package representation. The complete streamed envelope is unresolved.

### 9.3 Bootloader and recovery states

Bootloader version 6 has separate **FIRST BOOT**, **UPDATE BOOT 1**, **UPDATE BOOT 2**, **GOLD BOOT** and ordinary/default boot states. Its code distinguishes external candidate images, CRC validation, internal erase/program operations and fallback/recovery selection.

Two update choices and a gold recovery choice are explicit in its diagnostics. These do not establish that the downloaded package includes three full main applications or that every bank can be replaced through a supported public interface.

No button sequence, USB debug procedure, unsigned-flashing recipe or private credential extraction path is established by this reference.

## 10. Display, sound and diagnostics

### 10.1 Status LED and sound input

Sleep has **no display or glyph-based interface**. Its local visual feedback is a **multicolor status LED**. The firmware contains a **KTD2026 RGB LED-controller driver**, with channel brightness, enable masks, steady output and timed flashing. This is status-indicator control, not an undiscovered screen renderer.

#### Documented user-visible patterns

| LED pattern | Documented meaning |
|---|---|
| Flashing blue | Not installed/paired; awaiting setup |
| Steady blue | Paired connection in setup mode |
| Steady green | Reset completion; also Wi-Fi configuration readiness or setup of an installed device |
| Flashing red | Inflation interrupted, possible bladder leakage, or reset-button hold |
| Steady red | Internet connection failure |
| Flashing purple | Setup/discovery window expired |
| Flashing yellow | No associated user / device dissociated |
| Steady white | Deflation in progress |

Source: [Withings Sleep LED guide](https://support.withings.com/hc/en-us/articles/4411186284945-Sleep-U-S-What-does-the-color-of-the-LED-mean). The guide describes a **30-minute setup window** before the purple timeout indication. Meanings can overlap: a green LED is not uniquely a successful reset, and red flashing is not uniquely a leak.

#### Firmware implementation and corroboration

The status helper at **`0x0000A71C`** stores the requested color and mode, updates channel brightness through `0x00021ADC`, and configures the controller through `0x00021B48`. The color constants follow a packed RGB representation in the identified call sites:

| Constant | Color used by the status calls |
|---|---|
| `0x0000FF` | Blue |
| `0x00FF00` | Green |
| `0xFF0000` | Red |
| `0x800080` | Purple |
| `0xFFFF00` | Yellow |
| `0xFFFFFF` | White |

Identified code paths corroborate the documented status meanings:

| Path / call site | Firmware behavior | Interpretation limit |
|---|---|---|
| Factory/setup branch, `0x00007988` | Blue, flashing mode | The code's “FACTORY” label is a setup/uninstalled state, not proof of a manufacturing fixture |
| Setup branch, `0x000079A2` | Purple, flashing mode | Setup timeout indication; the full timer lifetime is not derived from this call alone |
| Emptying branch, `0x00007A06` | White, steady mode | Consistent with deflation; code also contains the local emptying operation |
| Normal-start branch, `0x00007A5A` | Green, steady mode | A transition/status indication, not evidence that green remains on throughout sleep |
| Acquisition initialization, `0x00007CD2` | Blue, steady mode | Same color is used beyond the short description in the public setup guide |
| Initialization failure path, `0x00007DE6` | Red, steady mode | Do not infer a precise failure cause from color alone |
| No-user/dissociated path, `0x00008F52` | Yellow, flashing mode | Associated-user availability is checked independently of medical eligibility |
| Inflation diagnostic, `0x0000857C` / `0x00008594` | Flashing red on failure; steady green on completion | Diagnostic path corroborates pressure/inflation signaling; it is not a general error decoder |
| Reset-hold feedback, `0x0000921E` / `0x000091FC` | Red feedback, then green at the identified confirmation branch | Input timing/event generation must be traced before publishing a universal hold duration |

In the common helper, **mode 1 is steady** and **mode 2 requests flashing with period 1000 and duty 50**, consistent with nominal **1000 ms / 50%** timing in the controller interface. Hardware register conversion quantizes timing, so this is not a measured guarantee of precisely 500 ms on and 500 ms off.

The lower-level mode dispatcher also supports off and an additional ramp/fade-style configuration. No separate user-visible Sleep status meaning is assigned to that additional mode. Brightness is scaled by controller state; color constants do not establish exact emitted luminance or colorimetry.

The controller path supports saving and restoring a previous status (`0x0000A758`, `0x0000A778`), used around button feedback. A temporary reset-button indication therefore need not replace the underlying operating state permanently. The indicator can be reused by startup, calibration/pressure, connectivity and diagnostics; it must not be treated as a one-to-one medical-result display.

#### Sound input

**Sound Sensor** is an audio-input setting. Microphone acquisition, RMS/snoring features and a microphone self-test are present. No embedded sound bank or confirmed speaker/playback path is established. Input-processing code is not evidence of recorded speech uploads or a hidden music/game feature. There is no glyph sheet because this device has no display.

### 10.2 Diagnostics and calibration

Identified diagnostic/control areas include pressure calibration, pump/valve operation, microphone self-test, presence processing, raw/diagnostic record channels, network state and firmware recovery.

A local control path logs a triple-click emptying operation. That establishes a code branch, not a verified user procedure: the precise input source, timing and entry conditions remain unresolved. Diagnostic facilities are not automatically supported consumer controls.

A serial/debug interface is indicated by diagnostic-shell infrastructure. Its physical location, exposure and safe usage remain under investigation; no USB-C pin assignment or access procedure is claimed.

## 11. Identified firmware locations

All routine addresses below are **main-MCU runtime addresses**, except the explicitly labeled file offsets and bootloader base. Persistent record IDs are not addresses or WPP identifiers.

| Location | Identified purpose |
|---|---|
| `0x00007588` | Early WSM02 initialization diagnostic reference |
| `0x0000A71C` | RGB status color/mode helper |
| `0x0000A758`, `0x0000A778` | Save/restore prior LED status |
| `0x000219F4` | KTD2026 controller initialization |
| `0x00021ADC`, `0x00021B48` | LED color and output-mode/timing control |
| `0x000077C2` | Calibration-required branch |
| `0x0000792C` | Local triple-click/emptying branch |
| `0x00007EA8–0x000080E8` | Acquisition event/error paths for microphone, pressure, temperature and processing |
| `0x00008F14`, `0x00008F74` | Alternative/main presence-classifier selection |
| `0x00009FE8–0x0000A32C` | Interval computation and synchronization scheduling paths |
| `0x0001AF58` | SHA-1 initialization used by the chunked updater |
| `0x0001B6B8` | SHA-256 initialization used by request hashing |
| `0x0001C6C4` | WPP TLS teardown |
| `0x0001C8BC–0x0001C948` | WPP TLS context/connection setup and handshake call |
| `0x0001D630` | Origin-CA verification/selection path |
| `0x0001D748` | Dynamic Ed25519 certificate/key initializer |
| `0x00028FDC` | Start/reset chunked-update state |
| `0x00029008–0x00029158` | Chunked-update digest verification and transitions |
| `0x0002EF78` | General Sleep setting handler |
| `0x0002F120` | Timestamp-based interval retrieval handler |
| `0x0002F210` | Sleep-specific WPP dispatch |
| `0x0002FB00–0x0002FEFF` | Live activity state-machine/event paths; approximate region |
| `0x000306DC–0x0003079A` | Temporary-to-main interval flushing and state rewrite paths |
| `0x00030E30` | Native request hash formatter |
| `0x0003161C` | Native association construction path |
| `0x00031724–0x00031850` | Event construction and `v2/event` request |
| `0x00031DB4`, `0x00031DDC` | Apply update checksum and URL from response |
| `0x00031F20` | Apply microphone mute change |
| `0x00031F78` | Apply sensitive presence change |
| `0x00031FA8` | Apply medical sleep-apnea enablement change |
| `0x00031FD8`, `0x00032008` | Apply high-frequency sync and live zero-crossing settings |
| `0x0003223C` | Native authenticated session request construction |
| `0x0004497A` | Forest evaluator iteration-limit diagnostic |
| `0x00046FEC–0x00047116` | Upload cursors, retained activity and deletion decisions |
| `0x00047632` | Extended interval-upload field schema reference |
| `0x00047C54–0x00047C8C` | Breathing/apnea summary formatting references |
| `0x00048038–0x000480C2` | Detailed apnea/result formatting references |
| `0x000563E4` | Interval serialization and command-`0x0808` reply path |
| `0x0005DA5C` | WUP01 certificate pointer/length descriptor |
| `0x0005FC0C` | WSM02 certificate pointer/length descriptor |
| `0x0006E93C` | Embedded WUP01 certificate |
| `0x0007CE71` | Embedded WSM02 certificate |
| File `0x0DB3B4` | Bootloader image; independently linked at zero |

The [package inventory](examples/SLEEP_FIRMWARE_6201_INVENTORY.json) supplies component offsets, aligned CRC coverage and validation metadata without firmware bytes or secrets.

## 12. Remaining questions

- A complete live Sleep pairing trace, including actual GATT characteristics, selected transport, TLS parameters and setup ordering.
- Exact wire key names and route selection for every user-facing setting.
- The regional eligibility decision used by the service for medical apnea.
- Full firmware interval packing, scaling and negative/missing-value encoding; the examined exported/database intervals are confirmed as 60 seconds.
- Which HRV, AFib-probability and quality-related fields are computed, uploaded or exposed for each configuration.
- Exact event codes and end-to-end mapping to the IFTTT bed-entry/bed-exit triggers.
- The complete streamed-update envelope and any additional installation/signature policy.
- Exact MCU identity, storage-bank topology and physical debug access.
- Differences from other WSM02 revisions or retail variants.

These gaps are not filled by assuming that another Withings model's commands, credentials, graphics or update policy apply unchanged.
