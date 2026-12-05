# BPM Connect: protocol, provisioning and firmware

**Updated:** 2026-12-05  
**Scope:** WPM05 / BPM Connect firmware 1501, captured BLE setup, configuration, diagnostics, firmware components and update verification.

**Related:** [BPM Vision](BPM_VISION.md), [WPP command reference](COMMAND_REFERENCE.md), [protocol](PROTOCOL.md).

This independent interoperability reference separates captured behavior from firmware-supported behavior and unresolved interpretations. Examples replace personal information and credentials. Device addresses, account/profile identifiers, names, authentication material and firmware download-access suffixes are omitted. Public verification-key locations are documented without reproducing their contents.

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
| Local diagnostics | Enable export categories and download retained diagnostic records |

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
    H->>D: 0x0117 Diagnostic category mask
    D-->>H: Acknowledgement
    H->>D: 0x0118 Export request
    D-->>H: Category 3 header and database chunks
    D-->>H: Export terminator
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
| `0x014A` | Setup query; exact role unresolved | Empty response |
| `0x0117` | Diagnostic mask | TLV `0x011E`, four-byte value 1; empty acknowledgement |
| `0x0118` | Diagnostic export | Request TLV `0x0978`; category header and chunks described below |
| `0x0135` | Setup operation | Empty response |
| `0x0104` | Wi-Fi-related query | TLV `0x0104`, 18 bytes; exact encoding unresolved here |
| `0x0102` | Wi-Fi scan | Nine `0x0103` network entries, then empty `0x0100` terminator |
| `0x0134` | Association credential installation | TLVs `0x0135` (37 bytes) and `0x0136` (33 bytes); acknowledgement |
| `0x0131` | Unsupported operation in this setup | General error `−3` |
| `0x0108` | Wi-Fi country | TLV `0x0108`, five bytes |
| `0x0109` | Locale | TLVs `0x010D` (six bytes), `0x010E` (one byte) |
| `0x010D` | Session JSON | Six `0x0112` chunks and an empty `0x0100` terminator |
| `0x0113` | Setup operation | Empty response; not interpreted as proof of a particular backend action |
| `0x0110` | Disconnect | Empty response on the successful connection |

Commands and TLVs have separate namespaces: command `0x0118` and TLV `0x0118`, for example, are not the same object.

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

## 4. Diagnostic database export

The successful setup enables mask **1**, the database category, using command `0x0117` / TLV `0x011E`. It then requests `0x0118` with four zero bytes in TLV `0x0978`.

The device announces **category 3, 4,112 bytes** in an eight-byte `0x011F` header. Data follows in `0x011D` chunks, normally 65 bytes per value including framing, with a shorter final chunk and an empty `0x0100` terminator.

Do not label TLV `0x0978` as the known `0x0962` read-mode field: they are different tags. Its precise semantics are unresolved. The firmware's export parser separately recognizes `0x0962`, with a default mode when it is absent. This captured database-only request does not establish how every raw-measurement FIFO mode behaves.

Diagnostic records can contain ownership and user information. No raw database export accompanies this public document. Database export support is not proof that an interactive WPP shell, arbitrary memory access or private signing-key extraction is supported.

## 5. Firmware package and memory map

The image is referenced publicly as `wpm05_1501_[REDACTED].bin`.

- File size: **950,756 bytes** (`0xE81E4`).
- SHA-256: `ba5daa1fc92e6dbc246f73ef57170d4ce175b1e687206c7af751a5283889b307`.
- Legacy leading header: `0x000000–0x00002B`.
- Extended component table: starts at `0x2C`, version 1, reported length `0x74`.
- Main application runtime base: **`0x00004000`**.

Offsets below are file offsets, not flash destinations unless explicitly stated.

| Type | File offset | Length | Version | Interpretation |
|---|---:|---:|---:|---|
| 1 | `0x0000A8` | `0x7281C` / 469,020 | 1501 | Main Cortex-M application |
| 2 | `0x0728C4` | `0x58D1D` / 363,805 | 0 | Wireless-support image |
| 3 | `0x0CB5E4` | `0x8BB9` / 35,769 | 0 | Broadcom-format wireless patch/helper payload |
| 4 | `0x0D41A0` | `0x4000` / 16,384 | 7 | Separate Cortex-M bootloader |
| 9 | `0x0D81A0` | `0x10000` / 65,536 | 0 | Auxiliary payload; exact controller assignment unresolved |
| 10 | `0x0E81A0` | 64 | Signature type 1 | Ed25519 package signature |

The first five extended records are 20 bytes each. Type 10 uses a **compact 12-byte descriptor**, followed by signature-type metadata. Parsing it as another full 20-byte component record produces misleading fields.

