# Withings BLE / WPP — Command & TLV Reference

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

> **Project:** `withings-ble-protocol-study`  
> **Status:** Independent research notes; incomplete, model/firmware-dependent  
> **Updated:** 2026-12-11\
> **Companion:** [Protocol research report](PROTOCOL.md)

This reference is a **developer lookup table**, not an official protocol specification. It summarizes the provided BLE capture analysis, provisioning experiments, and BeamO Explorer source. Command meanings are **context-specific**: a command number and a TLV number occupy separate namespaces. No identifying data, device keys, passwords, or personal measurements are reproduced here.

**Evidence labels:** **Captured** = observed in analyzed BLE exchanges; **Tested** = reproduced by experimental software; **Implemented** = decoded/sent in supplied application source; **External** = documented by another independent project but not necessarily independently verified for each device; **Unresolved** = meaning or layout incomplete. These labels are not claims of interoperability across all Withings devices.

### Body Scan 2 authenticated measurement retrieval (verified October 2026)

On a Body Scan 2 (model 19), the application protocol was carried inside a locally established TLS 1.3 connection (`TLS_CHACHA20_POLY1305_SHA256`). The observed BLE characteristic was `00000005-0000-5749-5448-494e47530000`. An existing-association WPP challenge-response exchange (`0x0101` / `0x0128`) completed successfully before stored-measurement requests were accepted.

| Operation | Complete WPP request (hex) | Observed response |
| --- | --- | --- |
| GET_STATE | `01 01 0F 00 06 01 14 00 02 00 00` | `0x010F` with `0x0114`, `0x0115` |
| GET_ALL | `01 01 0F 00 06 01 14 00 02 01 00` | `0x010F` frames with `0x0116`, `0x0117`, other TLVs, ending in empty `0x0100` TLV |

The experiment used valid, pre-existing authentication
material associated with the test device.

The independent implementation performed authentication
locally over BLE without calling remote authentication
services.

Credential values, acquisition methods, and storage
details are intentionally outside the scope of this
publication.

No explicit deletion, acknowledgment, or
synchronization-completion command was sent.

## 1. Transport and framing

Observed Withings GATT identifiers in the study:

| Element | UUID |
|---|---|
| Service | `00000000-0000-5749-5448-494E47530000` |
| WPP data characteristic | `00000004-0000-5749-5448-494E47530000` |

A WPP message has a **five-byte header**, followed by TLVs:

```text
01 CC CC LL LL [TT TT NN NN VALUE...]...
│  │     │       └─ repeated TLVs: type (BE16), length (BE16), value
│  │     └───────── payload length (BE16), excludes 5-byte header
│  └─────────────── command (BE16)
└────────────────── version/prefix 0x01
```

Integers in WPP framing are big-endian. **Do not equate an ATT notification with one complete WPP message.** Accumulate bytes until `5 + payload_length` bytes are available; parse every TLV with bounds checks. Some large logical transfers span multiple complete WPP frames and terminate with a zero-length `0x0100` TLV.

This termination behavior has been observed for measurement
inventory and binary-signal transfers. It should not be
assumed for every command or payload type. Preserve frame boundaries and ordering in forensic logs. The supplied Swift decoder implements buffering across notifications.

**Exact constructed example (valid WPP encoding; not represented as a captured packet):**

```hex
01 01 0F 00 06  01 14 00 02 01 00
|  cmd   len     TLV    len   value
```

This encodes inventory command `0x010F` with TLV `0x0114 = 01 00`.

### Direction and response matching

- **Host → device:** command request; **device → host:** response or asynchronous device message.
- A command may be returned with bit `0x4000` set in observed processing. The BeamO downloader matches `(command & ~0x4000) == 0x0147`; broader interpretation of the bit is **not fully established**.
- Distinguish **command `0x0100`** (general error; external reference) from **TLV `0x0100`** (empty terminator/status marker).

## 2. Command index

