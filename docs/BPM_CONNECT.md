# BPM Connect: protocol, provisioning and firmware

**Updated:** 2026-12-05  
**Scope:** WPM05 / BPM Connect firmware 1501, captured BLE setup, configuration, diagnostics, firmware components and update verification.

**Related:** [BPM Vision](BPM_VISION.md), [WPP command reference](COMMAND_REFERENCE.md), [protocol](PROTOCOL.md).

## 1. Device and configuration layers

The captured device identifies as **BPM Connect**, with firmware **1501** and bootloader **7**. The firmware namespace is **WPM05**.

| Layer | Role |
|---|---|
| Existing association | Authenticate an already-associated device through `0x0128` |
| Association installation | Supply ownership credentials through `0x0134` |
| Session configuration | Transfer session, device and user settings through `0x010D` |
| Radio country | Apply Wi-Fi regulatory configuration through `0x0108` |
| Locale | Apply presentation settings through `0x0109` |
| BP classification region | Select a classification table independently of radio country |

A radio-country setting is not a universal medical-feature entitlement. Session feature arrays likewise should not be treated as an unrestricted device-feature switch.

## 2. Captured setup sequence

The supplied exchanges include repeated unsuccessful existing-association authentication attempts and a completed setup. The successful connection carries directly framed WPP messages; no application-level TLS envelope is visible. This does not establish whether BLE link encryption was enabled throughout, or that all firmware communication uses this transport.

```mermaid
sequenceDiagram
    participant H as Host
    participant D as BPM Connect
    H->>D: 0x0101 Identity
    D-->>H: Identity and capability fields
    H->>D: 0x0111 Connection reason
    D-->>H: TLV 0x0118
    H->>D: 0x0105 Battery
    D-->>H: TLV 0x0107
    H->>D: Signal and setup queries
    H->>D: Wi-Fi query and scan
    D-->>H: Network entries and terminator
    H->>D: 0x0134 Association credentials
    D-->>H: Acknowledgement
    H->>D: Radio country and locale
    H->>D: 0x010D Session JSON chunks
    D-->>H: Acknowledgement
    H->>D: 0x0113 Setup operation
    D-->>H: Empty response
    H->>D: 0x0110 Disconnect
    D-->>H: Empty response
```

This sequence describes the observed connection, not a mandatory recipe for every setup. In particular, it does not establish that an independent host can create valid backend sessions or ownership credentials.

### 2.1 Commands and payload shapes

| Command | Observed use | Response or fields |
|---|---|---|
| `0x0101` | Identity | TLV `0x0101` with 76-byte identity; TLV `0x012C` with one byte |
| `0x0111` | Connection reason | TLV `0x0118`, two bytes |
| `0x0105` | Battery | TLV `0x0107`, two bytes |
| `0x010F` | Signal-related request | TLV `0x0114`, two bytes |
| `0x0147` | Signal-related query | Empty `0x0100` TLV in this exchange |
| `0x014A` | WPM parameter get (`measureInterval`) | Empty response in this capture |
| `0x0135` | Setup operation | Empty response |
| `0x0104` | Wi-Fi-related query | TLV `0x0104`, 18 bytes; exact encoding unresolved here |
| `0x0102` | Wi-Fi scan | Nine `0x0103` network entries, then empty `0x0100` terminator |
| `0x0134` | Association credential installation | TLVs `0x0135` (37 bytes) and `0x0136` (33 bytes); acknowledgement |
| `0x0131` | Feature/mask query (`0x0131` get → TLV `0x0133` `u32` mask) | General error `−3` (unsupported on BPM Connect 1501) |
| `0x0108` | Wi-Fi country | TLV `0x0108`, five bytes |
| `0x0109` | Locale | TLVs `0x010D` (six bytes), `0x010E` (one byte) |
| `0x010D` | Session JSON | Six `0x0112` chunks and an empty `0x0100` terminator |
| `0x0113` | Setup operation | Empty response; not interpreted as proof of a particular backend action |
| `0x0110` | Disconnect | Empty response on the successful connection |

### 2.2 Authentication failures

Other connections follow identity with an existing-association `0x0128` exchange. The device returns general error `0x0100`, whose error TLV `0x0110` identifies command `0x0128` and status **−6**. A subsequent disconnect request can return **−5**.

The captures establish rejection, not its cause. Stale credentials, association state and other explanations remain unproven. The completed setup is a separate connection; its success should not be presented as a demonstrated repair for those failures.

No `0x09B2` device-proof or `0x09C1` negotiation command occurs in the completed setup analyzed here. Their absence in this exchange does not prove their absence from every WPM05 version or operating mode.

## 3. Session and user configuration

The completed JSON transfer contains **352 content bytes**. Six chunk values carry 358 bytes in total because each includes a one-byte framing field. Five values are 64 bytes and the final value is 38 bytes.

The following is a synthetic structural example, not a credential template or a reproduction of a real user's settings:

