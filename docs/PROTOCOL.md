# Withings BLE / WPP: Protocol Discovery, Analysis, and Reproduction Guide

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

> **Community research report · Updated 11 December 2026**\
> **Status:** Experimental, partially decoded; reproducible observations and open questions  
> **Reference devices:** Withings Body Scan 2, BeamO (two units, advertised suffixes A8 and C8), BPM Connect, and BPM Vision (WPM08)\
> **Code license:** MIT License (see [License](#license-and-disclaimer))  
> **Scope:** Local BLE communications. Wi-Fi provisioning is analyzed **offline only**; the independent provisioning implementation deliberately does not configure Wi-Fi or contact Withings servers.

## Contents

1. [Purpose and results](#1-purpose-and-results)
2. [Ethics, scope, and experimental conditions](#2-ethics-scope-and-experimental-conditions)
3. [Tools, captures, and repeatable methodology](#3-tools-captures-and-repeatable-methodology)
4. [BLE discovery and transport](#4-ble-discovery-and-transport)
5. [WPP framing and conversation reconstruction](#5-wpp-framing-and-conversation-reconstruction)
6. [Identification and device metadata](#6-identification-and-device-metadata)
7. [Authentication and pairing](#7-authentication-and-pairing)
8. [Ownership and BLE-only provisioning](#8-ownership-and-ble-only-provisioning)
9. [Users, feature configuration, and experiments](#9-users-feature-configuration-and-experiments)
10. [Wi-Fi setup: passive documentation](#10-wi-fi-setup-passive-documentation)
11. [Measurement inventory, transfer, and associated data](#11-measurement-inventory-transfer-and-associated-data)
12. [Download cursors, record selection, and resumption](#12-download-cursors-record-selection-and-resumption)
13. [Command and TLV reference](#13-command-and-tlv-reference)
14. [How to reproduce and extend the research](#14-how-to-reproduce-and-extend-the-research)
15. [Open questions and contribution roadmap](#15-open-questions-and-contribution-roadmap)
16. [License and disclaimer](#license-and-disclaimer)

---

## 1. Purpose and results

This report documents an educational investigation into the **Withings proprietary protocol (WPP)** carried over Bluetooth Low Energy. Its purpose is to help device owners and researchers understand the observable interface, independently inspect their own measurements, reproduce documented **local** BLE exchanges, and extend the decoding work without starting from scratch.

### Demonstrated outcomes

- Captured and decoded portions of official-app discovery, pairing, ownership installation, configuration, and measurement exchanges using Apple PacketLogger.
- Independently provisioned a BPM Vision using **locally generated owner credentials** and BLE-only communication. Three configured users appeared and ordinary blood-pressure operation worked in the experiment.
- Experimentally enabled BPM Vision ECG/AFib functionality by applying feature `27` in the primary device feature list and global/per-user secondary feature configuration. This observation **does not establish medical validation, regulatory authorization, or which individual setting is necessary**.
- Built a **BeamO Explorer** implementation capable of retrieving measurements and associated ECG waveforms and stethoscope audio recordings over BLE. The supplied BeamO Explorer implementation now establishes the pending-signal FIFO retrieval and acknowledgment protocol, including the `0x0147`/`0x0148` exchange, binary layouts, and parent-session association; see §11–12.
- Verified, in prior offline capture analysis, an existing-association `0x0128` SHA-1 challenge-response against three BeamO exchanges using the matching device-specific KL and MAC representation. Two BeamO units require separate key contexts.
- Compared successful BPM Vision Wi-Fi setup with unsuccessful BeamO setup and identified Wi-Fi status `0x02` as **authentication failure** (confirmed by the official app). Codes `0x03` and `0x05` remain **unknown Wi-Fi setup failures**.

### Evidence vocabulary

| Label | Meaning |
|---|---|
| **Captured** | Packet bytes, timing, or ordering seen in a named capture |
| **Experimentally tested** | Observed working behavior from a controlled local experiment |
| **App-confirmed** | The official app explicitly displayed the outcome |
| **Externally documented** | Published by another reverse-engineering project; applicability may differ by model |
| **Inferred** | Plausible interpretation not yet independently verified |
| **Unknown** | Structure or meaning not established |

Do not turn an inference into a protocol constant. In particular, a value's presence in a packet is not proof of its purpose.

## 2. Ethics, scope, and experimental conditions

This was an educational interoperability experiment conducted with devices under the researcher's control. Devices were not modified, jailbroken, or subjected to firmware patching. No encryption mechanisms were defeated or bypassed.

Authentication experiments used two distinct categories of cryptographic material.

Body Scan 2 authentication experiments used valid, pre-existing authentication material associated with the test device, including an account-specific TLS certificate. Credential values and acquisition methods are outside the scope of this publication. All independent authentication experiments were performed locally over BLE.

All independent BLE communication, TLS negotiation, authentication, and measurement retrieval were performed locally, without using Withings cloud services or developer APIs.

The experiments demonstrated successful authentication and retrieval of stored measurements. Initial pairing and provisioning of a Body Scan 2 using independently generated credentials have not yet been investigated. Consequently, compatibility with randomly generated keys remains unverified.

The official Withings application was used separately to observe normal device behavior and validate retrieved measurements.
At the conclusion of the experiments, devices were **restored to factory condition and re-provisioned according to Withings requirements**. Experimental changes should not be interpreted as an endorsed configuration or a statement about clinical accuracy.

**Sensitive data:** Packet captures can contain MAC addresses, owner/user IDs, association keys, Wi-Fi SSIDs/passwords, names, and health measurements. Publish sanitized examples only; do not publish raw private captures or secret-bearing TLVs. The private analyzer mode is for local examination, not public distribution.

## 3. Tools, captures, and repeatable methodology

### Equipment and software

- macOS with Apple **Bluetooth PacketLogger** for `.pklg` captures; Wireshark for packet inspection.
- Python scripts for PacketLogger decoding, WPP framing, and experimental BLE interaction (using `bleak` where appropriate).
- Official Withings mobile app for baseline captures and user-visible outcome verification.
- BLE scanner for advertisements and GATT inventory.
- Local device data (including Withings CoreData/SQLite) used **only as an independent comparison source**, not as proof that a field was present on the wire.
- BeamO Explorer as the existing working measurement, ECG, and stethoscope retrieval reference implementation.

### Reference capture set

| Capture | Role |
|---|---|
| `BPM Vision-pairing.pklg` | Original BPM Vision BLE setup, without Wi-Fi credential stage |
| `BPM_Vision-pairing.wifi.pklg` | Full official-app pairing including Wi-Fi setup |
| `beamo-setup(1).pklg` | BeamO setup with multiple Wi-Fi attempts and differing status codes |
| `BeamO(1).pklg` | Large BeamO session, dominated by measurement/data transfer |
| `BeamO.pklg - (null)(1).pklg` | Shorter BeamO identification/connection trace containing `0x0128` |

Record numbers cited below are from prior analysis of these specific files, not stable protocol identifiers. Re-run decoding and confirm handle/direction when porting to another parser.

### Suggested evidence workflow

1. Capture **advertising**, initial connection, GATT discovery, authentication, and one known measurement download.
2. Save the untouched `.pklg` and record device model, app version, firmware **as shown by the device**, and observed measurement timestamp/value separately.
3. Parse HCI records, reassemble ACL/L2CAP, decode ATT, then decode WPP. **Do not skip any layer.**
4. Correlate WPP requests and responses by connection, direction, command, timestamp, and termination markers.
5. Compare one variable at a time across captures; annotate every decoded field with its source bytes and record range.
6. Validate measurement selectors and transfer cursors with **at least two records**, then test interrupted/resumed downloads.
7. Redact identifiers, credentials, network names, and health data before sharing.

## 4. BLE discovery and transport

Observed Withings-specific GATT identifiers:

```text
Service:        00000000-0000-5749-5448-494E47530000
Characteristic: 00000004-0000-5749-5448-494E47530000
```

The characteristic carries WPP requests/responses using ATT writes and notifications/indications as applicable. Confirm characteristic properties and notification setup for each model; a characteristic UUID alone does not describe every connection's behavior.

Unassociated advertisements have been observed with service data under UUID `0xFD77`. The device name convention `BeamO A8`, `BeamO C8`, and `BPM Vision 2E` matches the **last byte of each respective MAC** in the observed devices. This is a supported naming pattern, **not** proof that every Withings product follows it or that the name cannot change.

Distinguish: BLE hardware MAC, CoreBluetooth peripheral UUID, Withings cloud/device ID, Withings account ID (encoded in WPP TLV `0x0135`), and per-user IDs. These are **not interchangeable**.

## 5. WPP framing and conversation reconstruction

### Envelope and TLVs

```text
WPP:  01 | command:uint16_be | payload_length:uint16_be | payload
TLV:       type:uint16_be | value_length:uint16_be   | value bytes
```

For example, a global secondary configuration request observed on BPM Vision is structurally:

```text
01 09 C3 00 0C  01 45 00 04 00 00 00 00  01 00 00 00
|  command length |  TLV target ID (global)  |  end/status TLV
```

The same numeric identifier can appear as a **command** and as a **TLV type** with different meanings: e.g. command `0x09C3` is secondary configuration; TLV `0x09C3` appears in negotiation replies. Likewise, command `0x0100` (general error, now also live-observed on BeamO) is distinct from an empty TLV `0x0100` used as a marker.

### Fragmentation is layered

1. HCI ACL fragmentation.
2. L2CAP/ATT reassembly.
3. Individual WPP frames and TLVs.
4. **Logical WPP conversation** reconstruction: multiple frames may form one large response/configuration (notably `0x010D`). An empty `0x0100` TLV may mark completion of a multi-frame response, as documented by `withings-local`.

A parser that decodes each ATT value independently can produce incomplete JSON, false command matches, or missing binary transfers. Preserve raw fragments and source record IDs even after successful reassembly.

### Protocol-level errors

The external `withings-local` documentation describes command `0x0100`, TLV `0x0110`, containing an original command identifier and a signed error value. Published examples include `-2` busy, `-3` unsupported, `-4` rejected, `-5` unauthenticated, `-8` invalid arguments, and `-9` arguments not set. These are **not** the same namespace as Wi-Fi status bytes in `0x0106`.

## 6. Identification and device metadata

Command `0x0101` probes device identity. Captured identification responses include TLV `0x0101` and, in observed sessions, `0x012C`. The `withings-local` protocol documentation describes a length-prefixed identity structure including VID/PID, name, MAC, a distinct device-reported secret, hardware/manufacturer data, bootloader, main firmware, and rescue revision. Validate offsets against each device's actual payload rather than assuming the layout is universal.

For BPM Vision, the captured identification payload contained main firmware **221** (`00 00 00 DD`, big-endian), consistent with the independently observed version. The separately reported **FW2 `1.0.1` was not identified in the analyzed BLE messages**; it must not be injected into an extracted configuration. Likewise, do not copy device IDs from a local database and claim they were extracted from BLE unless a specific message and byte offset establish that.

**Reproduction:** decode the entire length-prefixed identity payload, assert no unexplained trailing bytes where possible, and annotate firmware fields by source TLV and offset. Search for secondary firmware in binary encodings as well as ASCII, but label any candidate unverified until its field boundaries are established.

## 7. Authentication and pairing

### Existing-association challenge: `0x0128`

An already-associated device can issue a probe challenge (`0x0128`; observed TLVs include `0x0122`, `0x0123`, and `0x012A`). The externally documented and previously offline-verified response is:

```python
import hashlib
response = hashlib.sha1(
    device_challenge + mac_ascii + kl_ascii
).digest()
```

- `device_challenge`: 16 raw bytes from the device.
- `mac_ascii`: exact lowercase ASCII MAC representation as supplied by the device (including separators).
- `kl_ascii`: device-specific 32-byte ASCII association key.
- Response: 20-byte SHA-1 digest.

Prior offline analysis reported byte-for-byte matches on three captured BeamO exchanges. **BeamO A8 and C8 are separate hardware identities with separate KLs**; a mismatch obtained with the other device's key does not disprove the algorithm. The app also supplies a challenge to the device, but the reciprocal verification exchange still merits its own explicit byte-level test.

**Security interpretation:** this is a documented authentication mechanism using an existing association key, not a claim that SHA-1 or encryption was broken. Never replay an old digest in place of calculating the response to a fresh challenge.

### Initial-setup device proof and firmware negotiation

These are separate from the KL-based `0x0128` exchange.

The firmware-backed device-proof paths on Body Scan 2, BeamO and BPM Vision use **Ed25519 over `host_challenge || device_random_32`**, with signing material read from persistent record `0x012C`. This persistent record is not wire TLV `0x012C`. The individual device's private signing material is not supplied by the distributed firmware image.

For the 32-byte host-challenge form:

| TLV | Value layout | Value length |
|---|---|---:|
| `0x09C2`, request | `20` followed by 32 host-challenge bytes | 33 |
| `0x09C3`, response | Host length + host bytes + device length + 32 device bytes + four-byte metadata | 70 |
| `0x09C4`, response | `40` followed by 64 signature bytes | 65 |
| `0x0100`, response | Empty completion marker | 0 |

Prefixes `20` and `40` above are hexadecimal length bytes. Neither the prefixes nor the four-byte metadata belong to the identified signed message. Including TLV headers, the complete response payload is 147 bytes; the five-byte WPP header makes a **152-byte frame**. The metadata value `0x00000807` is identified in these response paths; its complete interpretation remains unresolved. Do not conflate the metadata field with an upstream method identifier merely because their numeric values match.

The completion marker is a TLV inside `0x09B2`, not command `0x0100`. Likewise, response TLV `0x09C3` is not feature-configuration command `0x09C3`.

`0x09C1` is a **secure firmware-update negotiation**, separate from device proof. Its identified response carries TLV `0x0961` with observed byte `01`, and TLV `0x09D3` containing a length byte `20` plus a 32-byte fresh update challenge (**33 value bytes**). The full semantics of every mode/status value are not established.

### Firmware approval: distinct from device proof

The identified newer update verifiers on Body Scan 2, BeamO and BPM Vision verify a 64-byte Ed25519 signature over:

```text
firmware_sha512_binary_64 || device_mac_binary_6 || fresh_update_challenge_32
```

This is a **102-byte message**, not the firmware file or its hexadecimal hash text. The embedded public update-verification key has a different role from the device's private proof-signing material and the BLE TLS access credential. A valid file checksum alone does not establish approval, and an approval from another device/challenge does not authorize the new context. Firmware download negotiation and image installation remain distinct stages.

This is model/firmware-specific evidence, not a declaration that all older Withings devices use this mechanism. Body Smart's observed error response below remains a separate finding. See the consolidated [Body Scan 2](BODY_SCAN_2.md), [BeamO](BEAMO.md) and [BPM Vision](BPM_VISION.md) references for evidence, address maps and limits. Secrets and identifying message contents are omitted.

The documented BPM Vision Wi-Fi setup includes three proof stages; the independent BLE-only provisioning path used two. Firmware-backed signing semantics are now established, while the necessity of every repeated stage remains unresolved.

### Body Scan 2: TLS-protected WPP authentication

Body Scan 2 differs from the other investigated devices by establishing a TLS-protected communication channel over BLE before performing authenticated WPP operations.

The observed connection has the following properties:

- The scale operates as the TLS client.
- The local BLE application operates as the TLS server.
- TLS 1.3 is negotiated.
- The negotiated cipher suite is `TLS_CHACHA20_POLY1305_SHA256`.
- Authentication uses an existing account-specific Ed25519 certificate.
- WPP commands are exchanged inside the established TLS session.

#### Factory-reset authentication

An existing, valid account-specific certificate was successfully used to establish an authenticated TLS connection with a Body Scan 2 after a complete factory reset.

The scale had not yet been re-associated with its previous account.

This demonstrates that successful TLS authentication does not necessarily require the scale to retain its previous account association.

The experiment was conducted entirely through local BLE communication without contacting manufacturer-operated services.

#### Certificate validation

A reconstructed certificate using mismatched signing material was rejected during TLS negotiation with a `bad_certificate` alert.

This establishes that the device performs certificate validation, but does not identify the complete validation policy.

In particular, the experiment does not establish whether the device validates a trusted issuer, a particular public key, certificate properties, or some combination of these.

#### Limitations

These results demonstrate authentication using an existing valid certificate. They do not establish that independently generated certificates can be used for initial provisioning.

The requirements for establishing a completely new account association remain unresolved.

See [Body Scan 2 TLS Authentication](BODY_SCAN_2.md) for additional experimental details.

### Cross-device authentication observations

The investigated Withings devices share WPP framing and several provisioning commands, but their observed authentication sequences are not identical.

| Device | Transport security | `0x0128` | `0x09B2` | `0x09C1` |
|---|---|---|---|---|
| BPM Connect | WPP over BLE | Observed; error `−6` during repeated pairing attempts | Not observed | Not observed |
| Body Smart | WPP over BLE | Not established | Observed | Error `−3`; provisioning continued |
| BeamO | WPP over BLE | Observed | Observed | Successful response |
| BPM Vision | WPP over BLE | Observed | Observed | Successful response |
| Body Scan 2 | WPP inside TLS 1.3 over BLE | Successful after TLS authentication | Observed separately after TLS; device-proof path established | Firmware-established secure-update negotiation |

Transport distinction: Devices may share WPP command identifiers and logical operations without sharing the same authentication or transport-security mechanisms. Body Scan 2 requires a TLS-protected channel for the observed authenticated exchanges. The absence of a command from a particular capture does not establish that the device does not support it.

#### Body Smart

During initial provisioning, Body Smart returned error `−3` in response to an empty `0x09C1` request. The provisioning sequence continued afterward.

BeamO and BPM Vision instead returned TLVs `0x0961` and `0x09D3` in their captured `0x09C1` exchanges.

This demonstrates a device-specific difference in observed behavior. It does not establish whether the difference is attributable to firmware, device capabilities, or association state.

#### BPM Connect

Repeated BPM Connect pairing attempts included a `0x0128` challenge/response exchange. The device returned error `−6` following the host authentication response.

A subsequent `0x0110` command received error `−5`.

Both responses were prompt. The official application remained on its configuration screen until a later application-level timeout. The cause of error `−6` remains unresolved.

In a later connection from the longer capture, BPM Connect successfully completed provisioning without a visible repeat of `0x0128` on that connection.

#### Interpretation

These observations establish differences in captured authentication behavior, not distinct formal WPP protocol versions.

The presence or absence of a particular command may depend on device firmware, association state, and provisioning workflow. A command not observed in a capture must not automatically be classified as unsupported.

Detailed command structures and captured error responses are documented in `docs/COMMAND_REFERENCE.md`.

## 8. Ownership and BLE-only provisioning

### `0x0134`: association-key installation

Ownership installation supplies the Withings account ID, KL, and advertiser key.

The captured `0x0134` request contains two TLVs:

| TLV | Length | Description |
|---|---:|---|
| `0x0135` | 37 bytes | Four-byte big-endian account ID, one-byte KL length, and 32-byte ASCII KL |
| `0x0136` | 33 bytes | One-byte advertiser-key length and 32-byte ASCII advertiser key |

The account ID is distinct from the user ID and physical device ID. These identifiers must not be used interchangeably.

In independent BLE-only provisioning experiments, fresh identifiers and credentials were generated rather than reusing credentials from an official account. The installation was followed by further negotiation and configuration.

For sanitized captures, maintain separate mappings for Withings account IDs, per-user IDs, and device IDs. Replace each original identifier consistently wherever it appears, preserving repeated references within its identifier category. Do not infer relationships between identifiers merely because their numeric values happen to match. Target `0` remains `0`; its inspected BeamO role is Guest, not an automatically inherited global default.

The detailed binary layouts are documented in `docs/COMMAND_REFERENCE.md`.

### Working BLE-only sequence

```text
BLE discovery/connect
  → 0x0101 identification
  → 0x09B2 challenge/negotiation
  → 0x09C1 negotiation continuation
  → 0x0134 account ID + KL + advertiser key
  → 0x09B2 post-ownership negotiation
  → 0x010D primary JSON configuration
  → 0x0108 Wi-Fi country
  → 0x011A language
  → 0x09C3 target-specific secondary settings
  → 0x0112 / 0x0113 / 0x0110 finalization (verify exact order per script/capture)
```

This is a description of the **observed working experimental path**, not a universal setup recipe for every model or firmware. The independent runner deliberately **does not send `0x0102` Wi-Fi scans, `0x0103` Wi-Fi credentials, or other Wi-Fi provisioning operations**. It does not call Withings APIs or contact vendor servers.

### Cross-device provisioning observations

Additional observations involving Body Smart, BeamO, and Body Scan 2 indicate that these devices share several logical provisioning stages.

The observed processes include:

1. Device identification and initial communication establishment.
2. Authentication or initial security negotiation.
3. Account association and installation of association credentials.
4. Additional authentication or negotiation following association.
5. Transfer of user/session configuration.
6. Application of device-specific and user-specific settings.
7. Display and feature configuration, where supported.
8. Setup completion.

The exact ordering, command availability, and encoding differ between device families.

Body Smart provides evidence that account association and subsequent session configuration are separate operations. Additional user-specific and display configuration can follow the session transfer.

Body Scan 2 performs its observed WPP exchanges inside TLS, whereas the investigated Body Smart and BeamO exchanges use the standard WPP-over-BLE transport.

The shared logical stages suggest a common provisioning architecture, but do not establish identical binary serialization or interchangeable authentication credentials.

The relationship between local provisioning and any manufacturer-operated infrastructure has not been independently established.

## 9. Users, feature configuration, and experiments

### Primary configuration: `0x010D`

Command 0x010D is used for transferring session and configuration data. JSON-encoded content has been verified in at least one device-specific implementation, including structures containing body.ind and body.sp.users. However, the command should be understood as a logical configuration-transfer mechanism rather than a universally JSON-encoded operation. The encoding and content must be verified independently for each device family.

Observed fields include:

```json
{
  "body": {
    "ind": { "stp": 51, "lg": "en_EN", "mit": 60, "mcr": 1, "ft": [57, 83, 84, 85, 106, 107] },
    "sp": {
      "users": [
        { "id": 100001, "sn": "USER", "wt": 70.0, "ht": 1.75, "agt": 40, "sx": 0, "fm": 3, "att": 0, "ft": [100, 105], "fn": "Example" }
      ]
    }
  }
}
```

**Illustrative schema only:** values above are sanitized examples, not a captured message or recommended configuration. Other captured fields include `cr`, `syp.utc`, `syp.fwupd`, `duration`, and `creation_time`. Preserve unknown fields verbatim during analysis rather than deleting them or assigning speculative meanings.

### PacketLogger-validated `0x010D` logical transfer framing (24 October 2026)

**Evidence:** PacketLogger Analyzer v1.1 output for a BPM Vision Wi-Fi provisioning capture and `beamo-setup(1).pklg`. This section describes observed **on-wire framing**; it does not establish that every firmware uses the same transfer format or that all reconstructed content is JSON.

A configuration transfer consists of multiple **independently framed WPP `0x010D` messages**, each carrying a `0x0112` TLV, followed by a `0x010D` message containing an empty `0x0100` TLV and a device acknowledgment using command `0x010D` with a zero-length payload. These messages are **application-level chunks**, not L2CAP fragments.

```text
WPP frame: 01 | command BE16 | payload_length BE16 | TLVs...
Data:      01 01 0D 00 44 | 01 12 00 40 | [64-byte TLV value]
Terminator:01 01 0D 00 04 | 01 00 00 00
Reply:     01 01 0D 00 00
```

In the analyzed captures, each `0x0112` TLV value starts with a **one-byte content-length prefix**, followed by that number of content bytes. Thus a 64-byte TLV value holds 63 content bytes. A decoder should validate that the prefix agrees with the remaining value length before appending content. Concatenate content bytes **in capture order**, scoped to the connection handle and direction; finalize on the empty `0x0100` terminator and associate the subsequent device response. Preserve individual frames and record numbers alongside the reconstructed logical transfer.

| Capture | Handle | Data chunks | Wire TLV bytes | Assembled content | Terminator | Device acknowledgment | JSON status |
|---|---|---:|---:|---:|---|---|---|
| BPM Vision Wi-Fi provisioning | `0x0058` | 11 | 642 | **631 bytes** | Record 4113 | Record 4168 | Valid JSON in private reconstruction |
| BeamO provisioning (`beamo-setup(1).pklg`) | `0x005E` | 6 | 350 | **344 bytes** | Record 7142 | Record 7151 | Not validated in that public analyzer report; validated by later private reconstruction |

**Numbering convention:** analyzer record indices here start at 0. The newer BeamO study uses Wireshark frame numbers starting at 1; for the same capture, Wireshark frame = analyzer record + 1.

BPM Vision's data-bearing messages span records **4064–4107**; BeamO's span **7122–7140**. The first BPM Vision TLV has length 64 and the final one length 2. BeamO's six TLV lengths are 64, 64, 64, 64, 64, and 30. These lengths are **TLV value lengths**, including the one-byte prefix; they must not be mistaken for JSON/content lengths.

**Important distinctions and limitations:**

- The BPM Vision reconstruction was checked as valid JSON in a private analysis. The public redacted analyzer report alone does not expose or independently prove that JSON structure.
- The original public BeamO analyzer report established aggregation and acknowledgment only (`json_valid: null`). A later private reconstruction successfully parsed the length-stripped content as JSON; non-sensitive excerpts and regional comparisons are published in [BeamO consolidated reference](BEAMO.md). Public redaction still does not expose reconstructed content.
- A response establishes that an acknowledgment was observed; it does not alone prove that every configuration setting took effect.
- PacketLogger record numbers are local to each capture, not protocol sequence numbers. Transport-reassembly warnings elsewhere in a capture should be retained and investigated, not silently discarded.
- Keep raw captures, Wi-Fi credentials, owner/user identifiers, authentication keys, and unredacted configuration payloads out of the public repository.

See [`docs/examples/BEAMO_PROVISIONING.md`](examples/BEAMO_PROVISIONING.md) for the BeamO record-by-record example and `tools/packetlogger/README.md` for analyzer usage.

### Configuration transfer and application

A completed configuration transfer should be distinguished from the application of individual settings.

The following operations may occur separately:

- Transfer of account and user/session information.
- Installation or modification of device feature settings.
- Application of per-user feature settings.
- Configuration of available display screens.
- Completion of the provisioning session.

Body Smart observations demonstrate that display configuration can occur separately from the main session transfer.

A successful transfer acknowledgment establishes that the device accepted the corresponding exchange. It does not, by itself, establish that every supplied setting became active.

The binary representation of display configuration and the mapping of individual screen identifiers to user-visible functions remain under investigation.

### Secondary configuration: `0x09C3`

- TLV `0x0145`: four-byte big-endian target ID (`0` = Guest in BeamO firmware 781; nonzero = user ID; other models require independent verification).
- TLV `0x09D5`: observed feature setting represented as eight zero bytes, two-byte big-endian feature ID, two-byte big-endian value.
- TLV `0x0100`: observed empty marker/status.

Primary `ind.ft`, any per-user `users[].ft`, and secondary target-specific `0x09D5` settings are **distinct layers**. The newly decoded BeamO session documents contain `ind.ft` but no named-user JSON `ft`; per-profile values arrive later in WPP records. No generic device-default/user-override merge rule has been established.

### Experimentally observed feature behavior

The historical observations below are supplemented by the app-name and firmware mappings that follow. Do not transfer BeamO meanings to a different model without independent evidence.

| Observation | Evidence and limitation |
|---|---|
| BPM Vision feature `27` | Enabling in `ind.ft` and global/per-user `0x09D5` corresponded to working ECG and AFib detection in the experiment; individual necessity not isolated |
| BeamO features `12`, `15`, `27` | Now named ECG Requires Review, SpO2 Medical and ECG SW2. Tag 12 hides waveform/results while recording (owner-observed); it is not ECG authorization. See the firmware-qualified map below. |
| BeamO features `57`, `81`, `82`, `83`–`85`, `133`, `134` | Feature labels are identified; labels and firmware execution support are distinct. See below. |

### BeamO feature IDs and firmware behavior

Feature labels, retained device settings and activation behavior are distinct. A label alone does not establish firmware support or user eligibility.

| ID | Feature label | BeamO qualification |
|---|---|---|
| 3 / 15 | SpO2 Non-Medical / SpO2 Medical | Tag 3 takes precedence when present; otherwise tag 15 is checked |
| 4 / 27 | ECG SW1 / ECG SW2 | Legacy/newer ECG algorithm paths; activation precedence differs by consumer |
| 12 | ECG Requires Review | Owner-observed: records ECG while hiding waveform and results; not the ECG authorization switch |
| 49 | Eyes-Closed Mode | Accepted by firmware 781; no BeamO-specific consumer established |
| 57 | How to Use | Tutorial/help feature |
| 80 | ECG No Library | Basic ECG activation/fallback mode |
| 81 | Body Temperature | Temperature activation |
| 82 | Heart Respiratory Sounds | Stethoscope recording activation |
| 83 / 84 / 85 | Share Healthcare Professional / Share Family / Share Device | App-level sharing features |
| 133 / 134 | StethoMe medical / eMurmur medical | Medical stethoscope-analysis labels; exact execution/activation paths unresolved |

Firmware 781's inspected per-profile filter accepts only **3, 12, 15, 27, 49, 80, 81 and 82**. An acknowledgment does not prove that unsupported IDs were retained. A selected user's missing tag does not inherit Guest's value; missing and explicitly off are distinct states. The device-level `body.ind.ft` list is not a proven firmware default/override mechanism.

See [BeamO consolidated reference](BEAMO.md) for capture comparisons, profile-specific settings, precedence rules, firmware addresses and evidence limitations.

Device functionality obtained experimentally is **not evidence of clinical safety, regulatory approval, or equivalent firmware behavior**.

## 10. Wi-Fi setup: passive documentation

Wi-Fi was examined **only in official-app captures** to complete the protocol record. The independent BLE runner must not execute these operations.

| Command/TLV | Observed function |
|---|---|
| Command `0x0102` | Wi-Fi network discovery request; responses contain repeated TLV `0x0103` network entries |
| Command `0x0103`, TLV `0x0104` | SSID/password submission; observed format: one-byte SSID length + SSID + one-byte password length + password |
| Command `0x0103` response, TLVs `0x0106`, `0x010A` | Network/setup result and additional device/network information; most internal fields not established |
| Command `0x0109`, TLVs `0x010D`, `0x010E` | Additional post-Wi-Fi operation; exact purpose unresolved |

**Observed first byte of TLV `0x0106`:**

| Code | Interpretation | Evidence |
|---|---|---|
| `0x00` | Wi-Fi setup success | Successful BPM Vision official-app pairing |
| `0x02` | **Wi-Fi authentication failure** | BeamO capture with empty password on a password-protected network; **official app explicitly displayed authentication failure** |
| `0x03` | Unknown Wi-Fi setup failure | BeamO with correct credentials, client blocked in UniFi |
| `0x05` | Unknown Wi-Fi setup failure | BeamO with correct credentials, client blocked in UniFi |

The later BeamO attempts used **the same SSID and password bytes** as the successful BPM Vision attempt. The BeamO was blocked using UniFi's **client → Block** control, which reportedly prevented LAN and internet traffic. This does **not** establish whether `0x03` or `0x05` specifically means DNS, IP configuration, or cloud-server failure. The device may perform its own network exchange during official setup, but BLE captures alone do not prove its remote destination or transaction semantics.

## 11. Measurement inventory, transfer, and associated data

This chapter is derived from the supplied BeamO Explorer Swift implementation (`BeamOBluetooth.swift`, `BeamOMeasurements.swift`, `BeamOSignalDownload.swift`, `BeamOECGView.swift`, `BeamOAudioWaveformView.swift`, and related persistence code) and **32 actual recovered binary signal payloads** in a local BeamO SQLite archive. The Swift source documents a working implementation; behavior of other firmware or device families remains to be verified.

### 11.1 Stored numeric measurements (`0x010F`)

To retrieve the inventory, send WPP command `0x010F` containing TLV `0x0114`, value `01 00` (GET_ALL as implemented). The response is a series of TLVs:

| TLV | Meaning in the implementation |
|---|---|
| `0x0116` | Starts a measurement/session record |
| `0x0117` | Numeric measurement belonging to the current session |
| `0x0993` | One-byte stethoscope recording-position metadata, associated with current session |
| `0x0100` | Logical response terminator |

For inventory `0x0116`, the code reads a four-byte big-endian user ID at offsets **6–9** and a four-byte big-endian parent/session ID from the **last four bytes**. This is a separate `0x0116` layout from the 23-byte signal metadata described below; **interpret TLVs in their command context**.

A numeric `0x0117` is eight bytes: signed BE `int32` mantissa at 0–3, BE `uint16` measurement type at 4–5, and signed BE `int16` base-10 exponent at 6–7. Value = mantissa × 10^exponent. Preserve the raw bytes and unknown type codes; do not synthesize missing results.

#### Body Scan 2: locally authenticated TLS/WPP measurement retrieval (October 2026)

**Evidence: experimentally tested on one Body Scan 2 (model 19); not yet established as universal across models or firmware.**

A local BLE client connected to the Withings service `00000000-0000-5749-5448-494e47530000`, using characteristic `00000005-0000-5749-5448-494e47530000` for the observed session. After a device-specific pre-TLS initialization, the device initiated a TLS handshake and the local client operated as the TLS server. The negotiated connection was TLS 1.3 with `TLS_CHACHA20_POLY1305_SHA256`.

Inside TLS, the existing-association WPP exchange succeeded: identification/probe `0x0101`, challenge `0x0128`, challenge response, and an authenticated `0x0101` response. Authentication used valid, pre-existing device credentials. No Withings cloud API, developer API, or remote authentication service was used for this independent BLE experiment. Credential acquisition, provenance, storage location, and values are deliberately outside the published scope. The separate official-app synchronization used for validation is not represented as an offline app operation.

The following authenticated requests were sent (WPP framing and 16-bit fields are big-endian):

| Operation | WPP bytes | Observation |
| --- | --- | --- |
| GET_STATE | `01 01 0F 00 06 01 14 00 02 00 00` | `0x010F` reply containing `0x0114` and `0x0115` |
| GET_ALL | `01 01 0F 00 06 01 14 00 02 01 00` | Multi-frame `0x010F` measurement transfer |

The GET_ALL response contained repeated `0x0116` session/group metadata, `0x0117` numeric measurement values, `0x0993` attributes, and other observed TLVs (`0x012B`, `0x0149`, `0x014A`, `0x09B9`). An empty `0x0100` TLV was observed at the end of the transfer. The presence of these fields is confirmed; their meaning may depend on device and context. The scale returned decoded weight `104.143 kg` in the test session, and additional body composition, segmental, bioimpedance, and cardiovascular values. Do not infer proprietary type labels from numerical magnitude alone.

The independently retrieved values were compared with local SQLite records after the official application synchronized the same session, including matching numerical values. The independent client did **not** send an explicit measurement acknowledgment, deletion, or sync-completion command. This does not prove that GET_ALL is free of all persistent side effects.



### 11.2 Stored binary signals: pending FIFO (`0x0147`)

The BeamO Explorer implementation requests the **head of the pending signal queue**, without a signal-ID selector:

```text
01 01 47 00 00      # WPP command 0x0147, zero-length payload
```

A logical signal response may span multiple WPP frames and BLE notifications. The signal assembler recognizes:

| TLV | Value length | Interpretation / verified offset |
|---|---:|---|
| `0x0116` | 23 | Signal ID: BE `uint32` at offset 0; parent measurement/session ID: BE `uint32` at offset 19; remaining 15 bytes not fully decoded |
| `0x0143` | 8 | Opaque binary signal descriptor (also sent back during ACK) |
| `0x0146` | 12 | Signal header; expected binary payload length: BE `uint32` at offset 4 |
| `0x0144` | Variable | First byte is chunk length; remaining bytes are waveform payload; require `length_byte == TLV_value_length - 1` |
| `0x0100` | 0 | Logical transfer termination; if no signal metadata/data preceded it, pending queue is empty |

The assembler rejects inconsistent repeated headers, malformed chunks, payloads exceeding the expected length, and a completed transfer with mismatched length. The implementation imposes a **64 MiB** upper bound as a client safety limit, not a demonstrated protocol maximum.

### 11.3 Acknowledgment and advancement (`0x0148`)

After a complete signal has been durably saved, automatic synchronization sends:

```text
Command 0x0148
    TLV 0x0145: 4-byte big-endian signal ID
    TLV 0x0143: 8-byte descriptor, exactly as received
```

The application waits for the `0x0148` response before retrieving the next signal. This is the observed **pending-queue advancement operation**. It is not a transmitted numeric index or byte offset. The actual internal pointer and whether acknowledged recordings are deleted, archived, or merely marked as transferred are unknown.

The supplied `BeamOSignalDownload.swift` assembler is intentionally **read-only** and explicitly does **not** send `0x0148`; the **separate automatic-sync path** in `BeamOBluetooth.swift` does send it after successful persistence. This difference is crucial for replicators: a read-only downloader can inspect the pending head without advancing the FIFO, but cannot iterate the entire pending queue using that mode alone.

**Data-loss precaution:** the client writes each signal to an exclusively created file, calls `fsync`, reads it back, checks byte-for-byte equality, calculates SHA-256, and records it in SQLite before ACK. A future implementation should preserve this ordering and consider ACK a state-changing operation.

### 11.4 Linking recordings to measurements

The signal `0x0116` metadata's `parentID` (bytes 19–22) links to the inventory `0x0116` session ID (last four bytes). **This is an explicit identifier relationship, not a timestamp or transfer-order guess.** A signal can be archived before its parent inventory record and joined later. The inventory may additionally carry `0x0993`, a one-byte stethoscope position code (observed implementation includes 15–19 heart positions, 20–27 lung positions, and 28 wide/general).

### 11.5 Recovered binary formats and independently generated figures

The accompanying archive contains **16 session rows, 40 numeric-measurement rows, 32 recovered binary signals, and 48 stored inventory packets** (counts observed when the report was prepared). Signals include several distinct eight-byte descriptors; **do not treat every signal as ECG or audio**.

**ECG example:** descriptor `00 0D 01 F4 00 02 10 02`, 60,000-byte payload. The supplied decoder treats it as **500 sample frames/s**, two interleaved **signed little-endian 16-bit** streams, four bytes/frame, yielding **15,000 frames / 30 seconds**. The channel meanings (e.g., raw versus filtered) and conversion to millivolts are **not established**. The figure plots both interleaved streams for the first five seconds from one actual recovered payload; the vertical axis is uncalibrated sample counts, **not a clinical ECG interpretation**.

![Recovered BeamO ECG, both stored streams, five-second excerpt](../beamo_ecg_two_streams.png)

**Stethoscope example:** descriptor `00 02 0F A0 01 01 08 01`, 80,000-byte payload. The supplied audio decoder treats it as **G.711 A-law, mono, 4,000 samples/s**: 80,000 encoded samples / 4,000 = **20 seconds**. The figure shows only the decoded waveform envelope (min/max per bucket); no audio, identifying information, medical labels, or raw recordings are published.

![Recovered BeamO stethoscope waveform, image only](../beamo_stethoscope_waveform_example.png)

The figures are produced from the **actual recovered SQLite `signals.payload` bytes**, not simulated or redrawn waveforms. The images omit names, hardware identifiers, user IDs, and timestamps. They are technical decoding examples, **not diagnostic evidence**. The original SQLite database and its WAL/SHM files should **not** be published because they contain personal health data and identifiers.

### 11.6 Suggested reproducible retrieval procedure

1. Discover the Withings BLE characteristic and decode the WPP byte stream with buffering across ATT notifications.
2. Authenticate with the device-specific association key when required.
3. Request `0x010F` / `0x0114=01 00`; collect `0x0116`, `0x0117`, and any `0x0993` until `0x0100`.
4. Request `0x0147` with no TLVs; accumulate `0x0116`, `0x0143`, `0x0146`, `0x0144` until `0x0100`.
5. Validate length and descriptor; save the **original binary bytes**, hash them, and associate `parentID` with inventory session ID.
6. For **explicitly authorized automatic sync only**, send `0x0148` with `0x0145` signal ID and `0x0143` descriptor, wait for acknowledgment, and repeat from step 4. Otherwise stop after a read-only retrieval.
7. Preserve unknown descriptors/TLVs verbatim for future decoding.

## 12. Download cursors, record selection, and resumption

### 12.1 What we now know

The observed BeamO binary-download protocol uses an **implicit device-maintained pending FIFO**, not a client-supplied "next index". `0x0147` retrieves the current pending head; `0x0148` acknowledges a specific signal by its **ID plus descriptor**, then the device advances the queue. `0x010F` separately obtains numerical measurement inventory and session identifiers. The `0x0145` field in this ACK is a **signal ID**, whereas `0x0145` in provisioning `0x09C3` identifies a **configuration target**: interpret by command context.

### 12.2 What remains unknown

- Whether the device permanently deletes, hides, or flags a recording after `0x0148`.
- Whether FIFO position survives power loss, factory reset, or interrupted ACK.
- Whether separate signal classes/users have separate queues.
- Whether there is another command to retrieve an arbitrary historical signal **by ID**; the supplied working downloader uses no such selector for `0x0147`.
- Exact behavior when ACK response is lost and the client retries; duplicate-safe synchronization needs testing.

### 12.3 Reproduction tests

Capture a queue with at least three known signals; fetch without ACK twice to test whether the head remains stable; then ACK only after durable storage and confirm the next signal ID. Interrupt a transfer before ACK and verify behavior after reconnect. Never assume an ACK is reversible. Keep the test device isolated from vendor cloud traffic when conducting independent BLE-only experiments.

## 13. Command and TLV reference

The same numeric value can name a command or TLV; context is mandatory.

| Command | Function / current interpretation | Confidence |
|---|---|---|
| `0x0100` | General WPP error response | Live BeamO −3 for shell candidates; other codes context-dependent |
| `0x0101` | Probe / identification | Captured |
| `0x0102` | Wi-Fi scan | Captured |
| `0x0103` | Wi-Fi credentials / response | Captured |
| `0x0104` | Additional Wi-Fi-related operation in BeamO setup | Observed; unresolved |
| `0x0105` | Battery | Captured/external |
| `0x0108` | Wi-Fi country, separate from medical classification/eligibility | Captured |
| `0x0109` | Post-Wi-Fi operation | Captured; unresolved |
| `0x010D` | Session/configuration transfer; payload encoding varies or remains unverified by device | Captured |
| `0x010F` | Stored/numeric measurement operations | Prior implementation/external |
| `0x0110` | Disconnect | Captured / firmware; distinct from setup-OK 0x0113 |
| `0x0111` | Connection reason | Defined values and BS2 1831 response; see connection-reason section below |
| `0x0112` | User-unit/settings operation | BeamO parser reads TLV 0x0119; model-dependent elsewhere |
| `0x0113` | Setup completion/acknowledgment | Captured/external |
| `0x0116` | External DBLIB-dump command name; standalone role unverified | Do not confuse session TLV 0x0116 with verified export command 0x0118 |
| `0x0118` | Diagnostic database/raw/log export | Live BeamO and BS2; detailed section below |
| `0x011A` | Language | Captured |
| `0x0128` | Existing-association challenge | Offline verified |
| `0x0134` | Association/ownership key installation | Experimentally tested |
| `0x0147` | Binary measurement data | Prior Explorer implementation |
| `0x0148` | Binary signal acknowledgment / pending-queue advancement | Experimentally tested |
| `0x050C` | Display-screen list configuration | Captured; field semantics partially decoded |
| `0x050D` | Display-screen configuration query | Captured; response semantics partially decoded |
| `0x0501` | Time setting | External |
| `0x09B2` | Device challenge/proof | Captured; signing construction detailed in device references |
| `0x09C1` | Secure-update start / fresh challenge | Captured; separate from 0x09B2 proof and 0x09C2 approval |
| `0x09C3` | Secondary target-specific configuration | Experimentally tested |

Additional indexed commands:

| Command | Function | Evidence / limits |
|---|---|---|
| `0x0117` | Set persistent debug category mask | BeamO 781 / BS2 1831 firmware; not measurement TLV 0x0117 |
| `0x0135` | Diagnostic raw-data acknowledgment | BeamO handler; may advance sent state under compatibility conditions |
| `0x0144` | Get locale information | Registered BeamO handler; not waveform-chunk TLV 0x0144 |
| `0x0151` | Reboot | Registered BeamO / BS2 update path; state-changing |
| `0x0155` | MTU exchange | Registered BeamO handler; payload not expanded here |
| `0x0156` | WUP device setting | Registered BeamO name; complete semantics unresolved |
| `0x0157` | Raw-data operation | Registered BeamO handler; not equivalent to interactive shell |
| `0x0808` | Timestamp-selected interval retrieval | Sleep firmware: timestamp/count request and interval reply |
| `0x080A` | General-setting response | Reply ID used by Sleep 0x080B handler; not universal request echo |
| `0x080B` | General Sleep setting | Byte argument stored in record 0x007A; bit meanings unresolved |
| `0x0967` | Firmware availability / transfer-position negotiation | Firmware-established modern update path |
| `0x0968` | Firmware chunk transfer/progress | Firmware-established modern update path |
| `0x0987` | Legacy per-target feature-list transfer | Body Smart 1311: 0x0145 target, 0x099C entries, 0x0100 finish |
| `0x098B` | Bootstrap redirect | Registered BeamO handler; sensitive configuration operation |
| `0x098C` | Bootstrap reboot | Registered BeamO handler; state-changing |
| `0x0997` | Gateway MAC retrieval | Registered BeamO handler; not necessarily device MAC |
| `0x09BF` | TLS/account-context selection | Mode 0x0961 and context 0x0207; precedes encrypted WPP |
| `0x09C2` | Secure-update approval submission | BS2 0x09D4 approval structure; separate from proof request TLV 0x09C2 |

Selected TLVs:

| TLV | Context | Interpretation |
|---|---|---|
| `0x0100` | Multiple exchanges | Empty marker/status; distinguish from command `0x0100` |
| `0x0103` | Wi-Fi scan response | Network entry |
| `0x0104` | Wi-Fi credentials | Length-prefixed SSID and password |
| `0x0106` | Wi-Fi result | First byte status |
| `0x010A` | Wi-Fi result | Additional network/device data; mostly unknown |
| `0x0110` | General error | BE command ID + signed BE int32 error; live BeamO −3 |
| `0x0118` | Connection-reason reply (`0x0111`) | BE uint16 reason; distinct from diagnostic-export command `0x0118` |
| `0x0114`–`0x0117` | Measurement family | Action, status, metadata, typed values; distinct from same-numbered commands |
| `0x011D`, `0x011E`, `0x011F`, `0x0962` | Diagnostic export/configuration | Length-prefixed chunk, mask, category header, raw read mode; detailed below |
| `0x0207`, `0x0961` | BS2 pre-TLS context | Length-prefixed account context and mode; not later proof/approval data |
| `0x099C` | Body Smart 0x0987 | Legacy ten-byte presence-list entry |
| `0x0122`, `0x0123`, `0x012A` | `0x0128` | Challenge, response, app probe |
| `0x0145` | `0x09C3` | Profile target ID (BE uint32); target 0 is Guest on inspected BeamO firmware |
| `0x0961`, `0x09D3` | `0x09C1` | Negotiation response fields |
| `0x09C2`, `0x09C3`, `0x09C4` | `0x09B2` | Challenge and device reply fields |
| `0x09D5` | `0x09C3` | Feature ID/value setting |

Unknown identifiers must remain visible in decoded reports with raw bytes and source locations. A protocol dictionary is a convenience, not a substitute for validating the capture.


### Connection reason: command `0x0111`, TLV `0x0118`

The host sends an empty `0x0111` request. BS2 1831 replies with `0x0111` containing a two-byte, big-endian unsigned connection reason in TLV `0x0118`. Command and TLV namespaces remain separate: diagnostic-export command `0x0118` is unrelated.

The [command reference lists all defined reason values, 0–10](COMMAND_REFERENCE.md#0x0111--connection-reason), including user request (1), device request (2), firmware update (3), WUP synchronization request (9), and feature-tag synchronization (10). These are shared constants; support and generation are device-dependent.

Reason **2** selects a device-requested communication path, not a confirmed dedicated “measurements available” flag. The examined handler also considers whether synchronization is requested and the current firmware state; in one capability-dependent rebooting case, it redirects reason 2 to firmware-update reason 3. No measurement-queue predicate was identified in that decision path.

In BS2 1831, the three identified direct advertising calls pass **1**. The reply handler can substitute **9** when the WUP device setting in record 307 equals 1 and a separate operating-state flag is clear. Reasons 2, 3 and 10 set advertising flag `0x02`, but no direct BS2 advertising call selecting reason 2 was identified.

The emulator therefore uses **`simulation.connection_reason: 1`**, matching those advertising paths and the working setup flow. This does not select authentication mode or Wi-Fi versus BLE-only setup; the user makes the network choice later in the app.

### BS2 configuration responses and completion framing

The following response shapes are established from the WBS15 firmware-1831 handlers. They describe local WPP messages; they do not establish every persistence rule, accepted feature ID, or behavior on another model.

| Command | Response / completion behavior | Firmware evidence |
|---|---|---|
| `0x0104` | When no stored Wi-Fi settings are available, header-only response | Handler `0x08048D28` |
| `0x0109` | Interface control acknowledgment is header-only | Callback `0x08048CB0` |
| `0x010D` | Session/configuration chunks finish with empty TLV `0x0100`; acknowledgment is header-only | Completion `0x0804A978` |
| `0x011A` | Language acknowledgment includes empty TLV `0x0100` | Handler `0x080479A0` |
| `0x0134` | Association-setting acknowledgment includes empty TLV `0x0100` | Handler `0x0801B5A4`, acknowledgment `0x0801B634` |
| `0x050D` | TLV `0x0206` = `BE32(16)` and TLV `0x0961` = `u8(1)` | Handler `0x080496B4` |
| `0x09C3` | Feature transfer ends with empty TLV `0x0100`; acknowledgment also includes empty `0x0100` | Completion `0x0802EB02` |
| `0x050C` | Structured screen-list transfer ends with empty TLV `0x0100`; acknowledgment is header-only | Completion `0x08093666` |
| `0x0112` | Unit operation returns six-byte TLV `0x0119`, described below | Handler `0x08049790`, serializer `0x08090686` |
| `0x0113` | Completion acknowledgment is header-only | Handler `0x08048380` |

A **header-only** WPP frame is five bytes. A response containing an **empty completion TLV** is nine bytes. These are distinct wire encodings, even though neither carries application data. The direct null-structure reply helper at `0x0804816C` emits the former; the generic builder at `0x080936B2` appends the empty `0x0100` structure for the latter. Do not automatically add a completion TLV to every acknowledgment.

For `0x09C3`, target TLV `0x0145` is a BE32 identifier; each `0x09D5` value contains `start:BE32 | end:BE32 | feature_id:BE16 | value:BE16` (12 bytes). Retain target and transfer state across WPP frames until the logical completion marker. Likewise, the repeated 18-byte `0x0516` menu records in `0x050C` form a logical list across frames; a BLE fragment boundary is not a document boundary. Screen protocol version `1` in `0x050D` is not a firmware version. See [BS2 menus](BODY_SCAN_2.md#per-user-menus-and-screen-configuration) for field layouts and version limits.

#### Unit operation: `0x0112` / TLV `0x0119`

| Offset | Width | Field |
|---:|---:|---|
| 0 | 1 | Operation: `0` set, `1` get |
| 1 | 1 | Signed status |
| 2 | 2 | Category, BE16: `0` weight, `1` height |
| 4 | 2 | Unit code, BE16 |

The reviewed handler accepts weight codes `0x0010`, `0x0011`, `0x0012` and height codes `0x0013`, `0x0014`. Status values include `0` success, `−4` invalid category, `−5` invalid unit value and `−3` unsupported operation. These unit-operation statuses must not be assumed to have universal meanings in every WPP command. The response repeats command `0x0112` and TLV `0x0119` with the operation/result fields.

Command `0x0131` has also been observed as an empty request, but its semantics and correct device response remain unresolved. It must not be assigned a fabricated successful acknowledgment or described as a firmware-confirmed unsupported command.

### BS2 custom-screen images: command `0x0152`

WPP command **`0x0152`** transfers custom-screen content. It is distinct from DBLIB record 338 (`0x0152`), which stores update statistics/state. The firmware receiver at `0x08047280` recognizes the following TLVs:

| TLV | Value format | Role |
|---|---|---|
| `0x0148` | Content metadata structure | Selects user/content context, timing, screen identity and presentation style; not the image pixels |
| `0x095D` | Three bytes: `image_type:u8`, `width:u8`, `height:u8` | Starts an image description |
| `0x095E` | `chunk_length:u8` followed by that many image bytes | Repeated image-data chunks |
| `0x0100` | Empty | Ends the logical content transfer |

The receiver expects `width × ceil(height / 8)` image-data bytes and rounds the vertical dimension to groups of eight pixels. This supports a **one-bit monochrome bitmap** interpretation, apparently packed in vertical eight-pixel groups. A 48 × 48 image requires 288 bytes. Exact bit order, foreground/background polarity and the complete presentation meaning of image types remain unresolved. The transfer is not established as PNG, JPEG or full-color pixel data; it is distinct from the firmware's built-in color graphics.

The metadata parser is at `0x08091076`; the length-prefixed chunk parser is at `0x080910A0`. A zero-length completion marker reaches `0x08047600`, which replies with command `0x0152` and an empty TLV `0x0100`:

```text
01 01 52 00 04 01 00 00 00
```

This is a nine-byte plaintext WPP response, not a header-only acknowledgment. The emulator implements only the **empty logical transfer**. Nonempty content and its eventual display are not implemented; receipt of an empty completion reply is not proof of rendered artwork.

### Diagnostic export and debug configuration: `0x0117`, `0x0118`, `0x0135`

**Evidence:** live diagnostic export on BeamO 781 and Body Scan 2; BeamO 781 and BS2 1831 handler analysis. The BS2 firmware version for the live captures was not independently read from the supplied transfer log. A live export does not demonstrate an interactive console or every possible debug-mask setting.

| Command | Role | Side effects / scope |
|---|---|---|
| `0x0117` | Set debug category mask from TLV `0x011E` | Persistent configuration write; replaces rather than automatically ORs/restores the mask |
| `0x0118` | Export selected diagnostic categories | Database, raw data and logs selected by existing mask; request `0x0962` explicitly controls raw read mode |
| `0x0135` | Diagnostic/raw-data acknowledgment | BeamO handler can update sent position depending on application context/version and mask; not required for read-all export |

**Namespaces:** command `0x0117` is not numeric-measurement TLV `0x0117`. Diagnostic TLV `0x011F` is not persistent classification-region record `0x011F`. Command `0x0135` is not association-credential TLV `0x0135`. Dictionary names such as `DBLIB_DUMP` attached to command `0x0116` do not establish a handler on these devices; the verified database path is command `0x0118`.

#### Request and reply structures

| TLV | Value layout | Context |
|---|---|---|
| `0x011E` | BE uint32 mask | Debug-mask write via command `0x0117` |
| `0x0962` | BE uint32 read mode | Export request `0x0118`; omitted input defaults to mode 1 in inspected handlers |
| `0x011F` | BE uint32 category, BE uint32 announced value (8 bytes total) | Category header within export responses |
| `0x011D` | Length byte `N`, followed by exactly `N` bytes | Diagnostic chunk; commonly 65 value bytes carrying 64 payload bytes |
| `0x0100` | Empty value | Overall export completion in the complete BeamO transfer |
| `0x0110` | BE uint16 rejected command, signed BE int32 error | General error, usually inside command `0x0100` |

For the debug mask, `0x01` selects database export, `0x02` log export, and `0x10` raw data. The observed mask `0x13` selects all three. A command acknowledgment is not evidence that all requested data or every settings bit was applied. Reading an existing mask and restoring it are separate operations; do not silently replace it merely to test command support.

Raw read modes: 0 = **all**, 1 = **not sent**, 2 = **from oldest**. A timestamp-related path is also present, but its complete request encoding is not assigned here. Read-all dumps without advancing the recording FIFO pointer; it is not the pending-head/acknowledge sequence used by `0x0147` / `0x0148`. Avoid applying this guarantee to every other read mode or to command `0x0135`.

Constructed, non-identifying examples (not claimed as verbatim captured packets):

```hex
# 0x0118 export, explicit read-all mode 0
01 01 18 00 08  09 62 00 04 00 00 00 00

# 0x0117 set persistent mask to database only (configuration change)
01 01 17 00 08  01 1E 00 04 00 00 00 01

# Synthetic category-3 header announcing 256 bytes
01 01 18 00 0C  01 1F 00 08 00 00 00 03 00 00 01 00

# Empty completion TLV inside command 0x0118
01 01 18 00 04  01 00 00 00
```

#### Category lengths and completion

| Category | Identified content | Announced-value interpretation |
|---|---|---|
| 3 | Database export, including generated diagnostic records | Matches exact received database byte count in the examined exports |
| 5 | Raw recording data | Announced byte count; zero is possible |
| 7 | Log stream | Not universally a byte count: examined BeamO header value 5 accompanied 1,455 payload bytes |

Keep category state across WPP frames, and accept multiple TLVs per frame. Check `N == value_length - 1` for every chunk. Keep TLS records, BLE fragments, WPP frames and logical categories separate. Completion of category 3 can be established by its announced byte count even if a subsequent category times out. Do not call the entire export complete until the overall marker arrives. Do not discard a complete database merely because later raw data are incomplete.

Observed results, with contents omitted:

- BeamO: 5,810 database bytes; zero raw-data bytes; 1,455 log bytes; overall completion received.
- BPM Connect 1501: category 3 announced and transferred 4,112 database bytes during completed setup, followed by an export terminator. The request used TLV `0x0978` with four zero bytes; this is not the `0x0962` read-mode tag. Its exact semantics remain unresolved. See [BPM Connect](BPM_CONNECT.md#4-diagnostic-database-export).
- BS2: 11,295 database bytes, fully parsed into 107 records; subsequent category-5 header announced 1,618,557 bytes. Two interrupted transfers received 1,120,512 and 1,008,768 raw bytes. The shorter raw segment was an exact prefix of the longer. The stored database records matched; generated runtime entries changed between connections.

These BS2 transfers demonstrate working diagnostic export, not a stalled database, pointer advancement, or full raw-data completion.

#### Inner database encoding

The database payload uses **little-endian** `record_id:u16 | length:u16 | value[length]`, despite WPP/TLV headers and category headers being big-endian. Eight-byte section separators begin with `0xFFFF`; remaining separator fields are not assigned here. Preserve duplicate IDs and section order. Do not guess fixed physical bank addresses from section numbers.

The final section is generated by registered export callbacks rather than copied from another stored flash bank. Runtime counters, scheduler state and storage-usage summaries can therefore change without persistent settings changing. See [the sanitized BeamO inventory](BEAMO_DATABASE_INVENTORY.md) for record structures and per-record evidence.

Raw exports may contain device secrets, account association keys, advertiser keys, bonding data, identities and health information. Public examples must redact those values and derived encodings. A record absent at top level is not proof that every nested structure is free of sensitive material.

### Candidate BLE-shell commands: support is device-specific

External command dictionaries identify `0x096D` as BLE shell, `0x096E` as BLE-shell challenge, and `0x0977` as a challenge TLV. Their complete payload layouts are not established here.

- **BeamO:** after successful identity verification, empty `0x096E` and `0x096D` requests each returned general error **−3**. Those IDs are unknown in the tested state.
- **BS2:** neither ID was identified in the inspected firmware-1831 WPP-lite registration table. A live result for these two requests has not been supplied, so runtime rejection is not claimed.
- A firmware occurrence of **TLV** `0x096E` in firmware-info processing is not a handler for **command** `0x096E`.

Diagnostic export is not a console. A serial shell, a component-specific forwarded shell command, or shell-related strings likewise do not establish a general BLE-to-shell bridge. No successful interactive WPP console is documented on these two models. Interactive **local serial** shells are now confirmed on Body Scan 2 and BeamO; BPM Vision has confirmed serial debug output only. See [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md) for the wiring schematic and evidence limits. These local results do not change the WPP-console finding.

### Additional cross-device commands and evidence limits

Body Smart 1311 uses legacy command `0x0987`: target TLV `0x0145` (four bytes), repeated `0x099C` entries (ten bytes: two BE32 fields of unresolved meaning, then retained BE16 feature ID), and empty `0x0100` finish marker. This stores presence lists, not the newer `0x09C3` / twelve-byte `0x09D5` tag/value form. See [Body Smart](BODY_SMART.md#5-feature-configuration-and-retained-profiles).

Sleep firmware handles `0x0808` timestamp/count-selected intervals and `0x080B` general settings. The latter extracts a byte, writes persistent record `0x007A`, and replies using command `0x080A` in the inspected path. Do not equate these settings with Sound Sensor or Increase Sensitivity without a verified field mapping. External dictionaries naming `0x080A` LED control do not override the identified response context. See [Sleep](SLEEP.md#52-identified-sleep-specific-operations).

For BS2, `0x09BF` account-context selection precedes TLS on characteristic `00000005-0000-5749-5448-494e47530000`; the host is TLS server and scale TLS client. WPP runs inside TLS after negotiation. The context is `account:<SYNTHETIC_ACCOUNT_ID>`, encoded as a length-prefixed string in TLV `0x0207`, accompanied by one-byte mode TLV `0x0961` with value 1. This is not the later device-signing proof. See [BS2 transport](BODY_SCAN_2.md#ble-transport-and-wpp-framing).

Other registered BeamO names are listed in the command index with conservative labels. Registration proves a handler exists in the inspected build, not that every payload or entitlement is understood. Firmware availability (`0x0967`), chunks (`0x0968`), secure approval (`0x09C2`) and device proof (`0x09B2`) are different operations; consult the device references for verified structures. External SPI-flash dictionary commands are not promoted to device-supported commands without handler or live evidence.

## 14. How to reproduce and extend the research

### Phase A — Read-only capture and decoding

1. Record device identity and firmware **separately** from the capture.
2. Capture official-app interaction with PacketLogger; preserve original files.
3. Run a `.pklg` analyzer in private mode **locally** to retain raw values; redact before publishing.
4. Reassemble WPP across ATT frames and inspect identification, `0x0128`, and measurement inventory.
5. Cross-check against a known displayed measurement without importing assumptions from SQLite.

### Phase B — Verify authentication offline

1. Identify the `0x0128` device challenge and exact MAC ASCII bytes.
2. Use only the matching device's legitimate KL.
3. Calculate SHA-1 over `challenge || MAC_ASCII || KL_ASCII`.
4. Compare the resulting 20 bytes with the captured app response.
5. Label the result match, mismatch-with-correct-key, or not-verifiable; never confuse two physical devices.

### Phase C — Map measurement transfers

1. Capture at least two numeric measurements plus ECG/audio objects.
2. Correlate inventory identities, measurement group, waveform/audio selector, and binary transfer.
3. Determine binary chunk boundaries, order, completeness, and integrity checks.
4. Test the **pending FIFO** using `0x0147` and (only after verified persistence) `0x0148`, including resumption as in §12.
5. Do not infer missing records, invent segmental data, or assume chronological adjacency proves an association.

### Phase D — Controlled BLE-only provisioning

1. Use a device under your control and preserve a reliable factory-recovery path.
2. Capture the original configuration and identity relationships.
3. Generate new unique owner/user IDs while preserving any captured owner=user equivalence; generate fresh KL and advertiser key.
4. Use only the known local BLE provisioning sequence and known configuration fields.
5. **Reject** Wi-Fi scan, Wi-Fi credential submission, and cloud operations in the experimental runner.
6. Verify locally visible users and functions; restore official provisioning when finished.

### Safe publication checklist

- [ ] All captures sanitized; no private `.pklg` or `--private` JSON uploaded.
- [ ] No owner/user IDs, MACs, KLs, advertiser keys, SSIDs, passwords, names, or identifiable health readings in examples.
- [ ] Unknown fields remain marked unknown; capture-derived values include provenance.
- [ ] No claim of medical certification or security defeat.
- [ ] MIT license file included for code; third-party dependencies retain their own licenses.
- [ ] Experiments can be repeated without contacting Withings servers through the independent tools.

## Consolidated device findings and version scope

The shared report summarizes protocol behavior. Detailed firmware addresses, component maps, graphic catalogs and device-specific configuration rules belong in the consolidated references:

| Device | Reference | Important qualification |
|---|---|---|
| Body Scan 2 | [Protocol, provisioning, menus and firmware](BODY_SCAN_2.md) | TLS access, private device proof and signed firmware approval are separate stages; the distributed image does not supply the device's persistent key |
| BeamO | [Protocol, provisioning and firmware](BEAMO.md) | Guest is not an automatically inherited default; feature support, review and activation are distinct |
| BPM Vision | [Protocol, provisioning and firmware](BPM_VISION.md) | BP classification region, radio country, locale and ECG eligibility are separate; firmware 221 includes distinct Sonix and Wi-Fi components |

### BPM Vision: classification-region commands

| Command | Direction | Purpose |
|---|---|---|
| `0x014D` | Host ↔ device | Get stored BP classification region |
| `0x014E` | Host → device | Set BP classification region; accepts 0 (EU) or 1 (US) |

These handler meanings are firmware-established for BPM Vision 221; a standalone exchange is not demonstrated by the documented setup capture. The setting is persistent record `0x011F`, not wire TLV `0x011F`. Session JSON `body.ind.mcr` can update the same selection. Wi-Fi country and locale are separate settings, and this selection is not an ECG/Afib entitlement or demonstrated retail-market unlock. Full details: [BPM Vision](BPM_VISION.md#7-blood-pressure-classification-region).

### Body Scan 2: decoded screen protocol version 1

Body Smart’s partially decoded records must be distinguished from the separately decoded BS2 path. Its `0x050D` capability response carries `0x0206 = BE32(16)` (maximum screen count) and `0x0961 = u8(1)` (screen protocol version). Here TLV `0x0961` has screen-negotiation context, distinct from its update-negotiation use.

For structured `0x050C` transfers, each repeated `0x0516` has 18 value bytes:

| Value offset | Width | Field |
|---:|---:|---|
| 0 | 4 | Screen/app identifier, BE32 |
| 4 | 4 | Target user identifier, BE32 |
| 8 | 4 | Start timestamp, BE32 |
| 12 | 4 | End timestamp, BE32 |
| 16 | 1 | Embedded screen identifier |
| 17 | 1 | Screen source |

Optional absent start/end dates become zero in the structured builder. The screen-list order is meaningful. A synchronized later connection may omit this transfer. Screen-list provisioning and feature configuration are different operations; a listed screen alone does not establish authorization to use its measurement. See [BS2 menu provisioning](BODY_SCAN_2.md#structured-menu-records-and-replacement) for replacement behavior, identifiers and custom-content details.

## 15. Open questions and contribution roadmap

### Highest priority

1. **Validate pending-FIFO semantics under interruption and retry.** The supplied Explorer code establishes `0x0147` retrieval and `0x0148` ACK/advance; verify persistence, duplicate ACK behavior, and whether historical random-access retrieval exists.
2. Extend the existing WPP stream and multi-frame `0x010D` reassembly to additional binary transfer patterns, preserving packet-level provenance. JSON has been validated for the documented BeamO/BPM Vision transfers; other encodings still require independent verification.
3. Establish why the BPM Vision setup repeats device proof at each stage, and characterize service validation/lifetime requirements. The Ed25519 proof construction and separate secure-update challenge are established; these are no longer wholly opaque exchanges.
4. Decode the complete `0x0101` identification structure for each device and search for secondary firmware fields without hardcoding FW2.
5. Verify the **reverse** `0x0128` challenge calculation with captured device response bytes.
6. **Characterize Body Scan 2 certificate validation.**
   Determine which certificate properties are validated during TLS authentication.
   Distinguish issuer trust, public-key validation, certificate constraints,
   and possible device-specific requirements.
7. **Investigate independent Body Scan 2 provisioning.**
   Determine whether a factory-reset device can be fully configured using
   independently generated credentials and local BLE communication.
8. **Compare provisioning across device families.**
   Identify which logical operations are shared between Body Smart,
   BeamO, and Body Scan 2, while distinguishing device-specific
   transport security and payload encoding.
9. **Decode display configuration.**
   Establish the binary layout of screen-list configuration records,
   identify screen IDs, and determine how enabled screens relate
   to transmitted configuration entries.
   
### Additional research

- Differentiate persistent sync cursors from explicit object selectors and post-upload acknowledgments.
- Correlate numeric measurements and binary ECG/audio with independently known record IDs; publish sanitized multi-record fixtures.
- Determine command `0x0109` and the remaining Wi-Fi response fields **offline**, without adding Wi-Fi execution to the runner.
- Characterize feature settings per firmware/model through one-variable experiments; avoid broad unsupported feature tables.
- Build an evidence-backed device profile format with firmware, capabilities, commands, and unknown TLVs; generate random experimental identity mappings consistently.
- Document general error responses and device-initiated request flags (`0x4000` reported externally), validating them against real captures.

### Related work

- [`pierosavi/withings-local`](https://github.com/pierosavi/withings-local) — independent WPP reverse engineering and [protocol notes](https://github.com/pierosavi/withings-local/blob/main/docs/protocol.md), especially identification, existing-device authentication, errors, time, and stored measurement framing.
- Existing BeamO Explorer implementation — primary project-specific reference for measurement, ECG, stethoscope, and download selection behavior. The report now documents the implemented command/TLV layouts; source release is not required for independent reproduction.

## License and disclaimer

### MIT License — code

**All code released as part of this project is licensed under the MIT License.** Include the full MIT license text in the repository's `LICENSE` file and retain copyright and permission notices as required by that license. This report is technical documentation; the repository should explicitly state the documentation license if one is desired, rather than assuming that a code license automatically settles all documentation reuse questions.

### No warranty; educational use only

This work is provided **“AS IS,” without warranty of any kind**, including merchantability, fitness for a particular purpose, accuracy, security, reliability, or noninfringement, to the extent permitted by law. Use of the research or code is at the user's own risk. It is **not medical advice** and does not certify any device function for diagnostic or clinical use.

This is an **independent educational research project**, not affiliated with, endorsed by, or supported by Withings. Device behavior can change across models, firmware, regions, and app versions. The independent experiments did not interact with Withings servers. Devices were not modified or jailbroken; no encryption protections were defeated or bypassed. At the end of the experiments, devices were factory-restored and re-provisioned using Withings' normal requirements.

**Withings** and the names of its products are trademarks of their respective owner(s).

---

*Contributions are welcome when accompanied by a sanitized capture, source reference, reproducible test, or clearly labeled hypothesis. Prefer precise evidence to plausible but unsupported decoding.*


## Device-local database and runtime references

DBLIB record IDs are separate from WPP command and TLV namespaces. The expanded catalogues are maintained with their devices: [BeamO records](BEAMO.md#dblib-record-catalogue) and [Body Scan 2 records](BODY_SCAN_2.md#dblib-record-catalogue). They distinguish stored records, RAM caches and generated diagnostic entries. In particular, record `0x013B` is a per-profile feature table; record `0x012B` is a length-prefixed certificate container; record `0x011F` is classification region. Equal numeric values do not establish equivalence to similarly numbered WPP operations.

The [BS2 native-runtime observations](BODY_SCAN_2.md#boot-and-native-synchronization-observations) corroborate separate flash/RAM database exports and log/raw-data maintenance stages. These are native device transfers, not additional WPP commands. Firmware monthly NHS/EDA profile context is documented in the [BS2 reference](BODY_SCAN_2.md#per-user-monthly-nhs-and-eda-context).