| Command | Direction / role | Description | Evidence / caution |
|---|---|---|---|
| `0x0100` | Device → host | General WPP error response | Live BeamO −3 response; other codes require context; see §8 |
| `0x0101` | Host ↔ device | Probe / identification | Captured; identity payload varies |
| `0x0102` | Host ↔ device | Wi-Fi network scan | Captured; **documentation only** |
| `0x0103` | Host ↔ device | Wi-Fi credentials / result | Captured; **documentation only** |
| `0x0104` | Host ↔ device | Additional Wi-Fi-related operation | Captured, unresolved |
| `0x0105` | Host ↔ device | Battery information | Captured / external; field layout not asserted |
| `0x0108` | Host ↔ device | Wi-Fi country configuration | Captured; separate from medical-feature/classification region |
| `0x0109` | Host ↔ device | Post-Wi-Fi operation | Captured, unresolved |
| `0x010D` | Host → device | Primary configuration JSON | Captured / tested; see §4 |
| `0x010F` | Host ↔ device | Stored numeric measurement inventory | Implemented; see §5 |
| `0x0110` | Host ↔ device | Disconnect | Captured / firmware; not interchangeable with setup-OK 0x0113 |
| `0x0111` | Host ↔ device | Connection reason | Defined reason values; BS2 1831 response verified; see below |
| `0x0112` | Host ↔ device | User-unit/settings operation | BeamO parser reads TLV 0x0119; other model stages remain context-dependent |
| `0x0113` | Host ↔ device | Setup completion/acknowledgment | Captured / external |
| `0x0116` | Unverified command role | External dictionaries call this DBLIB dump | No successful standalone exchange established here; not session TLV 0x0116 or verified export command 0x0118 |
| `0x0118` | Host ↔ device | Diagnostic database/raw/log export | Live BeamO and BS2; see diagnostic section below |
| `0x011A` | Host → device | Language configuration | Captured |
| `0x0128` | Host ↔ device | Existing-association challenge/response | Offline verified / implemented; see §3 |
| `0x0134` | Host → device | Association / owner key installation | Tested; sensitive payload |
| `0x014D` | Host ↔ device | Get BP classification region | BPM Vision 221 firmware; see §4 |
| `0x014E` | Host → device | Set BP classification region | BPM Vision 221 firmware; accepts 0/1 |
| `0x0147` | Host ↔ device | Fetch current pending binary signal | Implemented; see §6 |
| `0x0148` | Host ↔ device | Acknowledge signal; advance pending queue | Implemented; see §6 |
| `0x0501` | Host ↔ device | Set time | External; not characterized here |
| `0x0502` | Host ↔ device | Clock drift information | External; not characterized here |
| `0x050C` | Host → device | Configure ordered display screens | Body Smart partially decoded; BS2 structured records decoded |
| `0x050D` | Host ↔ device | Query screen capability/protocol | Body Smart partially decoded; BS2 count/version decoded |
| `0x09B2` | Host ↔ device | Device challenge/proof | Ed25519 construction established on BS2, BeamO and BPM Vision; see §3 |
| `0x09C1` | Host ↔ device | Secure-update negotiation | Mode and length-prefixed fresh challenge; see §3 |
| `0x09C3` | Host → device | Secondary target-specific settings | Captured / tested; see §4 |

### Additional indexed operations

| Command | Direction / role | Description | Evidence / caution |
|---|---|---|---|
| `0x0117` | Host → device | Set persistent debug category mask | BeamO 781 / BS2 1831 firmware; BPM Connect 1501 capture; not measurement TLV 0x0117 |
| `0x0135` | Host ↔ device | Diagnostic raw-data acknowledgment | BeamO handler; may advance sent state under compatibility conditions |
| `0x0144` | Host ↔ device | Get locale information | Registered BeamO handler; not waveform-chunk TLV 0x0144 |
| `0x0151` | Host → device | Reboot | Registered BeamO / BS2 update path; state-changing |
| `0x0155` | Host ↔ device | MTU exchange | Registered BeamO handler; payload not expanded here |
| `0x0156` | Host → device | WUP device setting | Registered BeamO name; complete semantics unresolved |
| `0x0157` | Host ↔ device | Raw-data operation | Registered BeamO handler; not equivalent to interactive shell |
| `0x0808` | Host ↔ Sleep | Timestamp-selected interval retrieval | Sleep firmware: timestamp/count request and interval reply |
| `0x080A` | Sleep → host in inspected path | General-setting response | Reply ID used by Sleep 0x080B handler; not universal request echo |
| `0x080B` | Host → Sleep | General Sleep setting | Byte argument stored in record 0x007A; bit meanings unresolved |
| `0x0967` | Host ↔ device | Firmware availability / transfer-position negotiation | Firmware-established modern update path |
| `0x0968` | Host ↔ device | Firmware chunk transfer/progress | Firmware-established modern update path |
| `0x0987` | Host → Body Smart | Legacy per-target feature-list transfer | Body Smart 1311: 0x0145 target, 0x099C entries, 0x0100 finish |
| `0x098B` | Host → device | Bootstrap redirect | Registered BeamO handler; sensitive configuration operation |
| `0x098C` | Host → device | Bootstrap reboot | Registered BeamO handler; state-changing |
| `0x0997` | Host ↔ device | Gateway MAC retrieval | Registered BeamO handler; not necessarily device MAC |
| `0x09BF` | Host → BS2 before TLS | TLS/account-context selection | Mode 0x0961 and context 0x0207; precedes encrypted WPP |
| `0x09C2` | Host → device | Secure-update approval submission | BS2 0x09D4 approval structure; separate from proof request TLV 0x09C2 |