All five component CRCs validate. Types 2 and 3 require their three alignment-padding bytes to be included in the CRC calculation. The extended-header CRC at `0xA4` is `0xDCF00930`, covering `[0x2C, 0xA4)`.

For the main image, translate a runtime address with:

```text
file_offset = runtime_address - 0x4000 + 0xA8
```

The main reset vector is `0x0001CE7D`, whose low bit selects Thumb execution. The bootloader's reset vector is `0x000009C5`; it has a separate address space. A runtime address in one image must not be used as a file offset in another.

## 6. Update signatures and security objects

### 6.1 Independently verified package signature

BPM Connect's older package format is **signed**. The firmware verifier locates type 10, requires signature type 1 and a 64-byte signature, and checks the package's trailing layout. The embedded public key independently verifies the supplied image's signature using Ed25519.

The verified message is the complete file prefix **`[0, 0xE81A0)`**, including its headers and component data. The signature occupies `[0xE81A0, 0xE81E0)`, followed by four trailing bytes. Signing only the main application or a separately calculated SHA-512 digest does not reproduce this verification.

| Object / operation | Location | Role |
|---|---|---|
| Package verifier | Main runtime `0x00030244` | Checks signature record, type, length and signed prefix |
| Update verification call path | Main runtime `0x0003BA9A` | Calls package verification and handles success/failure |
| Public verification key | File `0x000678A4`; runtime `0x0006B7FC`; 32 bytes | Verifies the package signature; public, not a private signing key |
| Signature | File `0x000E81A0`; 64 bytes | Signature over the preceding package bytes |
| WPM05 certificate | File `0x00071F61`; runtime `0x00075EB9`; 230 bytes | Public certificate object; its complete trust role is unresolved |

The certificate has subject and issuer **CN=WPM05**, Ed25519 signatures, serial **45**, and validity **2019-10-24 through 2119-10-23**. Its self-signature validates. A certificate contains a public key; it is not evidence that the corresponding private key is embedded alongside it.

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

- Classifier runtime: `0x0001B908`.
- Table 0 runtime: `0x0005C34C`, six 24-byte rows.
- Table 1 runtime: `0x0005C3DC`, five 24-byte rows.

### 7.1 Region and measurement parameter operations

Firmware handlers implement classification-region get/set commands **`0x014D` / `0x014E`**. Region values are restricted to 0 or 1 and stored in persistent record **`0x011F`**. The setter refuses to overwrite an already-present classification region, reporting an error. This is not a general-purpose region-unlock operation.

The firmware also handles WPM parameter operations **`0x014B` / `0x014C`**, backed by persistent record **`0x0034`**, a 12-byte state structure. The setter accepts 30, 60, 90 and 120 and updates state fields. The exact units and user-facing interpretation are not established here; they should not be presented as proven measurement intervals solely from their numeric values.

These handlers are firmware findings, not operations exercised by the supplied successful setup.

## 8. Display, auxiliary firmware and console

The main image contains an **STLED524** display-driver path, including image/mask dimension and depth checks. It is not the same asset format as the newer high-resolution display tables cataloged for Body Scan 2, BeamO and BPM Vision.

No complete bitmap catalog or color reconstruction is claimed here. A scanner for the newer rectangle-glyph tables did not identify those tables in this image; that does not mean BPM Connect contains no graphics. Display colors and bitmap masks must be traced through this older driver before an illustrated catalog can be reliable.

Firmware also contains an auxiliary-controller update path. The type-9 component's exact controller assignment remains unresolved; its presence alone is insufficient to label it a display image or to identify a controller model.

Local diagnostic and shell-related code exists, but this does not prove an exposed BLE console. Physical serial access, activation conditions, pin assignment and voltage are not established by these captures. No USB-C console wiring is asserted.

## 9. Location index and remaining questions

All runtime addresses in this table refer to the main application.

| Location | Identified item |
|---|---|
| `0x0001B908` | BP classification routine |
| `0x00030244` | Package signature verifier |
| `0x0003BA9A` | Update-verification call path |
| `0x0003D338` | Display image/mask handling path |
| `0x000402A4` | Classification-region getter |
| `0x00040300` | WPM parameter setter |
| `0x0004047C` | Diagnostic export handler |
| `0x000409D0` | Classification-region setter |
| `0x0005C34C` | Six-row classification table |
| `0x0005C3DC` | Five-row classification table |
| `0x0006B7FC` | Public package-verification key |
| `0x00075EB9` | WPM05 certificate |

Remaining questions include the failed association exchanges' root cause, TLV `0x0978` semantics, the auxiliary payload's exact role, older bitmap decoding, measurement-parameter units, and the complete update transport/rollback policy. None should be filled in by analogy with BPM Vision or Body Scan 2.

The actual physiological signal-processing equations are proprietary and are not published here. This document describes protocol, storage and classification behavior without distributing secrets or personal records.