```json
{
  "status": 0,
  "body": {
    "sessionid": "[REDACTED]",
    "ind": {"stp": 0, "lg": "en", "mit": 0, "mcr": 0, "ft": []},
    "syp": {"utc": 0, "fwupd": "[REDACTED]"},
    "sp": {
      "users": [{
        "id": 1001, "sn": "Example", "fn": "User",
        "wt": 70.0, "ht": 1.70, "agt": 0, "sx": 0,
        "fm": 0, "cr": 0, "att": 0, "ft": []
      }]
    },
    "duration": 0,
    "creation_time": 0
  }
}
```

The field names and nesting are observed. Dummy numeric values are not asserted to be accepted settings. `ind.mcr` participates in classification-region handling; language and radio country remain separate. The user `ft` array is not independently mapped here to a universal list of device permissions.

## 5. Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

The image is referenced publicly as `wpm05_1501_[REDACTED].bin`.

- File size: **950,756 bytes** (`0xE81E4`).
- SHA-256: `ba5daa1fc92e6dbc246f73ef57170d4ce175b1e687206c7af751a5283889b307`.
## 6. Update signatures and security objects

### 6.1 Independently verified package signature

Signature verification confirmed the integrity of the signed package content for the examined revision.

### 6.2 Distinction from newer devices

A valid package signature establishes integrity and authorization under the embedded verification key. It does not establish that a device will accept every replay, downgrade or transfer context.

Conversely, this result does not demonstrate the newer Body Scan 2 challenge-bound firmware authorization sequence on BPM Connect. The observed setup uses older association/configuration operations. Firmware authenticity, account authentication, backend download access and update-session approval are separate questions.

No standalone firmware-download authorization or private signing credential is supplied by this document.

## 7. Blood-pressure classification

The firmware contains two classification tables. The selector-0 table has six rows with EU-style labels; selector 1 has five rows with US-style labels. The classifier evaluates systolic and diastolic upper bounds separately and selects the more severe row.

These are **embedded firmware display categories**, not current clinical guidance or diagnostic advice. Values are shown to document device behavior.

| Table | Label | Systolic interval in table | Diastolic interval in table |
|---|---|---:|---:|
| 0 | Optimal | 0–119 | 0–79 |
| 0 | Normal | 120–129 | 80–84 |
| 0 | High Normal | 130–139 | 85–89 |
| 0 | Hypertension Grade 1 | 140–159 | 90–99 |
| 0 | Hypertension Grade 2 | 160–179 | 100–109 |
| 0 | Hypertension Grade 3 | 180–280 | 110–280 |
| 1 | Normal | 0–119 | 0–79 |
| 1 | Elevated | 120–129 | 0–79 |
| 1 | Hypertension Stage 1 | 130–139 | 80–89 |
| 1 | Hypertension Stage 2 | 140–179 | 90–119 |
| 1 | Hypertensive crisis | 180–280 | 120–280 |

A row does not require both values to be inside its printed intervals: the classifier's independent comparisons matter. Table fields also encode display colors: green, amber and red. Exact screen appearance depends on the display path.

### 7.1 Region and measurement parameter operations

Firmware handlers implement classification-region get/set commands **`0x014D` / `0x014E`**. Region values are restricted to 0 or 1 and stored in persistent record **`0x011F`**. The setter refuses to overwrite an already-present classification region, reporting an error. This is not a general-purpose region-unlock operation.

The firmware also handles WPM parameter operations **`0x014A` / `0x014B` / `0x014C`**, backed by persistent record **`0x0034`**, a 12-byte state structure. Command **`0x014A`** queries `measureInterval`, and the setter accepts **`30`, `60`, `90`, and `120`**—the **x3 (triple) measurement interval time** between consecutive readings in triple mode. No explicit unit literal (`seconds` vs. `minutes`) is hardcoded in the parameter enum itself, so units remain unverified even though `30/60/90/120` seconds aligns with triple-measurement rest intervals.

These handlers are firmware findings, not operations exercised by the supplied successful setup.

## 8. Display, auxiliary firmware and console

The main image contains an **STLED524** display-driver path, including image/mask dimension and depth checks. It is not the same asset format as the newer high-resolution display tables cataloged for Body Scan 2, BeamO and BPM Vision.

No complete bitmap catalog or color reconstruction is claimed here. A scanner for the newer rectangle-glyph tables did not identify those tables in this image; that does not mean BPM Connect contains no graphics. Display colors and bitmap masks must be traced through this older driver before an illustrated catalog can be reliable.

Firmware also contains an auxiliary-controller update path. The type-9 component's exact controller assignment remains unresolved; its presence alone is insufficient to label it a display image or to identify a controller model.

Static firmware analysis of revision `1501` indicates a **62-command local serial debug shell** with no USB CDC virtual serial driver and no shell-over-WPP capability. Physical routing (candidate Micro-USB vs. internal pads) and activation remain **unverified on hardware**. No USB-C console wiring is asserted.

## 9. Evidence summary

Static analysis supports the behavior described in this report. Packet captures establish the messages exchanged, while device tests establish the observed effects. Conclusions apply to the revisions listed here.