**Do not infer direction or precise payload structure from the name alone.** For commands not expanded below, consult the full report and original captures.

### `0x0111` — connection reason

An empty request asks why the device is communicating. The verified BS2 1831 response uses command `0x0111` with TLV **`0x0118`**, containing a **big-endian unsigned 16-bit reason**. This TLV is unrelated to diagnostic-export **command** `0x0118`.

| Value | Defined name | Meaning |
|---:|---|---|
| 0 | `Unknown` | Unknown reason |
| 1 | `UserReq` | User request |
| 2 | `DeviceReq` | Device request |
| 3 | `FirmUpdate` | Firmware update |
| 4 | `ReadyToUpdate` | Ready to update |
| 5 | `RescueFw` | Rescue firmware |
| 6 | `Training` | Training |
| 7 | `Event` | Event |
| 8 | `BatLvlInfo` | Battery-level information |
| 9 | `WupSyncReq` | WUP synchronization request; the acronym's expansion remains unresolved |
| 10 | `FeatureTagsSync` | Feature-tag synchronization |

These are shared protocol constants, not evidence that every model emits every value. The values were checked against their constant definitions and returned numeric values; the BS2-specific conditions below are established separately from firmware 1831.

**Reason 2 is broader than a measurement-availability flag.** In the examined reason handler, when synchronization is requested, it selects the `connectDeviceReq` state, subject to current communication state. Without a synchronization request, the handler instead takes its `connectWithoutSync` path. A firmware-status-dependent branch can reinterpret reason 2 as reason 3 when firmware is rebooting, with a capability-dependent exception. No pending-measurement count check was identified in these decision paths. Pending measurements remain a possible motivation, not an established exclusive meaning.

**BS2 firmware 1831:** the three identified direct calls to the BLE advertising setter pass reason **1**. Its connection-reason response handler can override the stored value with **9** when persistent record **307 (`0x0133`, WUP device setting) equals 1** and a separate operating-state flag is clear. The advertisement builder sets flag `0x02` for stored reasons **2, 3 or 10**; recognizing those values does not establish a BS2 path that generates each of them.

Firmware reference locations: response handler `0x08048334`; reason getter `0x08021340`; advertising setter `0x0802478C`; advertisement-data builder `0x0802585C`. Addresses apply to the examined BS2 1831 image only.

A reason-1 exchange is:

```hex
# Request: command 0x0111, empty payload
01 01 11 00 00

# Response: TLV 0x0118, two-byte reason 1
01 01 11 00 06 01 18 00 02 00 01
```

The BS2 emulator defaults to **1 (User request)** because that matches the examined advertising paths and its working setup flow. It is not a dedicated pairing flag, an authentication mode, or the Wi-Fi/BLE-only selector. Network selection occurs later in the app; selecting **None** skips the Wi-Fi join.

## 3. Identification and authentication

### `0x0101` — probe / identity

| TLV | Role | Status |
|---|---|---|
| `0x0101` | Length-prefixed identity data (reported name, MAC, firmware and related fields) | Captured; detailed offsets require per-device validation |
| `0x012C` | Additional identification field observed in some responses | Captured; unresolved |

Do not fabricate firmware subversions or device IDs from an app screen if they are absent from the captured BLE message.

### `0x0128` — already-associated mutual authentication

Observed TLVs include `0x0122` (device challenge), `0x0123` (authentication response), and `0x012A` (application probe/challenge). The previously verified host digest construction is:

```python
import hashlib
host_proof = hashlib.sha1(device_challenge + mac_ascii + kl_ascii).digest()
```

