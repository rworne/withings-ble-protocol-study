# Withings Sleep: protocol, configuration and firmware

**Updated:** 2026-12-04
**Scope:** WSM02 firmware 6201: package structure, sensor processing, configuration, WPP paths, networking, update checks, security objects and stored/uploaded sleep data.
**Companions:** [WPP command reference](COMMAND_REFERENCE.md), [protocol report](PROTOCOL.md), [Body Scan 2](BODY_SCAN_2.md), [BeamO](BEAMO.md), [BPM Vision](BPM_VISION.md).

This is an independent interoperability reference, not an official specification. Firmware-supported fields, configured eligibility, actual execution, server interpretation and user-visible features are separate claims. Unless otherwise stated, this document describes identified firmware paths rather than a completed live pairing or measurement-download experiment on Sleep.

## Contents

- [1. Scope and evidence](#1-scope-and-evidence)

- [3. Sensor and processing architecture](#3-sensor-and-processing-architecture)
- [4. Settings, region and feature availability](#4-settings-region-and-feature-availability)
- [5. WPP and setup responsibilities](#5-wpp-and-setup-responsibilities)
- [6. Sleep records and synchronization](#6-sleep-records-and-synchronization)
- [7. Networking, events and IFTTT](#7-networking-events-and-ifttt)
- [8. Security objects and TLS](#8-security-objects-and-tls)
- [9. Firmware updates and recovery](#9-firmware-updates-and-recovery)
- [10. Display, sound and diagnostics](#10-display-sound-and-diagnostics)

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

Revision **6201** is the primary analyzed image. A brief comparison against earlier revision **1531** (`wsm02_1531_[REDACTED].bin`) is included in section 2.2; firmware **`6251`** is observed live in section 5.4.

## 2. Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

### 2.1 Package identity

| Property | Value |
|---|---|
| File size | **914,360 bytes** (`0x0DF3B8`) |
| SHA-256 | `d33481f3a0f6987c8e3f28182ccd5ecb87c6cea471e8ae21e6baf22716a413a3` |
| Legacy outer-header revision field | 1 |
| Outer-header firmware revision | **6201** (`0x1839`) |
| Bootloader component version | **6** |

This is not the same bare directory layout as the newer BeamO/BPM Vision packages. It has a **44-byte legacy header**, followed by a component directory and its CRC, then the component bodies and a final package CRC.

### 2.2 Revision comparison (`1531` vs. `6201`)

| Property | `wsm02_1531_[REDACTED].bin` | `wsm02_6201_[REDACTED].bin` |
|---|---:|---:|
| Complete package size | `863,768` B (`0xD2E18`) | `914,360` B (`0xDF3B8`) |
| Main application | `466,032` B | `498,260` B (`+32 KB`) |
| Wi-Fi image | `0x58D1D` | Identical |
| Broadcom BT patch | `17,405` B | `35,769` B |
| Bootloader | `16,384` B, **rev `4`** | `16,384` B, **rev `6`** |

Feature/protocol strings introduced between `1531` and `6201` (absent → present in `6201`) include `hrv_sdnn_1`, `hrv_rmssd`, `hrv_quality_score`, `afib_proba`, `apnea_hypopnea_index`, `breathing_event_probability`, `highfreqsync`, `livezcr`, `ed25519` (TLS client-cert helper), `WUP01`, and expanded `TLS` references. Peripheral clues in `6201` are consistent with a Freescale/NXP Kinetis-class Cortex-M part (exact part number remains unconfirmed from firmware alone).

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

## 4. Settings, region and feature availability

### 4.1 Separate controls

| User-facing or semantic control | Firmware state | Session key | Persistent record | Width | Evidence |
|---|---|---|---|---:|---|
| **Sound Sensor On/Off** | `mic_mute` | `mm` | `0x00F4` | 1 byte | User-facing name owner-confirmed; session response applies microphone mute state (disabling the sound sensor disables Sleep Apnea estimation, as snoring data is used for it) |
| **Increase Sensitivity On/Off** | Sensitive presence | `ps` | `0x0117` | 1 byte | User-facing name owner-confirmed; independent presence-sensitivity setting |
| Regional medical apnea availability | Medical sleep-apnea enablement | `apnea` | `0x0134` | 1 byte | Firmware response application plus owner confirmation of regional availability |
| Higher-frequency synchronization | High-frequency sync | `highfreqsync` | `0x018E` | 1 byte | Firmware-established response setting; exact policy/interval unresolved |
| Live signal option | Live zero-crossing rate | `livezcr` | `0x018F` | 1 byte | Firmware-established response setting; full semantics unresolved |

The Sound Sensor control and the internal mute state have opposite naming polarity. Do not interpret `mic_mute = 1` as “sound sensor on.” The session-application path also performs microphone-related cleanup when muting is applied. This does not establish the complete effect on every derived measurement without further execution evidence.

Sensitive presence is independently configurable; it must not be described as the same setting as microphone/snoring enablement or medical apnea eligibility.

### 4.2 How settings arrive

This demonstrates that configuration can be delivered through the service/session-response path. Defined sleep-apnea protocol enumerations cover `status` values `{0, 1}` and AHI enum values `{15, 30, 150, 360}`; descriptive service/API keys include `mic_mute`, `apnea_activated`, `apnea_hypopnea_index`, `sleep_apnea_burden`, and `vasistas_apnea`. It does not establish that every UI toggle always takes the same route, or provide the complete JSON schema for every setup request.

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

| Command | Identified behavior | Qualification |
|---|---|---|
| `0x0808` | Retrieve timestamp-selected interval records | Request carries `p_utc_start:u32` and `p_max:u16`; reply carries interval records (`p_utc`, `p_presence`, `p_sleep_stage`, `p_hr_median`, `p_rr_median`, plus `p_value_1..11` in v1 or `p_value_1..16` in v2) |
| `0x080B` | Apply general Sleep setting argument | Extracts one byte and stores a zero-extended four-byte value (distinct from **TLV** `0x080B` `p_private_mode`, used in `0x0910` settings responses) |
| `0x080A` | Reply used by the general-setting handler | Do not assume every response echoes the request's command ID |

The `0x0808` request parser selects a structure numbered `0x0808`; that equality of command and structure IDs is contextual, not a universal WPP rule. The return path sends command `0x0808`, using a separate interval serializer. In the v1 interval structure, `p_hr_median`, `p_hr_variability`, `p_rr_median`, and `p_rr_frequency_{min,max}` are `u8` and `p_rr_amplitude_{min,max}` / `p_value_1..11` are `u16`; in v2, `p_hr_median` and `p_rr_median` widen to `u16`, `p_value_1..10` are `u32`, and `p_value_11..16` are `u16`.

Within `0x0801..0x080B`, commands `0x0801–0x0803`, `0x0806–0x0809`, and `0x080B` are dispatched while `0x0804`, `0x0805`, and `0x080A` return `−1`. The command `0x080B` setting argument's full bitfield/semantic interpretation remains unresolved; it must not be labeled the Sound Sensor or Increase Sensitivity toggle (those use separate records in section 4).

### 5.3 Generic setup and ownership paths

Firmware includes identification, connection-reason, Wi-Fi country, interface settings, Wi-Fi enable, session-chunk parsing, setup completion and association/session machinery. The session parser recognizes scale-session structures, a completion marker, and JSON parse completion. The historical generic name “scale session” is not evidence that Sleep is a scale.

A defensible logical setup outline is:

1. Discover and identify the device.
2. Establish the selected transport/authentication context.
3. Supply ownership/account and network configuration through the appropriate supported path.
4. Transfer/apply session and user configuration.
5. Apply Sleep-specific settings and complete setup.
6. Calibrate and resume ordinary acquisition/synchronization.

This is a responsibility outline. The live pairing and initial setup capture documented in section 5.4 confirms the packet-level sequence on firmware **`6251`**, without borrowing BS2's private-proof stage or BeamO's regional feature-tag lists.

### 5.4 Live pairing and initial setup trace (firmware 6251)

A local capture (`4,634` records; `58.21 s` total) documents a complete initial pairing and setup session on a Sleep (`WSM02`) unit reporting **firmware `6251`** (newer than the `6201` firmware package analyzed elsewhere in this document; `bl/hw = 6`, `fw = 6251` in TLV `0x0101`). The setup runs across `25.39 s` ending with host disconnect (`reason=0x16`). All MAC addresses, SSIDs, passwords, keys, account/user identifiers, and timestamps are redacted.

#### Transport and SMP pairing

- **Plaintext WPP over BLE link-layer-encrypted GATT** — **no `WPPS` / TLS 1.3** (zero `0x09BF` SNI preambles and zero TLS record headers).
- The initial CCCD write (`0x000D = 01 00`) returned **`ATT_ERR 0x05` (*Insufficient Authentication*)**, triggering **SMP pairing**:
  - Host `Pairing Request`: `io=0x04`, `oob=0x00`, `authReq=0x2D` (Bonding + MITM + SC + Keypress), `maxKeySize=16`, `initKeys=0x0B`, `respKeys=0x0B`.
  - Device `Pairing Response`: `io=0x03` (NoInputNoOutput → **legacy Just Works**), `authReq=0x01` (Bonding only), `maxKeySize=16`, `initKeys=0x02`, `respKeys=0x03`.
  - After link encryption enabled and key distribution completed, CCCD `0x000D = 01 00` succeeded.
- **ATT handles:** WPP traffic runs on attribute handle **`0x000C`** (Write Request host→device, Notification device→host; CCCD **`0x000D`**). Primary service discovery was cached by the host in this capture, so the 128-bit UUID of handle `0x000C` was not re-queried on the wire.

#### Observed WPP setup sequence (`43` frames on `0x000C`)

| # | Direction | Cmd | TLVs / Result (redacted) |
|---:|---|---:|---|
| 1 | H→D | `0x0101` | `0x012A` (6 B), `0x0976` (`0x01`) |
| 2 | D→H | `0x0101` | `0x0101` (70 B identity, `fw=6251`), `0x012C` (`0x01`) |
| 3 | H↔D | `0x0111` | Empty req → `0x0118` (`reason=1`, user request) |
| 4 | H↔D | `0x0503` | Empty req → `0x0503` (18 B time/timezone reply) |
| 5 | H↔D | `0x0104` | Empty req → empty reply (no stored Wi-Fi settings) |
| 6 | H↔D | `0x0102` | Empty req → **8** × `0x0103` scan entries + empty `0x0100` terminator |
| 7 | H↔D | `0x0103` | `0x0104` (26 B Wi-Fi creds, redacted) → `0x0106` (14 B, **`p_wifi = 0x00` `SUCCESS`**), `0x010A` (7 B) |
| 8 | H↔D | `0x0134` | `0x0135` (37 B), `0x0136` (33 B) → empty `0x0100` ack |
| 9 | H↔D | `0x0502` | `0x0503` (24 B), `0x0513` (33 B) → empty reply |
| 10 | H↔D | `0x0131` | Empty req → `0x0100` error TLV `0x0110` (**`orig_cmd=0x0131`, `err=-3`** unsupported) |
| 11 | H↔D | `0x010D` | **9 × `0x0112` chunks** (`8×63 + 38 = 542` B JSON, no trailing NUL) + empty `0x0100` → empty reply |
| 12 | H↔D | `0x0109` | `0x010D` (`00 00 00 00 00 00`), `0x010E` (`0x01`) → empty reply |
| 13 | H↔D | `0x0113` | Empty req → empty reply (setup complete) |
| 14 | H↔D | `0x0110` | Empty req → empty reply (disconnect) |

No `0x0108` Wi-Fi country, `0x011A` locale, `0x09C3` feature-tag transfer, `0x0118` diagnostic export, `0x0808`, `0x080B`, `0x09B2`, `0x09C1`, or `0x09C2` appeared in this setup.

#### Live-verified `0x010D` session JSON schema (`542` B; synthetic sample data)

This live transfer confirms all five Sleep session wire keys verbatim (`mm`, `ps`, `apnea`, `highfreqsync`, `livezcr`). All identifying, demographic, timestamp, timezone, and session values below are synthetic sample data preserving the exact observed JSON structure and field types.

```json
{
  "status": 0,
  "body": {
    "sessionid": "00000000-0000-0000-0000-000000000000",
    "deviceid": 1000001,
    "sp": {
      "users": [
        {
          "id": 100001,
          "sn": "U1",
          "wt": 75.0,
          "ht": 1.75,
          "agt": 0.0,
          "sx": 0,
          "fm": 131,
          "cr": 1704067200,
          "att": 0,
          "ft": [100, 114, 135],
          "fn": "User",
          "ln": "One",
          "bd": 631152000
        }
      ]
    },
    "ind": {
      "lg": "en_EN",
      "imt": 1,
      "stp": 19,
      "f": 0,
      "g": 10000,
      "mm": false,
      "ps": false,
      "apnea": true,
      "highfreqsync": false,
      "livezcr": false,
      "ft": [2, 1]
    },
    "syp": { "utc": 1704067200, "fwupd": "false" },
    "ctp": { "goff": 0, "dst": 1711846800, "ngoff": 3600 },
    "duration": 900,
    "creation_time": 1704067200
  }
}
```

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

This is a **device upload schema**, not a claim about the customer's downloadable CSV headers. The HTTP body prefix is `action=store&source=1&type=4&sessionid=%s&mac=%s&data=`, emitting `userid` followed by the interval fields (`hr_median`, `rr_median`, and `mcu_temp` are scaled by `÷ 10` formatted as `%d.%d`; `breathing_event_probability`, `apnea_hypopnea_index`, and `afib_proba` are **signed 16-bit integers**, explaining negative raw values). The exact meaning of negative sentinel values remains unresolved. `mcu_temp` is an internal acquisition field, not established as a core-body-temperature measurement.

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
body:     action=fire&sessionid=%s&type=%u&epoch=%ld&userid=%lu&ttl_app=%ld&data=%s

action=fire
sessionid=[REDACTED]
type=[UNRESOLVED EVENT CODE]
epoch=[REDACTED TIMESTAMP]
userid=[REDACTED, OPTIONAL]
ttl_app=[OPTIONAL DURATION]
data=[REDACTED EVENT DATA; defaults to "{}" when empty]
```

## 8. Security objects and TLS

Certificate presence, matching subject/issuer and a valid self-signature do not establish public trust-store acceptance, regional eligibility or possession of a private key. Certificate/key contents are omitted.

| Persistent record | Role in the identified path |
|---|---|
| `0x012C` | 64-byte client signing-key material |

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

The newer devices' Ed25519 approval over **SHA-512 + MAC + challenge** has **not been established** in this Sleep path. The `ed25519` references in `6201` belong to **Picotls client-certificate TLS authentication**, not firmware-image signing. Conversely, the identified digest/CRC checks do not prove that arbitrary modified images would be accepted: a complete installation/trust chain has not been demonstrated.

The `CHKD` magic (`0x43484B44` big-endian) brackets the chunked-update parser (`0x100`-byte chunks), confirming that update/download framing differs from the flat on-disk package representation. The complete streamed envelope remains unresolved.

### 9.3 Bootloader and recovery states

Bootloader version 6 has separate **FIRST BOOT**, **UPDATE BOOT 1**, **UPDATE BOOT 2**, **GOLD BOOT** and ordinary/default boot states. Its code distinguishes external candidate images, CRC validation, internal erase/program operations and fallback/recovery selection.

Two update choices and a gold recovery choice are explicit in its diagnostics. These do not establish that the downloaded package includes three full main applications or that every bank can be replaced through a supported public interface.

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

| Constant | Color used by the status calls |
|---|---|
| `0x0000FF` | Blue |
| `0x00FF00` | Green |
| `0xFF0000` | Red |
| `0x800080` | Purple |
| `0xFFFF00` | Yellow |
| `0xFFFFFF` | White |

In the common helper, **mode 1 is steady** and **mode 2 requests flashing with period 1000 and duty 50**, consistent with nominal **1000 ms / 50%** timing in the controller interface. Hardware register conversion quantizes timing, so this is not a measured guarantee of precisely 500 ms on and 500 ms off.

The lower-level mode dispatcher also supports off and an additional ramp/fade-style configuration. No separate user-visible Sleep status meaning is assigned to that additional mode. Brightness is scaled by controller state; color constants do not establish exact emitted luminance or colorimetry.

#### Sound input

**Sound Sensor** is an audio-input setting. Microphone acquisition, RMS/snoring features and a microphone self-test are present. No embedded sound bank or confirmed speaker/playback path is established. Input-processing code is not evidence of recorded speech uploads or a hidden music/game feature. There is no glyph sheet because this device has no display.

### 10.2 Diagnostics and calibration

Identified diagnostic/control areas include pressure calibration, pump/valve operation, microphone self-test, presence processing, raw/diagnostic record channels, network state and firmware recovery.

A local control path logs a triple-click emptying operation. That establishes a code branch, not a verified user procedure: the precise input source, timing and entry conditions remain unresolved. Diagnostic facilities are not automatically supported consumer controls.

Static firmware analysis of `6201` indicates a **56-command local serial debug shell** with no USB CDC virtual serial driver and no shell-over-WPP capability (earlier `1531` also contains the `shell>` prompt and command table). Physical routing and activation remain **unverified on hardware**.

## 11. Evidence summary

Static analysis supports the behavior described in this report. Packet captures establish the messages exchanged, while device tests establish the observed effects. Conclusions apply to the revisions listed here.

## 12. Remaining questions

Resolved in `6201` / live `6251`:

- **Live Sleep pairing trace (`6251`, section 5.4):** plaintext WPP over SMP legacy Just Works link-layer-encrypted GATT on handle `0x000C` (CCCD `0x000D`), no `WPPS`/TLS 1.3, 14-step setup (`0x0131` → `−3`, `0x010D` `542` B JSON confirming `mm`/`ps`/`apnea`/`highfreqsync`/`livezcr`). The 128-bit UUID for handle `0x000C` remains unconfirmed on the wire because primary service discovery was cached by the host.
- **Upload scaling and signedness (`6201`, section 6.1):** `hr_median`/`rr_median`/`mcu_temp` scaled by `÷ 10`; `breathing_event_probability`, `apnea_hypopnea_index`, and `afib_proba` are signed 16-bit integers.
- **`0x0801..0x080B` dispatch & `0x080B` setting write (section 5.2):** `0x0804`/`0x0805`/`0x080A` return `−1`; `0x080B` writes a zero-extended byte separate from section 4's named settings.
- **`v2/event` POST body format (section 7.3):** `action=fire&sessionid=%s&type=%u&epoch=%ld&userid=%lu&ttl_app=%ld&data=%s` (default `{}`).
- **`1531` vs. `6201` diff & `Ed25519`/`CHKD` scope (sections 2.2 and 9.2):** bootloader rev `4→6`, added HRV/AFib/apnea/`highfreqsync`/`livezcr`/`WUP01`/`ed25519`, TLS-only `Ed25519`, and `CHKD` (`0x43484B44` BE) `0x100`-byte chunk parser.

Still open:

- Exact negative `s16` sentinel/error meanings and which HRV/AFib fields are exposed per account configuration.
- Exact integer `type` codes and end-to-end mapping to IFTTT bed-entry/bed-exit triggers.
- Regional eligibility decision used by the service for medical apnea (server-side policy).
- Route selection and additional settings schemas beyond the live-confirmed `0x010D` JSON keys (`mm`, `ps`, `apnea`, `highfreqsync`, `livezcr`).
- Complete streamed-update envelope and any additional installation/signature policy.
- Exact Kinetis-family MCU part number, physical debug-pad routing, and hardware verification of serial shell access.

These gaps are not filled by assuming that another Withings model's commands, credentials, graphics or update policy apply unchanged.