| Input | Encoding |
|---|---|
| `device_challenge` | 16 raw bytes from current device exchange |
| `mac_ascii` | Lowercase MAC address as ASCII, preserving separators |
| `kl_ascii` | Existing association key, ASCII bytes; **never publish** |
| `host_proof` | 20-byte SHA-1 digest |

Prior analysis reported three exact digest matches in BeamO traces. The supplied Swift code additionally verifies the reciprocal device proof. This mechanism requires an **authorized, existing association key**; it does not defeat or bypass encryption.

#### Body Scan 2 — TLS authentication and measurement retrieval

Body Scan 2 (model 19) uses TLS 1.3 over BLE for authenticated WPP communication.

Observed properties:

| Property | Observation |
|---|---|
| TLS version | TLS 1.3 |
| TLS client | Body Scan 2 |
| TLS server | Local BLE application |
| Cipher suite | `TLS_CHACHA20_POLY1305_SHA256` |
| Certificate algorithm | Ed25519 |
| Application protocol | WPP over TLS |

**Previously provisioned devices**

A previously provisioned Body Scan 2 can be accessed using valid, existing authentication material associated with that device, including:

- An account-specific TLS certificate and corresponding private key.
- The existing association key (KL).
- The existing advertiser key.

Using these credentials, an independent BLE implementation has successfully:

1. Established a TLS 1.3 connection.
2. Completed authentication.
3. Communicated with the device using WPP.
4. Retrieved stored measurement data.

The authenticated TLS connection has also been established successfully after a complete factory reset, before the device was re-associated with its previous account.

**Authentication versus provisioning**

These experiments establish that existing authentication material can be reused for independent communication with a previously provisioned device.

Subsequent experiments installed custom association KL values on BeamO and BS2 and retrieved measurements using matching independent clients. BS2 still required the Withings-issued account-specific TLS certificate and corresponding private key. A custom KL does not replace that TLS prerequisite.

The following remain unverified:

- Arbitrary replacement of BS2 TLS certificate/key material.
- Installation of a new accepted TLS certificate without manufacturer involvement.
- Independent replacement of advertiser keys in this particular BS2 access experiment; do not infer this solely from the custom-KL result.
- Complete factory-reset provisioning using entirely independently generated credentials, including TLS credentials and factory identity.

Local association-key replacement, TLS access, factory identity and complete provisioning are separate findings. See the [security overview](SECURITY_DESIGN.md#replaceable-association-kl-demonstrated-on-beamo-and-body-scan-2) for their boundaries.

See [Body Scan 2 TLS Authentication](BODY_SCAN_2.md) for additional details.

#### BPM Connect: `0x0128` authentication observations

During repeated BPM Connect pairing attempts, the device initiated an existing-association authentication exchange using WPP command `0x0128`.

The captured sequence was:

| Step | Direction | Command | Observed contents |
|---|---|---|---|
| 1 | Device → host | `0x0128` | TLV `0x0122` (35 bytes) |
| 2 | Host → device | `0x0128` | TLVs `0x012A` (6 bytes), `0x0123` (21 bytes), and `0x0122` (35 bytes) |
| 3 | Device → host | `0x0100` | Error TLV `0x0110`, reporting `0x0128` error `−6` |
| 4 | Host → device | `0x0110` | Subsequent command |
| 5 | Device → host | `0x0100` | Error TLV `0x0110`, reporting `0x0110` error `−5` |

Captured authentication error:

```text
01 01 00 00 0A 01 10 00 06 01 28 FF FF FF FA
```

The `0x0128` response reports signed error code `−6`.

The subsequent `0x0110` response reports signed error code `−5`.

Both errors were returned promptly. The official application remained on its configuration screen until a later application-level timeout.

**Interpretation:** The precise cause of error `−6` remains unresolved. The captures do not establish that the association key was incorrect or that a BLE transport timeout caused the authentication failure.

A later connection in the longer BPM Connect capture successfully completed provisioning without a visible repeat of this `0x0128` exchange on that connection.

### `0x09B2` / `0x09C1` — device proof and secure-update negotiation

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

The documented BPM Vision Wi-Fi setup includes three `0x09B2` stages; the independent BLE-only path used two. These are not `0x0128` existing-association exchanges. The reason for every repeat is not established.

---

#### Body Smart: `0x09C1` behavior

During initial provisioning, Body Smart responds to the empty `0x09C1` request with a WPP error rather than the `0x0961` and `0x09D3` TLVs observed on BeamO and BPM Vision.

Request:

```text
01 09 C1 00 00
```

Response:

```text
01 01 00 00 0A 01 10 00 06 09 C1 FF FF FF FD
```

The response contains error TLV `0x0110`, identifying command `0x09C1` and reporting signed error code `−3`.

The provisioning sequence continues after this response.

**Observed compatibility difference:** BeamO and BPM Vision successfully respond to `0x09C1`, while the captured Body Smart firmware returns `−3`. This does not establish whether the difference is caused by firmware version, device capabilities, or provisioning state.

## 4. Provisioning and feature configuration

### `0x0134` — association keys

Installs account-association information and authentication
credentials, including the KL and advertiser key.

The command has been observed during provisioning on
multiple device families.

The source of the installed credentials is not established
by this BLE exchange. Their generation and distribution
are outside the scope of this reference.

The observed request contains two TLVs:

| TLV | Length | Contents |
|---|---:|---|
| `0x0135` | 37 bytes | Account ID followed by length-prefixed KL |
| `0x0136` | 33 bytes | Length-prefixed advertiser key |

#### TLV `0x0135` — account identifier and KL

| Offset | Size | Format | Description |
|---|---:|---|---|
| 0 | 4 | Big-endian `uint32` | Withings account ID |
| 4 | 1 | `uint8` | KL length |
| 5 | Variable | ASCII | KL |

In the analyzed captures, the KL is 32 ASCII bytes, preceded by the length byte `0x20`.

**The account ID is distinct from the user ID and device ID.** These identifiers must not be used interchangeably.

#### TLV `0x0136` — advertiser key

| Offset | Size | Format | Description |
|---|---:|---|---|
| 0 | 1 | `uint8` | Advertiser-key length |
| 1 | Variable | ASCII | Advertiser key |

In the analyzed captures, the advertiser key is 32 ASCII bytes, preceded by the length byte `0x20`.

#### Security considerations

The KL and advertiser key are sensitive association credentials. Never include actual credentials or unredacted ownership packets in public documentation, test fixtures, or examples.

### `0x010D` — session/configuration transfer

Command `0x010D` is associated with transferring session
and configuration information.

JSON structures have been identified in some configurations,
but the command's payload encoding should not be assumed
to be identical across device families.

The following is an illustrative configuration structure,
not a universal `0x010D` payload definition:

```json
{
  "body": {
    "ind": {"ft": ["<feature IDs from actual capture>"], "mcr": "<captured value>"},
    "sp": {"users": [{"id": "<user ID>", "ft": ["<per-user feature IDs>"]}]}
  }
}
```

**Cross-device limitation:** Body Smart and Body Scan 2
both exhibit session-configuration stages during provisioning.
This does not establish that their payloads have identical
serialization, field layouts, or transport requirements.

Body Scan 2 exchanges occur within its TLS-protected
communication channel.

**The JSON above is a schematic field map, not a captured packet or a valid provisioning payload.** Preserve all unknown keys and original types in an actual extractor. Keep account IDs, user IDs, and target IDs consistently remapped while preserving their respective identity relationships. Do not assume account IDs and user IDs are interchangeable. Target `0` remains `0`; on the inspected BeamO firmware it is the Guest/no-selected-user slot, not an inherited global default.

### `0x09C3` — secondary settings

Target selection can span WPP frames. Preserve the current target across frames and apply the transfer on the empty `0x0100` marker. Command context matters: TLV `0x0145` is a target here, but a signal ID in `0x0148`.

| TLV | Length | Interpretation | Evidence |
|---|---:|---|---|
| `0x0145` | 4 | Target ID, BE `uint32`; `0` Guest on BeamO firmware 781; nonzero per-user; other models require verification | Captured / tested |
| `0x09D5` | 12 | Two leading BE32 fields (zero in documented examples), BE16 feature ID, BE16 value | Captured / firmware-backed; leading-field semantics unresolved |
| `0x0100` | 0 | Marker/status | Captured |

**Constructed encoding example (not from a capture):** set feature 27 (`0x001B`) to 1 for target 0 (Guest in the inspected BeamO path):

```hex
01 09 C3 00 18
   01 45 00 04 00 00 00 00
   09 D5 00 0C 00 00 00 00 00 00 00 00 00 1B 00 01
```

`0x0018` is the 24-byte TLV payload length (8 + 16). This example illustrates the observed field encoding; it does **not** claim that one command alone enables a device feature. Primary `ind.ft`, any per-user JSON feature lists, and secondary target-specific values are distinct layers. The analyzed BeamO session JSON has no named-user `ft` fields; effective profile tags arrive later over WPP.

### BeamO feature IDs and firmware behavior

The following feature labels and device behaviors are distinguished: a label alone does not establish retention, activation or eligibility.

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


### BPM Vision feature-profile qualification

Firmware 221 accepts profile tags **12, 27, 95, 96 and 97**. ECG selection can still check legacy tag 4 before fallback 80; a consumer checking a tag does not prove the profile writer accepts it. The documented target-0 transfer contained a target and completion marker, with **no `0x09D5` feature entries**. Do not infer that the session indicator list `57, 83, 84, 85, 106, 107` was sent as device-profile tags. See [BPM Vision provisioning](BPM_VISION.md).

### BPM Vision: classification-region commands

| Command | Direction | Purpose |
|---|---|---|
| `0x014D` | Host ↔ device | Get stored BP classification region |
| `0x014E` | Host → device | Set BP classification region; accepts 0 (EU) or 1 (US) |

These handler meanings are firmware-established for BPM Vision 221; a standalone exchange is not demonstrated by the documented setup capture. The setting is persistent record `0x011F`, not wire TLV `0x011F`. Session JSON `body.ind.mcr` can update the same selection. Wi-Fi country and locale are separate settings, and this selection is not an ECG/Afib entitlement or demonstrated retail-market unlock. Full details: [BPM Vision](BPM_VISION.md#7-blood-pressure-classification-region).

### `0x050C` / `0x050D` — display-screen configuration

Body Smart supports a separate display-configuration exchange
following the main session configuration.

Observed operations:

| Command | Operation | Evidence |
|---|---|---|
| `0x050D` | Query screen configuration | Captured |
| `0x050C` | Set screen configuration | Captured |

The `0x050C` configuration contains repeated TLV `0x0516`
records.

| Field | Observed format | Status |
|---|---|---|
| TLV type | `0x0516` | Confirmed |
| TLV value length | 18 bytes | Confirmed for observed records |
| Value bytes 0–3 | Big-endian screen identifier | Partially decoded |
| Value bytes 4–17 | Additional screen configuration | Unresolved |

The observed screen identifiers, in transmission order, were:

`66, 68, 116, 54, 40, 302`

These identifiers have not been reliably mapped to individual
user-visible screens.

The presence of a screen configuration record does not
necessarily establish that the corresponding screen is enabled.

Screen configuration is distinct from the main session transfer
and from secondary feature configuration (`0x09C3`).

These observations are specific to the investigated Body Smart
configuration and should not be assumed to apply identically
to other device families.

### Body Scan 2: decoded screen protocol version 1

Do not project the Body Smart uncertainties above onto the separately decoded BS2 path. Its `0x050D` capability response carries `0x0206 = BE32(16)` (maximum screen count) and `0x0961 = u8(1)` (screen protocol version). Here TLV `0x0961` has screen-negotiation context, distinct from its update-negotiation use.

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


### Captured setup order (representative; not universal)

```text
0x0101 → 0x09B2 → 0x09C1 → 0x0134 → 0x09B2
       → 0x010D → 0x0108 → 0x011A → 0x09C3
       → 0x0112 / 0x0113 / 0x0110
```

Additional Body Smart observations establish that display
configuration can be performed separately from session and
feature configuration, using `0x050D` and `0x050C`.

The representative sequence above is not a complete command
trace for every device family.

Body Scan 2 uses a TLS-protected transport for its observed
authenticated WPP exchanges. Similar provisioning stages
do not imply identical command ordering or payload encoding.

The independent provisioning experiment did **not** transmit Wi-Fi provisioning messages or communicate with vendor servers.


## 5. Stored numeric measurements: `0x010F`

**Request (implemented):** TLV `0x0114` with value `01 00` (`GET_ALL` in the supplied code).

```hex
01 01 0F 00 06 01 14 00 02 01 00
```

| Response TLV | Length | Meaning |
|---|---:|---|
| `0x0116` | Variable | New measurement/session header; BE `uint32` user ID at offsets 6–9; BE `uint32` session ID in final four bytes |
| `0x0117` | 8 | Numeric measurement belonging to current session |
| `0x0993` | 1 | Stethoscope position code associated with current session (when present) |
| `0x0100` | 0 | Logical inventory terminator |

**`0x0117` eight-byte layout:**

| Byte offset | Size | Type |
|---:|---:|---|
| 0 | 4 | Signed BE `int32` mantissa |
| 4 | 2 | BE `uint16` measurement type |
| 6 | 2 | Signed BE `int16` decimal exponent |

`value = mantissa × 10^exponent`. Unknown measurement types must be preserved rather than guessed. The inventory `0x0116` header is **not** the same structure as the signal-transfer `0x0116` metadata below.

## 6. Binary signals: `0x0147` and `0x0148`

### `0x0147` — fetch pending FIFO head

**Request:** no TLVs, exactly:

```hex
01 01 47 00 00
```

**Response:** accumulate WPP messages associated with `0x0147` until TLV `0x0100` terminates the logical transfer.

| TLV | Value size | Meaning / layout | Status |
|---|---:|---|---|
| `0x0116` | 23 | Signal ID BE `uint32` at offset 0; parent session ID BE `uint32` at offset 19; intervening 15 bytes not fully decoded | Implemented |
| `0x0143` | 8 | Opaque signal descriptor; retain byte-for-byte for ACK | Implemented |
| `0x0146` | 12 | Signal header; expected total binary payload length BE `uint32` at offset 4 | Implemented |
| `0x0144` | Variable | First byte `N`, followed by **exactly N** waveform bytes | Implemented |
| `0x0100` | 0 | End of signal; if no signal metadata/data, empty queue | Implemented |

**Constructed TLV chunk example (not captured):** `01 44 00 04 03 AA BB CC` encodes three waveform bytes `AA BB CC` preceded by the count byte `03`.

**Validation:** require correct metadata/descriptor/header sizes; verify each chunk count; concatenate only the data bytes; reject overrun and require assembled length to equal the declared length before considering transfer complete. The supplied assembler caps expected length at 64 MiB.

### `0x0148` — acknowledge and advance

**Request TLVs:**

| TLV | Length | Value |
|---|---:|---|
| `0x0145` | 4 | Signal ID BE `uint32` |
| `0x0143` | 8 | Exact eight descriptor bytes received in `0x0147` |

**Constructed WPP request (illustrative ID and descriptor, not a captured packet):**

```hex
01 01 48 00 14
   01 45 00 04 00 00 00 01
   01 43 00 08 00 0D 01 F4 00 02 10 02
```

This is a **state-changing** acknowledgment: the next `0x0147` can return the next pending signal. It does **not** transmit a numeric queue offset. Whether the device deletes or merely marks the acknowledged signal is unknown. A read-only client omits `0x0148` and therefore only inspects the current FIFO head.

**Recommended safe sequence:** `0x0147` → validate → persist binary file durably → read back and compare → save metadata → **only with authorization** send `0x0148` → await response → repeat.

### Associating a recording with its measurement

The signal `0x0116` parent ID (offset 19) matches the numeric inventory `0x0116` session ID (final four bytes). Join by **ID**, not by timestamp or arrival order. A `0x0993` position code may annotate a stethoscope session (implemented codes include heart 15–19, lung 20–27, general 28).

### Observed binary formats

| Signal | Descriptor / codec | Decoding supported in supplied source |
|---|---|---|
| ECG | Descriptor `00 0D 01 F4 00 02 10 02` | Two interleaved signed 16-bit **little-endian** streams at 500 frames/s; raw/filtered labels provisional |
| Stethoscope | G.711 A-law | 8-bit compressed mono audio, 4,000 samples/s; decode to signed 16-bit PCM |

The waveform illustrations in the repository were generated from recovered recordings. The examples are for **binary format demonstration**, not medical interpretation. Other descriptors remain possible.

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

## 7. Wi-Fi (capture documentation only)

These messages were observed in official-app setup captures; they are **not used by the independent BLE-only provisioning runner**.

| Command / TLV | Observed function | Limitations |
|---|---|---|
| `0x0102` response / `0x0103` | Network scan entries | Network name may be sensitive |
| `0x0103` request / `0x0104` | `[SSID length:1][SSID][password length:1][password]` | **Never publish raw payload** |
| `0x0103` response / `0x0106` | First byte: setup status | Only `0x02` associated with displayed Wi-Fi authentication failure in experiment |
| `0x0103` response / `0x010A` | Additional network/device data | Mostly unknown |
| `0x0109` / `0x010D`, `0x010E` | Interface settings / Wi-Fi enable controls in the inspected firmware | Other internal fields remain model-dependent |

Observed `0x0106` first-byte values included `0x00` (successful BPM Vision case), `0x02` (BeamO case with displayed authentication failure), and `0x03` / `0x05` (**unknown failure meanings**). These Wi-Fi status bytes are **not** WPP general error codes.

## 8. General errors and unresolved areas

External independent documentation describes **command `0x0100`** containing **TLV `0x0110`**, with the originating command and signed 32-bit error code. Reported codes include:

| Code | External description |
|---:|---|
| `-2` | Busy |
| `-3` | Unsupported |
| `-4` | Rejected |
| `-5` | Unauthenticated |
| `-8` | Invalid arguments |
| `-9` | Arguments not set |

The general-error layout and **−3 unknown/unsupported command** result are now live-observed on BeamO for 0x096D/0x096E. The remaining descriptions derive from external references and are not established as exhaustive or universally applicable. Preserve the original error bytes and command context.

**Open questions:** complete device-proof metadata and service validation policies; exact per-device identity subfield offsets; some provisioning completion commands; additional signal descriptors; the internal FIFO pointer representation; whether ACK deletes or only marks recordings; arbitrary-ID historical retrieval; meanings of unknown feature IDs and Wi-Fi status bytes.

Additional unresolved areas include the complete binary layout of Body Smart display configuration (`0x050C`), the mapping of screen identifiers to user-visible screens, cross-device session-configuration serialization, and Body Scan 2 certificate trust-policy requirements.

## 9. Research and publication guidance

- Record **device model, observed firmware, capture source, command, direction, and offset** for every new claim.
- Separate **captured hex** from **constructed demonstration packets**; do not silently promote an implementation assumption to protocol fact.
- Keep unknown TLVs as raw bytes in private local analysis, but redact secrets and identifying content in published output.
- Never publish KL, advertiser keys, account identifiers, SSIDs/passwords, raw personal databases, or unsanitized packet captures.
- Do not assume a command works identically on another model or firmware.
- Treat `0x0148` as state-changing and potentially irreversible from the perspective of pending synchronization.

See [PROTOCOL.md](PROTOCOL.md) for the full experimental narrative, caveats, and reproduction roadmap. This project is independent educational research; it is not affiliated with Withings, does not defeat encryption, and is provided without warranty. Released code is under the repository's MIT license.


## BS2 response framing and unit operations

The [BS2 configuration-response table](PROTOCOL.md#bs2-configuration-responses-and-completion-framing) adds firmware-1831 acknowledgment shapes for `0x0104`, `0x0109`, `0x010D`, `0x011A`, `0x0134`, `0x050D`, `0x09C3`, `0x050C`, `0x0112` and `0x0113`. In particular, five-byte header-only replies and nine-byte replies containing an empty `0x0100` TLV are distinct. Feature and menu transfers retain state across WPP frames until their logical end marker.

For unit command `0x0112`, TLV `0x0119` is six bytes: operation `u8`, status `i8`, category `BE16`, unit code `BE16`. The linked protocol section records accepted categories/codes and contextual error statuses. Empty request command `0x0131` remains unresolved; no correct successful response is claimed.


## Device-local database and runtime references

DBLIB record IDs are separate from WPP command and TLV namespaces. The expanded catalogues are maintained with their devices: [BeamO records](BEAMO.md#dblib-record-catalogue) and [Body Scan 2 records](BODY_SCAN_2.md#dblib-record-catalogue). They distinguish stored records, RAM caches and generated diagnostic entries. In particular, record `0x013B` is a per-profile feature table; record `0x012B` is a length-prefixed certificate container; record `0x011F` is classification region. Equal numeric values do not establish equivalence to similarly numbered WPP operations.

The [BS2 native-runtime observations](BODY_SCAN_2.md#boot-and-native-synchronization-observations) corroborate separate flash/RAM database exports and log/raw-data maintenance stages. These are native device transfers, not additional WPP commands. Firmware monthly NHS/EDA profile context is documented in the [BS2 reference](BODY_SCAN_2.md#per-user-monthly-nhs-and-eda-context).


## Custom-screen image transfer

Command `0x0152` uses content metadata `0x0148`, three-byte image metadata `0x095D`, length-prefixed image chunks `0x095E`, and empty completion TLV `0x0100`. The [protocol format and evidence limits](PROTOCOL.md#bs2-custom-screen-images-command-0x0152) describe the bitmap sizing and nine-byte completion reply. Pixel bit order and polarity remain unresolved. This command is not DBLIB record `0x0152`.
