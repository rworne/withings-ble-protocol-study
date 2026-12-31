# Body Scan 2: protocol, provisioning, menus and firmware

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

See also the **Body Scan (`WBS08`) vs. Body Scan 2 (`WBS15`)** comparisons: [executive summary](WBS08_VS_WBS15_EXECUTIVE_SUMMARY.md), [technical comparison](WBS08_VS_WBS15_COMPARISON.md), and [claims vs. direct evidence](WBS15_CLAIMS_VS_EVIDENCE.md).

Updated: December 20, 2026

- [Scope and version coverage](#scope-and-version-coverage)
- [Architecture and ordered setup](#architecture-and-ordered-setup)
- [BLE transport and WPP framing](#ble-transport-and-wpp-framing)
- [TLS transport, certificates and offline access](#tls-transport-certificates-and-offline-access)
- [Connection authentication and credential roles](#connection-authentication-and-credential-roles)
- [Association and session transfer](#association-and-session-transfer)
- [Network, locale, region and units](#network-locale-region-and-units)
- [Device and per-user feature provisioning](#device-and-per-user-feature-provisioning)
- [Per-user menus and screen configuration](#per-user-menus-and-screen-configuration)
- [Device authentication for server sessions](#device-authentication-for-server-sessions)
- [Firmware requests, approval and update transfer](#firmware-requests-approval-and-update-transfer)
- [Authenticated local measurement retrieval](#authenticated-local-measurement-retrieval)
- [Recorded ECG and risk-result fields](#recorded-ecg-and-risk-result-fields)
- [Firmware revision history](#firmware-revision-history)
- [Measurement algorithms and sensor calibration](#measurement-algorithms-and-sensor-calibration)

- [Main processor and hardware security capabilities](#main-processor-and-hardware-security-capabilities)
- [Display firmware and glyphs](#display-firmware-and-glyphs)
- [Per-user monthly NHS and EDA context](#per-user-monthly-nhs-and-eda-context)
- [Raspberry Pi 4 pairing emulator](#protocol-emulator)
- [Serial debug interface](#serial-debug-interface)
- [Boot and native synchronization observations](#boot-and-native-synchronization-observations)
- [Completion, limitations and remaining questions](#completion-limitations-and-remaining-questions)

## Scope and version coverage

This reference consolidates Body Scan 2 / WBS15 transport, authentication, setup, feature provisioning, user menus, firmware updates and identified measurement behavior. Body Scan 2 is model **19** in the account-service model context; `WBS15` is its device-family code. These identifiers have different roles from a manufacturing identifier or an individual device identity.

This is an independent interoperability document, not an official Withings specification. Wire-format findings, observed outcomes, constructed examples and unresolved behavior are distinguished throughout. Complete independent factory-reset provisioning has **not** been demonstrated.

| Material | Version scope |
|---|---|
| TLS handshake and certificate-acceptance observations | 1781 |
| Detailed feature-table lookup, accepted-ID insertion and measurement gates | Detailed 1811 findings; corresponding accepted-ID, ECG-selection, profile-lookup and weight-cap behavior also established in 1831; accepted-ID set checked in 1781 |
| Detailed structured-menu replacement and persistence | 1811 |
| Eighteen-byte menu decoder | 1811 and 1831 |
| Secure-update handler structure and error handling | 1781, 1811 and 1831 |
| Device-proof signing path and direct network-secret path | Version-qualified findings in the relevant sections |
| Body-composition and calibration changes | 1781 → 1811 → 1831 |

All account/device identities, private credentials, signatures and firmware-download access suffixes are omitted or replaced. Numeric users 100001–100003, account 200001 and association 300001 are synthetic aliases. Original private material and firmware packages are not included.

## Architecture and ordered setup

Three participants have different responsibilities:

| Participant | Responsibility |
|---|---|
| Client | Establish transport, authenticate, request authorized configuration, select the applicable setup systems, serialize WPP and handle responses |
| Service | Supply account/device association state, session configuration, profile settings, screen configuration and update offers/approval material |
| Scale | Authenticate peers, answer challenges, parse WPP, assemble multi-packet transfers, persist supported configuration and enforce measurement/update rules |

The client has separate connection, handshake, setup, Wi-Fi, synchronization and upgrade coordinators. A system appearing in a coordinator's ordered plan does not mean that the system emits a command for every device. Capabilities, association state, pending synchronization and returned settings control which work is performed.

Consequently, a compatible implementation needs a **state machine**, not a recording replay. Fresh challenges, server-selected values and legitimate credentials cannot be replaced by constants from an earlier installation.

### Ordered setup systems

The setup coordinator branches on whether a specific user ID was supplied.

### Account-level branch: no supplied user ID

```text
Identity
Account Association
Device Sync
Association Key
Set Session
Feature Mask
Localization
Screens Set
Feature Tags
Weight Unit
Temperature Unit
```

### User-level branch: a supplied user ID

```text
Identity
User Association
User Set
Device Sync
Association Key
Set Session
Feature Mask
Localization
Screens Set
Feature Tags
Weight Unit
Temperature Unit
```

The user-level branch additionally schedules the shared framework's classification, workout-status, wear-position, shortcut, luminosity, glance, workout-screen, hand-position, time, goal, alarm, tracker-unit, notification, temperature-calibration and activity-class systems. These are **generic capability-gated steps**, not a claim that the scale implements watch-specific settings.

The sequence above is the ordered setup-system plan. It does not incorporate every operation of the outer installation UI, every server round trip, Wi-Fi selection or an optional firmware-update cycle into a single verified chronological transcript.

Notable consequences:

- Session transfer precedes menu transfer in this plan.
- Menu transfer precedes the separate feature-tag system.
- Account association and user association are different branches.
- Returning to an already installed device can follow synchronization rather than installation.
- A dedicated feature refresh schedules Set Session followed by Feature Tags; a feature update need not repeat full setup.

### Configuration objects

| Returned object | Client use | WPP destination |
|---|---|---|
| Association response: `accountid`, `associationid`, `kl`, `advertise_key` | Establish/store authorized association state | Association-key installation uses `0x0134`; do not confuse account and association IDs |
| Session document | Transfer the applicable scale/profile configuration | `0x010D`, with `0x0112` chunks |
| `device_features`, `user_features[].featureids` | Build device/profile feature records | `0x09C3`, target `0x0145`, records `0x09D5` |
| `user_screens[].screens`, optional device/custom screen configuration | Build ordered screen objects and any required custom-content transfers | Capability negotiation `0x050D`; structured list `0x050C` / `0x0516` |

Do not send an entire feature endpoint response as the session document, or send screen JSON verbatim as a screen-list payload. The client transforms these objects into different wire structures.

## BLE transport and WPP framing

The application side acts as the TLS server; the scale acts as TLS client. Account-context selection precedes protected WPP communication. The TLS transport characteristic is:

```text
Service:        00000000-0000-5749-5448-494E47530000
Characteristic: 00000005-0000-5749-5448-494E47530000
```

Discover characteristics by UUID rather than assuming fixed ATT handles. BLE fragments, TLS records and WPP frames have separate boundaries.

```text
WPP frame:
    version:u8 | command:BE16 | payload_length:BE16 | payload

TLV inside payload:
    type:BE16 | value_length:BE16 | value[value_length]
```

The established frame version is `1`. Frame length excludes its five-byte header; TLV length excludes its four-byte header.

An empty TLV `0x0100` terminates several logical configuration transfers. It is distinct from command `0x0100`. Buffer and parse complete frames, while keeping logical transfer state across frames.

### Command index

| Command | Role | Important structures / qualification |
|---|---|---|
| `0x09BF` | TLS/account-context selection | Mode TLV `0x0961`, context string TLV `0x0207`; precedes protected WPP |
| `0x0101` | Probe/identity | Identity TLV `0x0101`; authentication may be required before identity continuation |
| `0x0128` | Existing-association authentication | Challenge/proof TLVs `0x0122`, `0x0123`, application information `0x012A` |
| `0x0111` | Connection reason | Distinct from measurement/profile settings |
| `0x0105` | Battery information | Battery response structure |
| `0x09B2` | Device challenge/proof | Request `0x09C2`; response `0x09C3`, `0x09C4` |
| `0x09C1` | Secure firmware-update start | Response `0x0961`, `0x09D3`; distinct from `0x09B2` |
| `0x0102` | Wi-Fi scan | Network-entry structures; credentials omitted |
| `0x0103` | Wi-Fi configuration | Credential/result structures; no actual values published |
| `0x0108` | Wi-Fi country | TLV `0x0108`; separate from medical classification region |
| `0x011A` | Language/locale | TLV `0x0121` |
| `0x010D` | Session/profile configuration | Length-prefixed chunk TLV `0x0112`; completion TLV `0x0100` |
| `0x0112` | Additional setup/settings stage | Exact stage contents are context-dependent |
| `0x0113` | Setup completion stage | Do not treat as proof that every feature was activated |
| `0x0110` | Disconnect | Response/completion distinct from feature application |

This is a command index, not a universal packet order. Operations may recur during installation or synchronization.

| Additional command | Purpose |
|---|---|
| `0x050D` | Query menu capability/count and screen protocol version |
| `0x050C` | Transfer the ordered screen list using `0x0516` records |
| `0x09C2` | Submit secure-update approval in `0x09D4` |
| `0x0967` | Announce firmware and negotiate transfer position |
| `0x0968` | Transfer firmware chunks and exchange progress |
| `0x0151` | Associated reboot operation |

Command and TLV identifiers have separate namespaces. Command `0x0112` is not session-chunk TLV `0x0112`; command `0x0135` is not automatically ownership TLV `0x0135`. TLV `0x0145` targets a profile in feature configuration but has a different meaning in other command contexts.

## TLS transport, certificates and offline access

An accepted certificate in the documented authentication context had these properties:

| Property | Observed value |
| --- | --- |
| Format | X.509 v3 |
| Subject | Account-specific identity |
| Issuer | `WBS15` |
| Public key | Ed25519 |
| Certificate signature | Ed25519 |
| Validity | Approximately 99 years |
| Basic constraints | `CA:FALSE` |
| Extended key usage | TLS server and client authentication |

The subject identifies an account rather than a particular scale. Controlled two-account testing on firmware `1781` documents the structure and device-side enforcement of these manufacturer-issued account-level certificates (see [Account-level certificate characteristics and normal-vs-pairing authorization](SECURITY_DESIGN.md#account-level-certificate-characteristics-and-normal-vs-pairing-authorization); retrieval methods and key data are omitted): certificates use `CN=account:<account-id>`, are Ed25519-signed by the model-specific CA (`WBS15` for model `19`; `WBS16` for model `20`), carry ~99-year validity (August 2125 / November 2125), and use distinct keys across separate accounts.

### Certificate acceptance outcomes

Three configurations were presented to both a previously paired device and a fully factory-reset device:

| Presented certificate | Result |
| --- | --- |
| Previously accepted certificate | TLS handshake completed |
| Reconstructed certificate with a new keypair, preserving identity fields and extensions | Rejected |
| Reconstructed certificate retaining the accepted public key, but with a different certificate signature | Rejected |

Rejected certificates produced the TLS fatal alert **`bad_certificate` (42 / `0x2A`)**. The alternative certificates retained the subject, issuer, serial number, validity period, and extensions of the accepted certificate.

Separate two-account testing on firmware `1781` further confirms distinct **normal-operation vs. pairing-mode** authorization policies:

| Device state | Account certificate (both `CN=WBS15`-signed) | Result |
| --- | --- | --- |
| Normal operation | Associated account (Account A) | TLS 1.3 + WPP `0x0128` + `GET_ALL` succeeded |
| Normal operation | Unassociated account (Account B), with or without Account A's ID at init | Rejected with **`bad_certificate`** |
| Pairing mode | Unassociated account (Account B) | TLS 1.3 established; received `0x0101` (`TLVs=0101,012c`), WPP auth not completed |
| After failed pairing | Account A / Account B | Account A stayed authorized (`GET_ALL` succeeded); Account B rejected with **`bad_certificate`** |

These results show that matching certificate metadata—or even reusing the accepted public key—is not sufficient, and that **normal operation additionally rejects unrelated valid `CN=WBS15`-signed account certificates**; the exact internal check enforcing that additional normal-mode rejection has not yet been traced.

### Handshake and offline behavior

1. Connect over BLE, discover the appropriate GATT attributes and enable notifications.
2. Send pre-TLS initialization with account context.
3. Receive the scale's TLS `ClientHello`.
4. Complete the application's TLS-server handshake with an accepted certificate and matching private key.
5. Exchange WPP inside TLS application records.

The documented successful negotiation was TLS 1.3 with `TLS_CHACHA20_POLY1305_SHA256`. An unacceptable certificate was rejected before encrypted provisioning commands could proceed.

An already accepted account certificate completed TLS without internet connectivity, including after a full factory reset. This demonstrates offline **TLS authentication**, not complete offline account association or setup. The long certificate validity does not establish indefinite access or an unlimited credential lifetime.

On macOS, CoreBluetooth peripheral identifiers changed between discovery sessions. Discover the device afresh and use the resulting peripheral object. Advertised names are not authenticated device identities.

Earlier uncertainty about whether session configuration used text or binary structures is superseded by the session and TLV formats below. While the manufacturer-issued certificate structure, validity period, tampered-certificate outcomes, and normal-vs-pairing acceptance policies are now documented above and in [SECURITY_DESIGN.md](SECURITY_DESIGN.md#account-level-certificate-characteristics-and-normal-vs-pairing-authorization), whether an independent revocation mechanism exists and complete offline enrollment remain unresolved.

## Connection authentication and credential roles

The connection coordinator's named systems are **Probe**, **Connection Reason**, and **Identity**. The handshake coordinator separately handles account-context/SNI selection. Their existence does not establish one universal order of all transport and application operations in every installation.

Relevant operations:

| Command | Purpose |
|---|---|
| `0x09BF` | Account-context selection; mode `0x0961` and context string `0x0207` |
| `0x0101` | Probe/identity |
| `0x0128` | Existing-association authentication |
| `0x0111` | Connection reason |
| `0x0105` | Battery information |

The context string is of the form `account:<ACCOUNT_ID>`. The account identity, association identity and individual measurement-user identity are different categories.

Existing-association authentication uses a host proof of the form:

```text
SHA1(binary_device_challenge || MAC_ASCII || KL_ASCII)
```

The exact text representation matters. A hexadecimal-looking textual key must not automatically be converted to raw bytes. The reciprocal device proof is separate. TLS credentials, association keys and the device's server-session signing key are also separate.

### Connection reason

Command `0x0111` returns TLV `0x0118` with a big-endian uint16 reason. The examined BS2 1831 advertising paths pass **1 (User request)**, which is why the emulator uses that default. A state-dependent WUP condition can replace the reply with **9 (WUP synchronization request)**. Neither value selects Wi-Fi versus BLE-only setup.

The [shared reason table](COMMAND_REFERENCE.md#0x0111--connection-reason) also defines **2 (Device request)** and distinct firmware-update reasons. Reason 2 is not established as a dedicated pending-measurements flag; the communication handler considers synchronization and firmware state separately. Defined shared constants do not establish that BS2 emits every reason.

### Separate credential roles

| Credential or field | Role established here |
|---|---|
| Device factory/network secret | Input to the appropriate secret/nonce session calculation |
| KL/shared association key (`ZSECRETKEY`) | BLE association challenge-response authentication |
| Advertiser key (`ZADVERTISEKEY`) | Recognizing protected BLE advertisements |
| Account session | Account operations; not interchangeable with a device session |
| Device session | Select/authenticate the device context used for the firmware offer |

KL and the advertiser key are distinct from the separate `secret` property consumed by the legacy web-session builder. Neither should be silently substituted for it.

During account association, a response can provide `associationid`, `accountid`, `kl` and `advertise_key`. Those fields establish association material, not the presence of the separate factory secret or device signing key. Real values and identities are intentionally omitted.

## Device-held information

The device uses locally held credentials for authentication. The protocol description covers the role of each exchange. Internal credential locations and lookup procedures are omitted.

## Association and session transfer

Command **`0x0134`** installs the separate association and advertiser values.

| TLV | Value layout | Length rule |
|---|---|---|
| `0x0135` | `owner_id:BE32 \| secret_length:u8 \| secret_text` | `5 + secret_length` |
| `0x0136` | `key_length:u8 \| advertiser_key_text` | `1 + key_length` |

A compatible 32-character representation gives:

```text
TLV 0x0135:
    <OWNER_ID_REDACTED:4> | 20 | <SECRET_TEXT_REDACTED:32>

TLV 0x0136:
    20 | <ADVERTISER_KEY_TEXT_REDACTED:32>
```

For those lengths, the TLV values occupy 37 and 33 bytes; with both TLV headers the WPP payload is 78 bytes, and the complete frame is 83 bytes. The secret and advertiser key are separate values. Their contents, acquisition and distribution are not specified here.

The credential owner field must not be confused with the target user ID in a feature-setting message. The exact upstream owner-ID correspondence for a particular installation is not asserted without a matching transaction.

### Association response example

This is a partial structural illustration with synthetic identifiers and redacted credentials, not a complete replay payload.

```json
{
  "status": 0,
  "body": {
    "accountid": 200001,
    "associationid": 300001,
    "kl": "<REDACTED_ASSOCIATION_KEY>",
    "advertise_key": "<REDACTED_ADVERTISER_KEY>"
  }
}
```

### Session/profile document transfer

Each session data structure is TLV `0x0112` with a length-prefixed text chunk:

```text
chunk_length:u8 | chunk_text[chunk_length]
```

Remove the length byte from **each** chunk before combining content. A 64-byte TLV value, for example, can contain one length byte and 63 content bytes. That is a valid encoding example, not an assertion about chunk counts in an unavailable setup transcript.

The logical sequence is:

```text
0x010D with one or more 0x0112 data structures
    [additional complete WPP frames as needed]
0x010D with empty 0x0100 completion structure
0x010D device response
```

The receiver maintains document parsing state across chunks and finalizes it at completion. Session data can include owner/session information, user profiles, classification region, locale, time settings and other configuration. Actual credentials, profile contents and personal values are omitted.

A partial session/profile JSON illustration appears in [Partial session document](#partial-session-document) in this section. Preserve real field types and unknown fields in authorized documents; the feature response is not interchangeable with the session document.

The client fragments the session text and sends the completion marker after the data chunks. This describes a logical transfer, not a required BLE notification size. A complete session document still requires the authorized profile fields and values; the inline illustration is not a replacement payload.

### Partial session document

This partial structural example uses synthetic identifiers and is not a complete session replay payload.

```json
{
  "status": 0,
  "body": {
    "sessionid": "<REDACTED_SESSION_TOKEN>",
    "ind": {
      "mcr": 1
    },
    "sp": {
      "users": [
        {
          "id": 100001,
          "fn": "Example User A",
          "sn": "A"
        },
        {
          "id": 100002,
          "fn": "Example User B",
          "sn": "B"
        },
        {
          "id": 100003,
          "fn": "Example User C",
          "sn": "C"
        }
      ]
    }
  }
}
```

## Network, locale, region and units

| Setting | Operation | Qualification |
|---|---|---|
| Wi-Fi scan | `0x0102` | Network discovery is separate from medical eligibility |
| Wi-Fi configuration | `0x0103` | Credentials are omitted from examples |
| Wi-Fi country | `0x0108` / `0x0108` | `operation:u8, status:u8, length:u8, country_text`; operations 0=set, 1=get, 2=delete |
| Language/locale | `0x011A` / `0x0121` | Length-prefixed presentation-language string |
| Weight unit | `0x0112` / `0x0119` | Separate unit structure; command `0x0112` is not session-chunk TLV `0x0112` |

The Wi-Fi coordinator separately defines settings-query, scan and localization systems. User choice/network operations also involve surrounding installation UI. Do not infer the timing of all network steps from the setup coordinator alone.

### Region storage

Classification region (`mcr`) is stored under persistent configuration key **`0x011F`**, independently of the feature-tag table. The reviewed application path accepts values **0** and **1** and persists changes. This must not be confused with the Wi-Fi country setting.

The existence of the field does not establish which server-side policy selected it. Device identity, user authorization and regional eligibility must not be collapsed into one inferred region switch.

## Device and per-user feature provisioning

Configuration has separate device-level, named-user, explicit profile-0 and measurement-behavior layers. No universal AND, OR or inheritance rule is established between them.

### Feature transfer format and transaction

Command **`0x09C3`** carries the following structures.

| TLV | Value length | Value structure |
|---|---:|---|
| `0x0145` | 4 | `target_user_id:BE32` |
| `0x09D5` | 12 | `start_time:BE32 \| end_time:BE32 \| feature_id:BE16 \| status:BE16` |
| `0x0100` | 0 | Apply/completion marker |

The first two BE32 fields are `start_time` and `end_time` Unix timestamps (`0` when unset). The final BE16 `status` field uses bit `0` (mask `0x0001`) as the active flag (`0` inactive, `1` active). The profile table and boolean lookups described in this document retain/use the ID/value pair; they do not establish a device-side scheduling rule for those time fields.

A target selection groups the feature records that follow it. Target selection and the logical transfer can span several complete WPP frames. Keep the selected target across frame boundaries until another target is selected or the transfer ends.

For the reviewed configuration path:

1. Select a target with `0x0145`.
2. Clear that target's working profile slot before adding its supplied records.
3. Accept only supported IDs, up to the per-profile capacity.
4. Preserve target and record-count state across subsequent message fragments/frames.
5. Apply/persist the assembled table when the empty `0x0100` marker arrives.
6. Return a response for `0x09C3`.

Consequently this operation is not necessarily a single-tag patch of an otherwise immutable profile. Sending a new target block can replace that profile's working record set. Unsupported IDs may be skipped even when the command receives an acknowledgment.

The following is a **constructed serialization example**, not an actual setup packet. It encodes tag4 on for reserved target0, with zero time fields:

```hex
01 09 C3 00 18
   01 45 00 04 00 00 00 00
   09 D5 00 0C 00 00 00 00 00 00 00 00 00 04 00 01
```

The payload is 24 bytes: an eight-byte target TLV and a sixteen-byte feature TLV. A separate completion frame would be:

```hex
01 09 C3 00 04 01 00 00 00
```

### Accepted profile tags

Versions 1781 and 1811 accept this ten-ID set in the reviewed profile-tag insertion paths:

```text
50, 67, 59, 78, 87, 4, 12, 27, 61, 30
```

An acknowledgment does not prove that an unsupported tag was retained. A feature name likewise does not establish that the device implements or exposes that feature.

| ID | Feature name | Body Scan 2 behavior |
|---:|---|---|
| **4** | ECG SW1 | Legacy ECG activation/analysis path and algorithm selection |
| **12** | ECG Requires Review | Separate review/result-handling state associated with hidden ECG presentation; not the user ECG authorization switch |
| **27** | ECG SW2 | Preferred newer ECG analysis variant when enabled |
| **30** | Electrodermal Activity | Changes nerve-response/EDA-related measurement and display configuration |
| **50** | Pacemaker Mode | Changes measurement modes through a dedicated pacemaker-mode branch |
| **59** | Japan Mode | Changes the reviewed software weight-cap behavior from 200 kg to 150 kg |
| **61** | WBS Auto | Participates in automatic measurement/long-mode eligibility checks alongside elapsed time, other modes and measurement state |
| **67** | Athlete Mode | Supplies an athlete-mode parameter to body-composition/BIA processing |
| **78** | WBS Sudo Instant Result | Selects an immediate-result path associated with Sudoscan/EDA processing |
| **87** | PWV Instant Result | Controls a configuration choice associated with vascular/PWV instant results |

The instant-result names do not specify calculation formulas. Pacemaker-mode configuration is not a demonstration of medical safety. The software weight-cap behavior does not by itself establish the hardware's load capacity.

### Referenced features outside the accepted set

Some additional feature checks exist but the corresponding IDs are not accepted through the reviewed insertion paths:

| ID | Name | Identified behavior / limit |
|---:|---|---|
| **49** | Eyes-Closed Mode | A cross-profile helper can search for this ID; acceptance through the reviewed configuration paths is not established |
| **48** | Pregnancy | Referenced in measurement/long-mode restrictions |
| **98** | Always display the BIA values | A profile-0 check affects BIA error-handling behavior |

These may be retained, legacy or otherwise inaccessible paths. Do not infer that transmitting one of these IDs enables the corresponding behavior.

IDs **3, 15 and 34** are also outside the accepted set, even though they occur in a returned device/user configuration discussed below. Returned configuration and the subset used by the device must remain distinct.

### Profile storage and lookup

The feature table supports **nine profile slots**, with capacity for **twelve tag records per slot**. Twelve is storage capacity; the accepted set contains ten IDs.

Each profile slot occupies **52 bytes**: a four-byte user identifier and twelve four-byte tag records. The table is **468 bytes (`0x1D4`)** and uses persistent configuration key **`0x013B`**. These storage dimensions are separate from the big-endian WPP wire representation.

Each profile slot has a user identifier and tag ID/value pairs. The normal lookup matches the requested profile exactly. It does not automatically inherit profile 0's value when a named user's tag is missing.

The presence-aware lookup distinguishes:

- Missing tag: `−1`.
- Existing tag, off: success with output value 0.
- Existing tag, on: success with output value 1.

The boolean consumers discussed here use the stored value's low bit. This observation must not be generalized to every WPP setting.

Some operations explicitly request **profile 0**, including the Japan-mode weight-cap check and the PWV instant-result configuration check. An explicit profile-0 lookup is not a generic inheritance rule for all users.

### Cross-profile lookup uses the first occurrence

A separate helper searches all nine slots for a tag and returns the value of the **first matching record**. It does not combine all profiles into “on if any profile is on.”

| Earlier slot | Later slot | Result |
|---|---|---:|
| Tag off | Same tag on | 0 |
| Tag on | Same tag off | 1 |
| Tag absent | Tag on | 1 |

The existence of this helper does not establish that every feature uses it, or that an unsupported tag can be installed through normal provisioning.

### ECG variant selection

The ECG selector follows this rule for the requested user:

```text
if tag 27 is on:
    select ECG SW2 (27)
else if tag 4 is on:
    select ECG SW1 (4)
else:
    select basic/no-library variant (80)
```

| User tags | Selected variant |
|---|---:|
| Neither listed | 80 |
| `4=1` | 4 |
| `27=1` | 27 |
| `27=0, 4=1` | 4 |
| `27=1, 4=1` | 27 |

This is enabled-value fallback. An explicitly off 27 permits the selector to try 4. Activation and other measurement checks must be considered separately.

For the relevant ECG signal type (`0x82`), the associated version selection is:

| Variant | Algorithm version |
|---|---|
| Basic variant | 0 from the version helper |

A zero version return does not mean that no signal processing of any kind occurs.

### ECG Requires Review is separate

Tag **12** is named **ECG Requires Review** and has a separate result-handling check. It must not be relabeled as the user ECG authorization switch.

The device owner confirms that **Body Scan 2 also records the hidden ECG while withholding the waveform and results from the user**, as observed on BeamO. This establishes the scale's hidden presentation behavior. It does not establish the full review-clearing workflow or make tag 12 the user ECG authorization switch.

No independently established standalone Afib authorization ID is claimed here. User activation, review state, algorithm selection and backend eligibility are separate concepts.

### Approved-user provisioning state

The device owner confirms that Body Scan 2 is the only scale in the supplied configuration context and that **all three named users have ECG approved and unlocked**.

The repeated returned configuration has the following states:

| Feature | Device-level state | Each of the three approved users |
|---|---:|---:|
| 3 — SpO2 Non-Medical | On | On |
| 4 — ECG SW1 | **Off** | **On** |
| 12 — ECG Requires Review | On | Not listed |
| 34 — Pulse Wave Velocity | On | On |
| 30 — Electrodermal Activity | On | On |
| 50 — Pacemaker Mode | Off | Off |
| 67 — Athlete Mode | Off | Off |
| 87 — PWV Instant Result | On | Not listed |
| 61 — WBS Auto | On | On |

The important ECG comparison is:

```text
Device:        ECG SW1 off; ECG Requires Review on.
Approved user: ECG SW1 on; ECG Requires Review not listed.
```

This establishes that a device-level tag4 value of off does not universally prohibit approved users from using ECG. It is inconsistent with treating that value as a mandatory global AND gate. The exact-profile ECG selector separately supports selecting a named user's enabled tag4.

This is an observed **approved-user state**, not proof that manually changing tag4 reproduces the complete authorization workflow. Nor does the table imply that every returned ID is retained by the device: IDs3 and34 are outside the accepted set discussed earlier.

The returned device-level and user-level states are established; their exact transformation into a particular official WPP write is not claimed. Different configuration contexts must not be silently merged into one set of installed values.

### Japan-mode software weight cap

The reviewed weight-cap behavior checks tag59 for **profile 0**:

```text
tag59 off or absent: maximum 200 kg
 tag59 on:           maximum 150 kg
```

Representative checked cases:

| Input | Profile-0 setting | Output |
|---:|---|---:|
| 149 kg | Tag absent | 149 kg |
| 175 kg | Tag absent | 175 kg |
| 250 kg | Tag absent | 200 kg |
| 149 kg | `59=1` | 149 kg |
| 175 kg | `59=1` | 150 kg |
| 175 kg | `59=0` | 175 kg |

These describe the software cap, not a physical load test or personal measurements.

### Device and named-user feature JSON example

This example preserves the documented feature configuration while using synthetic profile aliases. Session fields and feature values must not be merged by an assumed universal inheritance rule.

```json
{
  "status": 0,
  "body": {
    "device_features": [
      {
        "id": 3,
        "active": true
      },
      {
        "id": 4,
        "active": false
      },
      {
        "id": 12,
        "active": true
      },
      {
        "id": 34,
        "active": true
      },
      {
        "id": 30,
        "active": true
      },
      {
        "id": 50,
        "active": false
      },
      {
        "id": 67,
        "active": false
      },
      {
        "id": 87,
        "active": true
      },
      {
        "id": 61,
        "active": true
      }
    ],
    "user_features": [
      {
        "userid": 100001,
        "featureids": [
          {
            "id": 3,
            "active": true
          },
          {
            "id": 4,
            "active": true
          },
          {
            "id": 34,
            "active": true
          },
          {
            "id": 30,
            "active": true
          },
          {
            "id": 50,
            "active": false
          },
          {
            "id": 67,
            "active": false
          },
          {
            "id": 61,
            "active": true
          }
        ]
      },
      {
        "userid": 100002,
        "featureids": [
          {
            "id": 3,
            "active": true
          },
          {
            "id": 4,
            "active": true
          },
          {
            "id": 34,
            "active": true
          },
          {
            "id": 30,
            "active": true
          },
          {
            "id": 50,
            "active": false
          },
          {
            "id": 67,
            "active": false
          },
          {
            "id": 61,
            "active": true
          }
        ]
      },
      {
        "userid": 100003,
        "featureids": [
          {
            "id": 3,
            "active": true
          },
          {
            "id": 4,
            "active": true
          },
          {
            "id": 34,
            "active": true
          },
          {
            "id": 30,
            "active": true
          },
          {
            "id": 50,
            "active": false
          },
          {
            "id": 67,
            "active": false
          },
          {
            "id": 61,
            "active": true
          }
        ]
      }
    ]
  }
}
```

## Per-user menus and screen configuration

Before sending menu content, the screen system can query command `0x050D`.

The established scale response supplies:

| TLV | Value | Meaning |
|---|---|---|
| `0x0206` | `BE32(16)` | Maximum screen count advertised by this handler |
| `0x0961` | `u8(1)` | Partner-screen protocol version |

The client reads both values. Its structured screen-list branch is selected when the required settings are present and the returned version is `1`; there is also an older data-list branch. The version field is a screen protocol version, not firmware revision 1.

The screen system can skip a transfer when it considers device screens already synchronized. After successful work, a supported pending-screen-sync flag is cleared. Therefore, a missing screen transfer during a later connection is not proof that menu provisioning has ceased to exist.

Custom text/image content is transferred separately using command `0x0152`. See the [custom-screen bitmap format](PROTOCOL.md#bs2-custom-screen-images-command-0x0152); an ordered screen list alone is not the image payload.

### Structured menu records and replacement

Command **`0x050C`**, repeated TLV **`0x0516`**, each with exactly **18 value bytes**:

| Offset | Width | Field |
|---:|---:|---|
| 0 | 4 | Screen/app identifier, big-endian unsigned 32-bit |
| 4 | 4 | Target user identifier, big-endian unsigned 32-bit |
| 8 | 4 | Start timestamp, big-endian unsigned 32-bit |
| 12 | 4 | End timestamp, big-endian unsigned 32-bit |
| 16 | 1 | Embedded screen identifier |
| 17 | 1 | Screen source |

The client-side screen objects carry these six fields. Missing optional start/end dates become zero in the structured-record builder. Supplied dates are converted to Unix seconds and then unsigned integers; fractions are truncated. Identifiers must fit the corresponding widths. The structured builder skips objects missing the required web-service identifier, embedded identifier or screen-source value.

**Version scope:** the 18-byte receiver format is established for 1811 and the same decoder is present in 1831. The detailed replacement and persistence behavior below is established for the reviewed 1811 handler; matching decoder bytes alone do not establish every surrounding behavior in another release.

### Example with invented identity

Screen 66, embedded screen 11, source 1, target user 100001, no time bounds:

```text
Screen ID:   00000042
User ID:     000186A1
Start:       00000000
End:         00000000
Embedded ID: 0B
Source:      01
```

Complete constructed WPP frame:

```hex
01 05 0C 00 16
   05 16 00 12
      00 00 00 42 00 01 86 A1
      00 00 00 00 00 00 00 00 0B 01
```

Completion is a separate logical marker:

```hex
01 05 0C 00 04 01 00 00 00
```

These are encoding examples, not sufficient instructions to install a factory-reset scale. No real user is represented. The complete selected 11-entry screen list appears in the [ordered user-menu JSON example](#ordered-user-menu-json-example) in this section.

### Where rank, status and parent information go

There are **no separate rank, activation-status or parent-ID fields** in this 18-byte structure. Screen order is represented by record order in the submitted list. Selection/status handling, dependencies and ordering must occur before this serialization boundary. Their exact complete upstream policy is not established merely by the record format.

Do not append `rank`, `parent_screen_id` or `deactivable_status` to the wire structure. In particular, `deactivable_status: 6` is not embedded screen 6, nor a six-byte field.

### Receiver behavior

1. Create a working copy of the current user/configuration table when processing the first screen record.
2. Match the target user against an existing user slot.
3. The first record for a matched user clears that user's working screen list.
4. Append subsequent records for that user in arrival order, including across complete WPP payload/frame boundaries.
5. Retain at most 16 screen entries for the matched profile in this handler.
6. Preserve the existing embedded-screen lists of profiles not touched by the transfer.
7. At the empty `0x0100` marker, perform the configuration commit and release the working transfer state.

The working user table has eight user slots in this path. Do not confuse that with the separate feature table's nine slots, which include profile-0 handling.

For `source == 1`, the stored screen entry retains the **embedded screen byte**. For other sources, it retains the **32-bit screen/app identifier**. Nonembedded records also participate in separate custom-content bookkeeping. An arbitrary non-1 source is not thereby established as a valid, supported custom-screen type.

An omitted profile is not an instruction to erase its menu. An explicit protocol for clearing a profile to a genuinely empty list is not established here; do not assume that sending only a completion marker does that. Likewise, a screen-list record is not a substitute for installing the corresponding user/profile first.

### JSON structure

The complete inline screen configuration below preserves all screen records, field values and ordering for three profiles. Only the user identifiers are replaced, using the same aliases as the other examples. This is a sanitized configuration example, rather than a constructed list of hypothetical selections.

| Field | Meaning and limits |
|---|---|
| `body.user_screens` | Separate menu configuration for each user |
| `userid` | Target user; synthetic aliases 100001–100003 in this document |
| `screens` | Ordered screen records belonging to that user |
| `id` | Screen/configuration identifier; distinct from `embeddedid` |
| `source` | Screen-source discriminator; all records in this example use 1 |
| `embeddedid` | Embedded screen identifier consumed with its source; not a feature tag |
| `rank` | Explicit display ordering; contiguous ranks beginning at 1 in these lists |
| `parent_screen_id` | Relationship to another screen's `id`; not its embedded ID |
| `deactivable_status` | Optional activation/deactivation status code; values 2 and 6 occur here, but their exact flag meanings are not established |
| `body.device_screens` | Separate device-level list; empty in this configuration |

An omitted optional status is not an explicit zero or an explicit enabled flag. Do not reinterpret `deactivable_status: 2` or `6` as a Boolean. Similarly, an empty device-level list does not mean that the users have no screens. Some screen responses can contain empty user lists; their interpretation requires the operation's context and cannot automatically be treated as a command to erase a menu.

### Actual ordering by profile

Each row below identifies the screen at that rank, using `id / embeddedid`. All have `source: 1`. A dash means that the profile has no entry at that rank.

| Rank | Profile 100001 | Profile 100002 | Profile 100003 |
|---|---|---|---|
| 1 | 66 / 11 | 66 / 11 | 66 / 11 |
| 2 | 109 / 2 | 116 / 1 | 116 / 1 |
| 3 | 116 / 1 | 54 / 16 | 54 / 16 |
| 4 | 54 / 16 | 41 / 15 | 58 / 12 |
| 5 | 302 / 22 | 253 / 20 | 118 / 3 |
| 6 | 253 / 20 | 466 / 26 | 65 / 10 |
| 7 | 466 / 26 | 58 / 12 | — |
| 8 | 58 / 12 | 118 / 3 | — |
| 9 | 118 / 3 | 465 / 25 | — |
| 10 | 465 / 25 | 464 / 23 | — |
| 11 | 464 / 23 | 65 / 10 | — |

The first two example profiles each have 11 records; the third has 6. The first profile includes screens 109/2 and 302/22, while the second instead includes 41/15 and 65/10. Screen 58/12 explicitly names screen 118 as its parent in all three lists. The child precedes that parent in rank order; do not reorder the list merely to put parents first.

Screen 66/11 has `deactivable_status: 6` for all three profiles. Screen 65/10, present in profiles 100002 and 100003, has status 2. These are configuration status values, not the feature IDs 6 and 2.

### Scale-side behavior

The per-user screen representation has separate source and screen-value fields. In the embedded-source path (`source: 1`), the scale uses the embedded screen value in its measurement-selection logic. It also has an explicit no-screen-list path that skips measurements in that selection routine. Consequently, the menu participates in measurement selection as well as display selection; it is not safe to describe every entry as purely cosmetic. Other feature, user and measurement conditions still apply.

The reviewed profile representation reserves 16 eight-byte screen entries. This is an internal representation limit for that version, not a claim that the application's picker always offers 16 choices or that every source has the same identifier width. The embedded-source path reads a byte-sized screen value; another source path handles a wider value.

The application separately models scale screens, embedded screen IDs, screen sources and activation status. These distinctions support keeping the JSON fields separate. A generic device-screen-type label refers to a different concept and must not be used as a shortcut to name scale metric screens.

### User-visible menu labels and selected-profile alignment

The supplied full menu, in its displayed order, is:

1. Weight
2. BMI
3. Fat Mass
4. Muscle Mass
5. Visceral Fat
6. Body Water
7. Bone Mass
8. ECG 6-Lead
9. SpO2
10. Pulse Wave Velocity
11. Heart Rate
12. Vascular Age
13. Nerve Response
14. Weather
15. Air Quality

The supplied selected menu has 11 entries, matching the first profile's record count and order. The table below aligns those labels positionally with profile alias **100001**. The selections and labels are user-confirmed; the ID-to-name associations are inferred from that ordered alignment, rather than independently verified for each identifier.

| Selected rank | Screen ID | Embedded ID | User-visible label |
|---|---|---|---|
| 1 | 66 | 11 | Weight |
| 2 | 109 | 2 | BMI |
| 3 | 116 | 1 | Fat Mass |
| 4 | 54 | 16 | Muscle Mass |
| 5 | 302 | 22 | Visceral Fat |
| 6 | 253 | 20 | ECG 6-Lead |
| 7 | 466 | 26 | SpO2 |
| 8 | 58 | 12 | Pulse Wave Velocity |
| 9 | 118 | 3 | Heart Rate |
| 10 | 465 | 25 | Vascular Age *(firmware `embeddedid=25` dispatches to `icg`/`ICG`)* |
| 11 | 464 | 23 | Nerve Response |

Body Water, Bone Mass, Weather and Air Quality are not selected in the supplied menu. Component 11's embedded-screen dispatch table (detailed under [Display firmware and glyphs](#display-firmware-and-glyphs)) resolves all four IDs plus `41/15` and `65/10`: **`10` = `weather`** (`65/10`), **`14` = `WATER`** (Body Water), **`15` = `BONE`** (`41/15`, Bone Mass), and **`21` = `aqi`** (Air Quality). It also shows `465/25` dispatches to `icg`/`ICG`, whereas **`18`** is the `VA` screen.

Under this alignment, the explicit parent relationship connects Pulse Wave Velocity (screen 58) to Heart Rate (screen 118). This is consistent with a cardiovascular grouping, but the relationship does not by itself establish all display or measurement dependencies.

The JSON example deliberately keeps its original field structure. This label table is explanatory metadata, not an additional field that the scale is known to accept.

### Ordered user-menu JSON example

This example retains the documented screen ordering with synthetic profile aliases.

```json
{
  "status": 0,
  "body": {
    "user_screens": [
      {
        "userid": 100001,
        "screens": [
          {
            "id": 66,
            "source": 1,
            "embeddedid": 11,
            "deactivable_status": 6,
            "rank": 1
          },
          {
            "id": 109,
            "source": 1,
            "embeddedid": 2,
            "rank": 2
          },
          {
            "id": 116,
            "source": 1,
            "embeddedid": 1,
            "rank": 3
          },
          {
            "id": 54,
            "source": 1,
            "embeddedid": 16,
            "rank": 4
          },
          {
            "id": 302,
            "source": 1,
            "embeddedid": 22,
            "rank": 5
          },
          {
            "id": 253,
            "source": 1,
            "embeddedid": 20,
            "rank": 6
          },
          {
            "id": 466,
            "source": 1,
            "embeddedid": 26,
            "rank": 7
          },
          {
            "id": 58,
            "source": 1,
            "embeddedid": 12,
            "parent_screen_id": 118,
            "rank": 8
          },
          {
            "id": 118,
            "source": 1,
            "embeddedid": 3,
            "rank": 9
          },
          {
            "id": 465,
            "source": 1,
            "embeddedid": 25,
            "rank": 10
          },
          {
            "id": 464,
            "source": 1,
            "embeddedid": 23,
            "rank": 11
          }
        ]
      },
      {
        "userid": 100002,
        "screens": [
          {
            "id": 66,
            "source": 1,
            "embeddedid": 11,
            "deactivable_status": 6,
            "rank": 1
          },
          {
            "id": 116,
            "source": 1,
            "embeddedid": 1,
            "rank": 2
          },
          {
            "id": 54,
            "source": 1,
            "embeddedid": 16,
            "rank": 3
          },
          {
            "id": 41,
            "source": 1,
            "embeddedid": 15,
            "rank": 4
          },
          {
            "id": 253,
            "source": 1,
            "embeddedid": 20,
            "rank": 5
          },
          {
            "id": 466,
            "source": 1,
            "embeddedid": 26,
            "rank": 6
          },
          {
            "id": 58,
            "source": 1,
            "embeddedid": 12,
            "parent_screen_id": 118,
            "rank": 7
          },
          {
            "id": 118,
            "source": 1,
            "embeddedid": 3,
            "rank": 8
          },
          {
            "id": 465,
            "source": 1,
            "embeddedid": 25,
            "rank": 9
          },
          {
            "id": 464,
            "source": 1,
            "embeddedid": 23,
            "rank": 10
          },
          {
            "id": 65,
            "source": 1,
            "embeddedid": 10,
            "deactivable_status": 2,
            "rank": 11
          }
        ]
      },
      {
        "userid": 100003,
        "screens": [
          {
            "id": 66,
            "source": 1,
            "embeddedid": 11,
            "deactivable_status": 6,
            "rank": 1
          },
          {
            "id": 116,
            "source": 1,
            "embeddedid": 1,
            "rank": 2
          },
          {
            "id": 54,
            "source": 1,
            "embeddedid": 16,
            "rank": 3
          },
          {
            "id": 58,
            "source": 1,
            "embeddedid": 12,
            "parent_screen_id": 118,
            "rank": 4
          },
          {
            "id": 118,
            "source": 1,
            "embeddedid": 3,
            "rank": 5
          },
          {
            "id": 65,
            "source": 1,
            "embeddedid": 10,
            "deactivable_status": 2,
            "rank": 6
          }
        ]
      }
    ],
    "device_screens": []
  }
}
```

Menu ordering must be preserved independently of parent relationships.

## Device authentication for server sessions

```text
authentication_hash = SHA256(MAC + ":" + stored_secret + ":" + server_nonce)
```

That request specifies `hashmethod=sha256`. It is separate from both the legacy MD5 calculation and the newer BLE challenge/proof path described below. A model can contain more than one authentication path; “newer device” does not mean “only one authentication mechanism.”

No write of this factory secret has been established as part of the normal account-association sequence documented here. That supports treating it separately from keys installed during ordinary pairing. The manufacturing process that originally chooses it is not established.

### Device-generated proof

The newer device-session request supplies challenge data, a device-produced signature and a signature-method identifier. An illustrative partial request is:

```json
{
  "action": "new",
  "auth": "<REDACTED_DEVICE_MAC>",
  "hash": "<BASE64_DEVICE_SIGNATURE>",
  "challenge": "<BASE64_CHALLENGE_DATA>",
  "hashmethod": "2055",
  "mfgid": "<REDACTED_MANUFACTURING_ID>",
  "currentfw": "1831",
  "httpslink": "3",
  "appname": "wiscaleNG",
  "apppfm": "ios",
  "appliver": "202611052",
  "callctx": "foreground,syncForSCALEInstall"
}
```

In the BS2 path covered here:

1. The client sends platform-random challenge material using WPP command `0x09B2`.
2. The device adds its own random material.
4. The response carries challenge metadata and signature material in the corresponding WPP structures.
5. The client submits the encoded challenge/signature in the server-session request.

The method identifier is `0x0807`, decimal **2055**. The signature is supplied in the request's `hash` field; that field name does not mean it is the same type of hash as the legacy MD5 value.

### Confirmed distinction between BLE TLS and device proof

Additional protocol observations on December 1, 2026 establish the following:

- The examined account-specific certificate and matching Ed25519 private key were accepted for BLE TLS client authentication by the official application. Identity, connection-reason and battery exchanges then proceeded over the protected channel.
- The application subsequently requested a separate device proof using `0x09B2` / `0x09C2`. Acceptance at the TLS layer therefore does not satisfy this later stage.
- Three previously observed BS2 device-session proofs, each comprising a 64-byte signed message and a 64-byte signature, did **not** verify against that same account certificate's public key. This is direct evidence that those device proofs were signed with a different key.
- A response signed with the account key and using the identified proof structures, including the completion marker, did not advance setup. The application repeated its proof requests and eventually reported an error. Complete encrypted response records were observed arriving at the application's Bluetooth interface, so an omitted BLE fragment is not supported as the explanation for that exchange. These observations do not expose the exact server-side rejection reason.

The resulting credential distinction is: **BLE TLS access credential** authenticates the protected connection; **device-proof private key** produces the scale's later device-identity signature. A certificate permitting both TLS client and server authentication does not establish that its key is registered for device proof.

A standalone client would obtain the real device's proof and submit it when creating the session. Generating a fresh valid proof without the device, using only the credentials examined here, has not been established. Replay lifetime, nonce reuse and server enforcement are not assumed.

### Device-proof WPP structures

| TLV | Wire-level contents |
|---|---|
| `0x09C2`, request | Length-prefixed host challenge |
| `0x09C3`, response | Length-prefixed host challenge, length-prefixed 32-byte device-generated value, four-byte metadata field |
| `0x09C4`, response | Length-prefixed 64-byte signature |
| `0x0100`, response completion | Empty TLV marking the end of the logical proof response |

For the 32-byte challenge form, the length prefix is `20` (hex). A 64-byte signature uses prefix `40`. Prefix bytes are framing and are not part of the signed challenge message. The identified response ends with the four bytes `01 00 00 00`: TLV type `0x0100`, length zero. This is a completion structure inside command `0x09B2`, not command `0x0100`.

For a 32-byte host challenge and a 32-byte device-generated value, the complete response has:

| Structure | Value bytes | Including TLV header |
|---|---:|---:|
| `0x09C3`: host length + host bytes + device length + device bytes + metadata | 70 | 74 |
| `0x09C4`: signature length + signature bytes | 65 | 69 |
| `0x0100`: completion | 0 | 4 |
| Total WPP payload | | **147** |

With the five-byte WPP header, the complete frame is **152 bytes**. The application parser stores the challenge reply and signature fields, and marks the exchange finished when it encounters `0x0100`. An omitted completion marker can leave the logical exchange unfinished even when both data fields have arrived.

The identified proof is Ed25519 over:

```text
host_challenge_bytes || device_generated_bytes_32
```

This device proof is separate from the account certificate used in TLS, the KL-based existing-association proof and the firmware-update challenge. The exact conversion of these response fields into every upstream provisioning request is outside the established WPP mapping here.

## Firmware requests, approval and update transfer

Firmware handling has four independent layers: connection authentication, device-session creation, update approval, and transfer/image validation. Satisfying one is not proof that the others have succeeded.

### Request identity and account attribution

**Requesting a firmware offer or secure-update approval is not anonymous.** The authenticated flow identifies a particular device, not merely a product family or firmware revision:

- Device-session creation uses the stored hardware MAC identity in the authentication request, together with device-specific authentication/proof material. The firmware-offer request then carries the resulting device session identifier.
- The approval signature covers that same stored MAC identity as well as the firmware hash and current challenge. Approval is therefore explicitly device-bound.
- The service can also observe the connection's source network address. A randomized BLE advertising address does not anonymize the stored device identity used by the authenticated service flow.

These are identity and correlation properties of the protocol, not a claim about particular logging, retention or monitoring practices. They establish that the request can be attributed to the associated hardware and account, not which person physically initiated it.

The account certificate, its private key, KL and advertiser key are not all necessarily transmitted in each firmware request. The private key is used for the applicable cryptographic operation rather than being sent as a request field; the session and association provide the correlation. Downloading an already obtained file URL from a CDN is a separate operation from obtaining the authenticated device-bound firmware offer or approval.

### Firmware offer request

```http
POST https://scalews.withings.net/cgi-bin/v2/firmware
Content-Type: application/x-www-form-urlencoded
```

JSON below is a readable representation of **URL-encoded form fields**, not a JSON HTTP-body requirement:

```json
{
  "action": "getupdate",
  "sessionid": "<REDACTED_DEVICE_SESSION>",
  "currentfw": "1830",
  "httpslink": "1",
  "final": "0",
  "challenge": "<REDACTED_DEVICE_UPDATE_CHALLENGE>",
  "callctx": "foreground,Upgrade,WBS15",
  "appname": "wiscaleNG",
  "apppfm": "ios",
  "appliver": "<APPLICATION_BUILD>"
}
```

This is an illustrative field arrangement. Operation context varies; use the actual challenge and session required by the authorized operation. `final=0` occurs in documented requests, but its complete semantics are unresolved. Some other device paths use different `httpslink` values; do not generalize this example across transports.

The authenticated device session selects the device. Lowering `currentfw` can cause an available offer, but does not select an arbitrary historical version. Changing the `WBS15` context token while keeping a session is not established as a target-model override. Status 0 without a usable URL is not a download offer.

### Firmware response

```json
{
  "status": 0,
  "body": {
    "url": "https://cdnfw.withings.net/wbs15/wbs15_1831_REDACTED.bin",
    "version": "1831",
    "md5": "<MD5_HEX>",
    "sha1": "<SHA1_HEX>",
    "signature": "<FIRMWARE_SIGNATURE_HEX>",
    "sha512": "<SHA512_HEX>"
  }
}
```

The final filename component is access information and is intentionally redacted. The corresponding earlier names are `wbs15_1811_REDACTED.bin` and `wbs15_1781_REDACTED.bin`. These are identified revisions, not a continuously maintained latest-version list. Checksums and authorization signatures have different purposes.

### Embedded firmware-approval verification key

This is a **32-byte raw Ed25519 public key**, referenced by the secure-update verifier. It is public verification material; no corresponding private key is identified in the firmware image. Its bytes are identical across these revisions.

Cryptographically confirmed approved-message layout:

```text
SHA512_bytes[64] || stored_device_MAC_bytes[6] || current_update_challenge[32]
```

The resulting 102 binary bytes are verified with Ed25519. A firmware 1831 approval signature was successfully verified with this key and the corresponding message; the firmware file's SHA-512 matched the authenticated hash. A signature over this structure is not a signature directly over the whole firmware file. The key can verify approvals, not create them.

### Secure-update negotiation

The response uses mode/status-like TLV `0x0961` and a length-prefixed 32-byte field in TLV `0x09D3`. Its purpose and lifecycle are separate from `0x09B2`.

```text
0x09D3 value:
    20 | <32_CHALLENGE_BYTES_REDACTED>
```

Do not substitute the challenge from one operation for another merely because both have 32 bytes. A firmware-availability check is not proof that an image was transferred or installed. Download URLs, access tokens and actual challenge/signature values are not part of this publication.

The secure-update sequence is:

1. Initial device/server authentication negotiation uses `0x09B2`.
2. Secure-update negotiation uses `0x09C1`; the response includes `0x09D3`, carrying a length byte and a 32-byte random challenge.
3. The client submits `0x09C2` with structure `0x09D4`, containing two length-prefixed 64-byte fields: update hash material and signature material.
4. The device verifies the approval and responds with status in `0x0918`.
5. After acceptance, the client announces firmware and transfers chunks with `0x0967` / `0x0968`.

The firmware approval uses **Ed25519 over exactly 102 binary bytes**, concatenated in this order:

```text
SHA512_bytes[64] || device_MAC_bytes[6] || update_challenge_bytes[32]
```

| Offset | Length | Contents |
|---|---:|---|
| `0x00` | 64 | Binary SHA-512 value supplied with the firmware offer |
| `0x40` | 6 | Stored device MAC address, as six bytes in displayed address order |
| `0x46` | 32 | Update challenge generated for this negotiation |

Hexadecimal text, address colons, TLV headers and length-prefix bytes are **not** part of this signed message. The MAC here is the stored device identity, not a randomized BLE advertising address. The verifier requires an existing generated challenge and records approval only after successful verification.

The file-authentication chain is:

Consequently, verifying this signature directly over the firmware file, or using the WBS15 CA public key, is not the verification operation performed by this approval path. The `signature` field is an update authorization bound to the hash, device identity and challenge; it is not a signature over the firmware file alone. Actual device identifiers, challenges and approval signatures are intentionally omitted.

Observed failure handling includes:

| Condition | Handling |
|---|---|
| Missing `0x09D4` | `SIGN mandatory in SECURE FWUPDATE SIGN cmd` |
| Incorrect field lengths | `Sign info size mismatch` |
| Verification failure | `Hash sign mismatch`; status `2` |
| No generated challenge | `Secure update no random generated`; status `3` |
| Successful verification | Approval recorded; observed response status `0` |

The BS2 handler family has the same field-size requirements and error handling as the documented secure-update sequence. Its use in the encrypted live BS2 exchange is inferred from the matching implementation; a complete plaintext BS2 update transcript is not asserted here.

### Chunk transfer and resumption

| Command / TLV | Purpose |
|---|---|
| `0x0967` / `0x096E` | Announce image and transfer metadata |
| `0x0967` / `0x096F` | Obtain transfer position and chunk parameters |
| `0x0968` / `0x0970` | Send image chunks and exchange progress |
| `0x0151` | Associated reboot operation; state-dependent |

Transfer resumption is separate from approval. Approval from an earlier challenge must not be assumed reusable after a new challenge. Stored image/header/component consistency checks do not replace vendor authorization. CRC repairs alone do not satisfy the BS2 secure-update approval path.

### Older-device comparison

Older streaming implementations use `0x0401` to start/negotiate a transfer, raw data for image content, `0x0402` acknowledgements and `0x0403` completion. Body Smart has a demonstrated application-image path based on package/component CRC checks; that result must not be carried over to Body Scan 2. Presence of older handlers or the newer chunking commands does not establish an alternative BS2 installation path without secure approval.

### Standalone client and hardware dependence

Handle expired sessions by authenticating again. Status 501 with an invalid-session error means the session was rejected; it is not evidence about whether a requested model or revision exists. Avoid repeated identical requests after rejection. Preserve the offered filename, use `-2`, `-3`, etc. on collisions, finish downloads through temporary files, and keep account/session credentials out of CDN download requests.

Downloading an image is not installing it. Cross-model firmware compatibility is not established.

## Authenticated local measurement retrieval

Authenticated local retrieval has been demonstrated on a previously provisioned Body Scan 2, model 19, using existing legitimate authentication material.

The documented conversation established TLS 1.3 with `TLS_CHACHA20_POLY1305_SHA256`, completed the existing-association WPP authentication exchange, and retrieved stored measurements through **`0x010F` GET_STATE and GET_ALL** operations.

Returned records included session metadata (`0x0116`), numerical measurements (`0x0117`), additional attributes, and transfer completion (`0x0100`). A completion TLV must not be confused with a command to acknowledge, delete or permanently consume the returned records.

## Per-user monthly NHS and EDA context

| JSON field | Role in the reviewed processing path | Offset within a 380-byte profile slot |
|---|---|---:|
| `edamcgs` | EDA, current-month guided input | `0x15C` |
| `edamcr` | EDA, current-month non-guided input | `0x160` |
| `edamlgs` | EDA, previous-month guided input | `0x164` |
| `edamlr` | EDA, previous-month non-guided input | `0x168` |
| `nhsmcgs` | NHS, current-month guided input | `0x16C` |
| `nhsmcr` | NHS, current-month non-guided input | `0x170` |
| `nhsmlgs` | NHS, previous-month guided input | `0x174` |
| `nhsmlr` | NHS, previous-month non-guided input | `0x178` |

### PWV history and additional response fields

The returned session can also contain longer names such as `nhsmmrval`, `edammrval`, `escmmrval` and related timestamps. Those names are absent from the inspected firmware-1831 string/schema mapping; the response alone does not establish that this build consumes them. Likewise, the observed `ecg` field is not mapped by the inspected per-user descriptor list, and its numeric values are not assigned an authorization enum here.

Introductory guidance screens are tracked per user in a versioned per-user measurement-settings record (separate from the guided-measurement fields above). Each user slot stores `tuto_count` (incremented up to a cap of `255`): the first three uses (`tuto_count` `0–2`) select `tuto_state = 3`, and the fourth use onward (`tuto_count > 2`) selects `tuto_state = 2`. A separate `force_tuto_count` field is stored in the same slot; its display trigger remains untraced.

## Recorded ECG and risk-result fields

The following result enumeration applies to diagnosis type **`0x82` (130)** in the documented 1811 result path. It is a classification, not a score out of 100.

| Code | Firmware label |
|---|---|
| -3 | Hidden |
| -2 | Undefined |
| -1 | Not processed |
| 0 | Negative |
| 1 | Positive |
| 2 | Inconclusive |
| 3 | No signal |
| 4 | Other |
| 5 | Noise |
| 6 | Low Heart rate |
| 7 | high heart rate |
| 8 | Inconclusive US |
| 9 | Negative normal HR |
| 10 | Negative high HR |
| 11 | Positive normal HR |
| 12 | Positive high HR |
| 13 | No diagnosis |

These are stored result classifications, not a 0–100 score. The device result path carries handle ECG diagnosis and heart rate separately. This establishes a result path on the device, not the internal detection formula.

### Other risk fields

No trustworthy enum or producer-to-export mapping is established for **Checked Atrial Fibrillation** or **Hypertension Risk Notification**.

Do not apply type-130's meaning of code 4 (Other) to Checked Atrial Fibrillation: it is a separate exported measurement type. Likewise no conclusion that hypertension result 0 means normal follows from this mapping.

The existing CSV metadata description of Checked Atrial Fibrillation, and earlier comments calling it feature enablement, remain provisional pending a verified mapping.

## Firmware revision history

### 1831

Compared with 1811:

- Revised force-sensor temperature calibration, including additional calibration checks and failure handling.
- Added clock validation before scheduling temperature calibration.
- Retains the segment-level body-composition smoothing correction introduced in 1811.
- No additional body-composition formula adjustment has been identified.
- No change has been identified in the reviewed provisioning behavior.

**Expected relevance:** Weight measurement and temperature compensation. Changes in measured weight can indirectly influence body-composition estimates, but this should not be described as a confirmed BIA accuracy improvement.

### 1811

Compared with 1781:

- **Corrected fat-free mass versus muscle mass handling in segment-level body-composition smoothing.** These are distinct quantities: fat-free mass includes muscle and other non-fat tissue.
- **Corrected the normalization basis from fat mass + muscle mass to fat mass + fat-free mass.** The corresponding muscle proportion now uses muscle mass rather than fat-free mass as its numerator.
- **Corrected coordinated result handling.** Updates how the smoothing process places and reads fat-free and muscle values for individual segments, including the remaining segment derived from the totals. This is more than a change to display labels.
- No broader recalibration of the whole-body composition model has been established.

**Expected relevance:** Segment-level fat, fat-free mass and muscle results. This correction does not establish that whole-body estimates became more accurate or that all reported body-composition discrepancies were resolved.

### 1781

Baseline for this comparison; no earlier firmware is covered.

- Uses the earlier segment-level smoothing behavior corrected in 1811.
- Predates the additional force-sensor temperature-calibration handling identified in 1831.

**Interpretation:** The later segment-smoothing correction does not mean that every measurement recorded with 1781 is incorrect, or that every body-composition metric is affected.

These are unofficial, non-exhaustive differences. They do not establish better accuracy against reference measurements.

## Measurement algorithms and sensor calibration

### Proprietary BIA equations

The actual BIA measurement and body-composition prediction equations, coefficients, and complete algorithm implementations are proprietary and will not be published, just as credentials and other secrets will not be published. This document limits its discussion to high-level behavior, data flow, metric definitions, and identified changes between firmware revisions. The normalization ratios below explain fat, fat-free and muscle bookkeeping; they do not disclose the impedance-to-composition prediction equations.

### Force-sensor temperature calibration

1831 rejects a time before **December 18, 2024 at 00:00 UTC** when scheduling its temperature-calibration alarm. The diagnostic is:

```text
[FORCE] Invalid time, temp calib alarm not set
```

The corresponding 1811 scheduler lacks that check. Avoiding an uninitialized clock is a plausible purpose, not a documented product requirement.

Internal force-gauge temperature-calibration command **`0x57`** retains the four-byte request `01 00 0F 00`, while its expected response grows from **28 to 32 bytes**. This is an internal subsystem exchange, not WPP command `0x0057`.

Both success and failure diagnostics add `init_std`, alongside standard error, temperature delta and initial sensor temperature. Component 11 adds the corresponding `Init_std` field (`Std_error=%lu, Init_std=%lu)`). Its precise physical unit and numerical acceptance threshold remain unresolved; it is not a new body-temperature reading or a statement about displayed weight precision.

1831 checks the handle Hall-sensor state (internal command **`0x3E`**, 100 ms timeout) before calibration and again after a nominally successful response; failing either check aborts or rejects the result with failure code **`-6`**. The check passes only when the command succeeds and returns **`0`**. (By contrast, the measurement-screen-ready check is internal command **`0x4C`**.) It handles transport failure separately and initializes failure-report fields. The persistent calibration-record size in this path remains **24 bytes**.

The standard-error diagnostic changes from signed `%ld` to unsigned `%lu`. That formatting change does not establish different CSV precision.

### Body-composition algorithm identifiers

The identifier's encoding is not assumed to be a public semantic version.

### Segment smoothing correction in 1811

The correction concerns **historical post-calculation smoothing**, rather than an established replacement of the base BIA prediction model. The historical buffer has capacity for 16 records. Capacity does not mean 16 days or that all 16 records are present and usable.

The per-segment input triple represents **fat mass, fat-free mass, muscle mass**. The associated measurement identifiers are:

| ID | Meaning |
|---|---|
| 174 / `0xAE` | Segment fat mass in mass units |
| 173 / `0xAD` | Segment fat-free mass |
| 175 / `0xAF` | Segment muscle mass |

The normalization changes are:

```text
1781:
    denominator       = fat + muscle
    fat proportion    = fat / denominator
    muscle-path ratio = fat-free / denominator

1811 and retained in 1831:
    denominator       = fat + fat-free
    fat proportion    = fat / denominator
    muscle proportion = muscle / denominator
```

The corresponding reconstruction and caller change their second/third-field interpretation together. Segment fat is reconstructed from its fat proportion, fat-free mass is the remaining segment mass, and muscle is reconstructed from its muscle proportion. Four segments are processed in a loop; the fifth is derived from residual totals. The correction includes the fifth segment's fat-free/muscle destinations.

This is more than a display-label change. It also does not mean that two exported metric names were simply exchanged or that every measurement from 1781 is invalid. No numerical correction factor for historical user measurements is established.

### Body composition in 1831 versus 1811

The corresponding input/output path retains its arithmetic, field handling, error masks, output scaling and rounding in the examined regions. Inputs include sex, body mode, age, height, weight and impedance/phase values. Athlete-mode selection remains present without an identified new correction.

The result path covers fat mass, fat-free mass, water, muscle mass, bone mass, skeletal muscle, visceral-fat index, BMR, metabolic age, fat-mass index, muscle index and skeletal-muscle index. No new formula change is established in this path between 1811 and 1831.

The corresponding provisioning behavior retains the ten accepted feature IDs, ECG variant precedence, exact-user lookup, first-occurrence cross-profile lookup, missing-versus-off distinction and Japan-mode cap. The feature table remains nine 52-byte slots with twelve tag positions per slot. This does not establish every authorization/display workflow or every menu behavior in 1831.

No additional BIA accuracy improvement is established for 1831. Temperature-dependent weight changes can indirectly alter composition results because weight is an input; that dependency does not demonstrate a new fat/muscle model or corrected accuracy against reference measurements.

### BIA sweep, raw record `0xAC`, and metric audit (1831)

Static review of revision `1831` establishes the following high-level behavior (proprietary BIA equations, mux/register tables, and internal firmware/flash addresses are omitted):

- **13-frequency sweep (`1–800 kHz`):** the scale sweeps 8 electrode paths across 13 frequencies (`1`, `5`, `10`, `20`, `30`, `40`, `50`, `100`, `150`, `200`, `250`, `500`, `800 kHz`). **`500` and `800 kHz` are omitted by the body-composition adapter** and logged only to raw `0xAC`. On its **main body-composition path** (no separate feature-enable, debug, region, or subscription gate), revision `1831` runs a **four-parameter Cole-form curve fitter** over **`1–250 kHz` magnitudes** (`11` frequencies; `≥ 7 / 11` valid points per curve across 7 curves) and **`1–40 kHz` phases** (complex residuals; phase above `40 kHz` excluded by cutoff). On passing acceptance checks, fitted magnitudes replace the working inputs (including `5 / 50 / 250 kHz`) read by **all downstream routines**; on gate/fit failure, the original working record is restored as the **fallback**. The traced ordinary whole-body fat regression still reads `5 / 50 / 250 kHz` magnitude positions on a shared coefficient backbone with `WBS08`. This path was verified directly on synthetic inputs (accepts the curve fit and rewrites working inputs ahead of the regression; real-world accept/fallback rate on physical scans is not directly measurable from rounded exports alone). `1831` also adds sex-dependent upper clamping on the normalized height/impedance/weight term and an updated athlete helper.
- **Frequency label & position-ID cautions:** the lowest local-BIA table entry is stored as `5,000 Hz` (`5 kHz`), whereas some external notes label `z6` as `6.25 kHz`. In the firmware's position-name table, ID **`10` is `Left leg` and `11` is `Right leg`** (some external scripts swap them).
- **`500` & `800 kHz` failure handling:** failures at `500` or `800 kHz` have **zero numerical effect** on local body composition and cannot block computation or structured upload of lower frequencies, though they share the sweep loop's retry counter.
- **Raw record `0xAC` (48 bytes) and debug gating:** every sweep attempt emits a 48-byte raw `0xAC` record (timestamp, frequency, electrode/mux identifiers, high/low-current `Z` and phase, status/retry/mode metadata) to a local circular FIFO. `500`/`800 kHz` and raw `0xAC` records are **absent from ordinary structured BIA uploads** and appear in HTTP `type=5` or BLE raw-data dumps **only when debug-mask bit `0x10` is enabled** (`type=6` excludes `0xAC`).
- **"6-zone" / cellular age / ACM / metabolic efficiency audit (stock 1831):** outputs cover whole-body metrics, **5 segments** (left/right arm, left/right leg, and residual torso), and visceral-fat index (`[1.0, 20.0]`). No separate local abdomen/core zone, cellular age, active cell mass (ACM/BCM), or metabolic efficiency computation is present in stock `1831`. Firmware alone cannot establish whether the backend enables debug-mask bit `0x10`, consumes `0xAC` from `type=5` dumps, or computes additional metrics off-device.

## Firmware architecture

The package information below describes the tested firmware. Internal address maps are omitted.

### Main processor and hardware security capabilities

The mainboard photograph in the FCC documentation identifies the application/BLE MCU as **STM32WBA62PG**. Hardware sources are the [XNAWBS15 filing index](https://fccid.io/XNAWBS15) and its [internal photographs, part 1](https://fccid.io/XNAWBS15/Internal-Photos/Internal-Photos-1-9293457) and [part 2](https://fccid.io/XNAWBS15/Internal-Photos/Internal-Photos-2-9293458), hosted by an FCC-exhibit mirror.

This is an Arm **Cortex-M33** with TrustZone, rated up to **100 MHz**, with **1 MiB internal flash**, **256 KiB SRAM**, and a **UFBGA121** package. These are chip specifications, not measured operating frequency or free application-memory capacity. See the [ST part page](https://www.st.com/en/microcontrollers-microprocessors/stm32wba62pg.html) and [WBA6 datasheet, device feature table](https://www.st.com/resource/en/datasheet/stm32wba62pg.pdf).

The MCU provides AES/secure AES, a hardware random-number generator and memory/security controls suitable for protected key handling and secure firmware updates. Authenticated serial access and encrypted update delivery are feasible on this hardware in principle; TLS is already used over BLE. Current TrustZone use, complete boot-chain enforcement and the feasibility of migrating every installed unit remotely remain unverified. Hardware capabilities do not establish enabled Withings protections. See the [hardening addendum](SECURITY_DESIGN.md#existing-hardware-and-firmware-update-feasibility).

### Unpopulated cellular provision

The FCC mainboard photographs show an unpopulated cellular connection area, including the **`J1100` / `CELL`** footprint. This is a hardware provision, not an installed modem. **No cellular Body Scan 2 variant has been announced as of December 12, 2026.** The footprint does not establish a planned release or a cellular feature that users can enable on retail units. See the [XNAWBS15 internal-photo exhibits](https://fccid.io/XNAWBS15).

### Package identification

The access-bearing filename suffixes are omitted deliberately.

| Revision | Public label | Bytes | SHA-256 |
|---|---|---:|---|
| 1781 | `wbs15_1781_REDACTED.bin` | 1,709,844 | `e1dd0b8378189ed357370f122159477a1781784c4e885516c017ae6f08d92b16` |
| 1811 | `wbs15_1811_REDACTED.bin` | 1,710,148 | `3fde0abb7c648f8f44c8c8ef8834260f101877e93eee230222d62ae38372caf8` |
| 1831 | `wbs15_1831_REDACTED.bin` | 1,710,660 | `0add0af1bcf825c4c1c23996d017449c5550edee2bbc62606332393e86c1a519` |

### Verified retained firmware packages

Two complete reads of the tested unit's 16 MiB SPI flash retained both of these native packages:

| Bank | Application revision | Complete package bytes |
|---|---:|---:|
| 0 / FWBLK1 | 1831 | 1,710,660 |
| 1 / FWBLK2 | 1811 | 1,710,148 |

Both packages matched **byte-for-byte between reads** and passed the directory and every component CRC check. The extracted package extents end after the last four-byte-aligned component, excluding unused bank padding. This confirms that the tested unit retained a complete older 1811 package alongside 1831; it does not establish that every unit retains those revisions or that an older revision can be installed through the normal update path.

### Package and component changes in 1831

| Item | 1811 | 1831 |
|---|---:|---:|
| Total package bytes | 1,710,148 | 1,710,660 |
| Main application component, type 1 | 798,504 | 798,880 |
| Component type 11 | 408,576 | 408,712 |

The 512-byte growth comprises 376 bytes in the main application and 136 in component 11. Components 4, 9, 13 and 15 are identical after accounting for their relocated package positions. Component numbers are package identifiers; component 11 is identified below as the secondary application containing display/graphics routines.

The changed components have October 30, 2026 build timestamps; corresponding earlier components have October 12 and September 9 timestamps. These are build timestamps, not release dates.

The SHA-256 identifier of the documented 1831 package is:

```text
0add0af1bcf825c4c1c23996d017449c5550edee2bbc62606332393e86c1a519
```

This package checksum is not a credential or a download-access suffix.

### Component 13: Wi-Fi firmware identification

Component 13 contains executable Wi-Fi subsystem firmware.

The build banner specifies version **7.45.96_TOB (test)**, build revision `gc019aadd`, date **Tue 2022-02-22 11:27:48 CST** (timezone text as stored), microcode **1043.20736**, and firmware identifier **01-cb831533**. The `(test)` text is part of the embedded version; it does not establish that the BS2 is operating in an experimental mode.

`43430a1` identifies the target family/revision named by this radio firmware. The feature string includes station/access-point, packet-filter, keepalive and other driver capabilities; compiled-in feature names do not establish that each mode is exposed or enabled by the scale. CLM data is consistent with radio regulatory/channel configuration, not evidence of a medical-feature region selector. No mapping from this data to ECG/SpO2 market eligibility is established.

### Limits and use

- Verify the package SHA-256 before applying any offset from this document.
- Component CRCs, a CA certificate, an update-approval public key and a device-proof private key have distinct purposes.
- Certificate/key bytes are not reproduced here; proprietary artwork appears only in the accompanying labeled contact sheets.
- No complete external-flash partition map, physical persistent-record placement, hardware debug unlock procedure or full peripheral-register map is asserted.
- Setup, provisioning and update behavior are covered in the preceding sections of this document.

## Display firmware and glyphs

### Secondary application: graphics and display assets, revision 1831

The display inventory covers text, numerals, icons, layered composites and gradients. Palettes use RGB565 in the identified drawing paths. Several glyphs combine into a single colored image; table or glyph count is not image count. Wi-Fi, Bluetooth and QR-like symbols are present in the identified collections. Birthday/New Year fireworks are procedurally drawn rather than stored as a single fireworks image. Asset presence does not by itself establish new or enabled medical capabilities.

### Display hardware, controller driver and init sequence (component 11, revision 1831)

Although the internal IPC and shell interfaces retain legacy `oled` naming (commands `0x2B–0x2F`), the driver behavior indicates a **backlit TFT/IPS LCD** rather than a self-emissive OLED panel: contrast control is a no-op stub, and component 11 implements a **separate backlight driver** (commands `0x30–0x32`). No exact panel or controller-IC part number appears in the binary strings.

- **Resolution & pixel format:** **`640 × 172`** pixels, **big-endian RGB565**, streamed directly over **SPI** in 128-pixel (`256`-byte) chunks with no full-screen RAM framebuffer (`220 KiB`).
- **Display commands:** `0x2A` (`CASET`), `0x2B` (`RASET`), `0x2C` (`RAMWR`) for windowed writes, `0x28` (`DISPOFF`), `0x29` (`DISPON`), and `0x36` (`MADCTL`: `0x00` normal, `0x05` flipped).
- **Control GPIOs:** D/C (`PC12`), enable/power (`PC2`), and reset (`PC13`, pulsed low 11 ms → high 11 ms → low 21 ms → high 121 ms).
- **Display & backlight internal commands:** `0x2B` init, `0x2C` on, `0x2D` showtest (`edges`, `block`, `line`, `rect_circle_arc`, `ellipse_arc`), `0x2E` off, `0x2F` release, and `0x30–0x32` backlight init/set/release.
- **31-command panel init sequence (identical in 1811 and 1831):** unlocks with `0xBB` (`00 00 00 00 00 00 5A A5`), writes configuration/timing/power registers (`0xA0`, `0xA2`, `0xD0`, `0xA3`, `0xC1`, `0xC3–0xC9`, `0xCF`, `0xD5–0xD9`, `0xDD`, `0xDF`) and gamma tables (`0xE0–0xE5`), relocks with `0xBB` (`00×8`), then executes `0x11` (`SLPOUT`, +201 ms), `0x22` (all pixels off), and `0x29` (`DISPON`, +101 ms).

### Embedded screen ID dispatch table (component 11, revision 1831)

Component 11 maps `embeddedid` values `1–26` (`source == 1`) to screen definitions with a firmware screen name and display timeout in milliseconds:

| `embeddedid` | Hex | Firmware screen name | Timeout (ms) | Notes |
|---:|---|---|---:|---|
| 1 | `0x01` | `FAT` | 3,000 | Matches `116/1` |
| 2 | `0x02` | `BMI` | 3,000 | Matches `109/2` |
| 3 | `0x03` | `HR` | 3,000 | Matches `118/3` |
| 6 | `0x06` | `weight` | 5,000 | Alternate weight screen (`66/11` routed separately) |
| 8 | `0x08` | `steps` | 3,000 | Steps |
| 10 | `0x0A` | `weather` | 3,000 | Matches `65/10`; gates `v2/weather` fetch |
| 12 | `0x0C` | `PWV` | 3,000 | Matches `58/12` |
| 14 | `0x0E` | `WATER` | 3,000 | Body Water |
| 15 | `0x0F` | `BONE` | 3,000 | Matches `41/15` (Bone Mass) |
| 16 | `0x10` | `MUSCLE` | 3,000 | Matches `54/16` |
| 18 | `0x12` | `VA` | 3,000 | Vascular Age |
| 19 | `0x13` | `nhs` / `sudo` | 0 / 3,000 | Dynamic on nerve-health status |
| 20 | `0x14` | `ecg_inprogress` / `ecg_result` / `HR INC` | 0–4,000 | Matches `253/20` (dynamic state) |
| 21 | `0x15` | `aqi` | 3,000 | Air Quality; gates `v2/weather` fetch |
| 22 | `0x16` | `VISCERAL` | 3,000 | Matches `302/22` |
| 23 | `0x17` | `eda` / `sudo` | 0 / 3,000 | Matches `464/23` (dynamic on nerve-health status) |
| 25 | `0x19` | `icg` / `ICG` | 0 / 3,000 | Matches `465/25`; dispatches to `cardio_icg`, not `VA` (`18`) |
| 26 | `0x1A` | `spo2_inprogress` / `spo2_result` / `SPO2 INC` | 0–3,000 | Matches `466/26` (dynamic state) |

IDs `4, 5, 7, 9, 11, 13, 17, 24` log `[warn][SCALE] Screen %u not implemented`. Additional non-menu UI screens present in component 11 include `wbli`, `wresult`, `wcalib`, `zcalib`, `home`, `ko_screen`, `Charging`, `BIRTHDAY`, `NEWYEAR`, `BYE`, `esc`, `longevity`, `start_app`, `updating`, `setup_inprogress`, `setup_ok`, `setup_ng`, `PAIRING`, `info_menu`, `main_menu`, `reset_menu`, `unit_menu`, `unit_ok`, `demo_menu`, `CALIB_MENU`, `DEMO MISSIONS`, `DYNAMIC`, and `LongevityButtons`.

The graphics inventory contains **86** descriptors spanning formats `0–6` (`0`: 1, `1`: 4, `2`: 8, `3`: 27, `4`: 26, `5`: 7, `6`: 13), including assets up to `256×256` and full-height `238×172`. (`T17` is the sole `fmt=0` table.)

### Glyph contact sheets

The accompanying sheets show **184 identified non-text entries**: 68 reconstructed combined images and 116 standalone glyphs from component 11. Combined images preserve identified palettes; four standalone glyphs use recovered RGB565 foreground colors from direct drawing call sites; the others are explicitly marked monochrome masks, not assertions of white on-device appearance. Regenerated sheets apply `Table 36`'s 3-state battery runtime tint (`0%` orange, `1–99%` blue, `100%` mint), zoom `Table 19` glyph `51`, and mark runtime-tinted overrides, composites and animation/state pairs with colored borders and labels. Table/glyph labels correspond to the extraction inventory. Text/number fonts, empty slots and redundant per-layer masks are excluded. These are identified assets, not proof that every graphic encoding or procedurally drawn screen is included.

[Complete contact sheet](images/body-scan-2/glyphs-complete.png)

![Graphics sheet 1 of 4](images/body-scan-2/glyphs-sheet-1.png)

![Graphics sheet 2 of 4](images/body-scan-2/glyphs-sheet-2.png)

![Graphics sheet 3 of 4](images/body-scan-2/glyphs-sheet-3.png)

![Graphics sheet 4 of 4](images/body-scan-2/glyphs-sheet-4.png)

### Runtime tints, composites and animation groups

Re-checking component 11 (`wbs15_1831`) against its glyph renderer and sprite helpers identifies several cases where the original contact sheets lacked runtime color overrides, composite pairing or animation grouping.

Packed rectangle encodings used by the glyph renderer are:

| Format | Bytes/rect | Decoded `(x, y, w, h)` |
|---:|---:|---|
| `0` | 2 (`u16` LE) | `(u & 0xF, (u >> 4) & 0xF, ((u >> 8) & 0xF) + 1, (u >> 12) + 1)` |
| `1` | 2 (`u16` LE) | `(u & 0x3F, (u >> 6) & 0x1F, 1, (u >> 11) + 1)` |
| `2` | 2 (`u16` LE) | `(u & 0x1F, (u >> 5) & 0x3F, (u >> 11) + 1, 1)` |
| `3` | 3 | `(b0 & 0x3F, b1 & 0x3F, (b2 & 0x3F) + 1, ((b0 >> 6) \| ((b1 >> 4) & 0x0C) \| ((b2 >> 2) & 0x30)) + 1)` |
| `4` | 3 | `(b0, b1, 1, b2 + 1)` |
| `5` | 3 | `(b0, b1, b2 + 1, 1)` |
| `6` | 4 | `(b0, b1, b2 + 1, b3 + 1)` |

- **`Table 36` (`188×90`, battery pill outline):** stored with ROM placeholder color `0x0000`, so the original sheet 3 rendered it solid black. At runtime, it is tinted **`0xFC40` (`#FF8900`)** at `0%`, **`0x001F` (`#0000FF`)** at `1–99%`, and **`0x07F2` (`#00FF94`)** at `100%`. Regenerated sheet 3 displays all three states as vertical color bands on the pill outline.
- **Other runtime-tinted sprite overrides:** `T21` battery silhouette and `T34` Wi-Fi-off icon → `0x7BEF` (`#7B7D7B`); `T24` down triangle, `T32` up triangle, and `T64` fast-forward arrows → `0x7CDF` (`#7B99FF`); `T55` question mark → `0x0000` (black); `T56` (`26×28`), `T63` (`60×65`), and `T66` (`60×65`) are stored as `0xFFFF` in ROM and tinted **`0xCD7C` (`#CDAEE6`)** at runtime. For `T63` and `T66`, the tint comes from a category-color lookup (`0, 1, 2, 4` → `0xCD7C` `#CDAEE6`; `3, 5, 6` → `0xE310` `#E66183` for `T18` glyph `66`; `> 6` → `0xFFFF`). A separate helper tints only non-`0x0000` layers (used for `T67`).
- **Confirmed entries & tiny glyph:** `T14` (`90×86`) and `T15` (`41×39`) gradient Withings heart logos layer glyphs `33–92` using a 60-entry RGB888 gradient (`#B6C2FB` → `#617DDB` → `#8286B6` → `#F77D4D` → `#E74141` → `#CA3939`), matching sheet 1. `T19` glyph tints `34`/`35`/`37` (`0x9D7F`, `0x07F2`, `0xF800`) match sheet 3; `T19` glyph `51` contains a single `1×7`-pixel rectangle at `(0, 235)`, making it invisible when thumbnailed at full `256×256` scale (zoomed in regenerated sheet 3 and the annotated sheet below).
- **Status-icon composites:** **17** entries pair base shapes (`T70`/`T71`) with overlay glyphs (`T68`/`T69`/`T72`/`T73`/`T74`) and RGB565 tints (`0x7BEF`, `0x0000`, `0x06AF`, `0xC986`, `0xFAA0`, `0x07F2`). All 66 sprite headers `T20–T85` are directly referenced in component 11.
- **Composite and animation/state groupings:**
  - `T20` (`112×108` rounded frame) + `T15` (`41×39` heart logo) drawn centered as a composite.
  - `T18` glyphs `53–64`: 12-frame clockwise rotating spinner.
  - `T18` glyphs `88–92`: 5-frame rotating sync-arrows animation.
  - `T80`/`T81` (left foot dim/lit) and `T82`/`T83` (right foot dim/lit): foot-placement indicator pairs.
  - `T76`/`T77` (left arrow off/on) and `T78`/`T79` (right arrow off/on): button state pairs.
  - `T57`/`T58` (`208×145`): left/right handle-grip tutorial pair.
  - `T59`/`T84` (`195×172`) and `T85` (`238×172`): multi-angle handle-pull posture tutorial frames.
  - **Shared-font geometry pairs in `Table 18` (no color assigned in BS2):** `g83`+`g84` (CPU outline + centered die), `g93`+`g94` (globe + upper-right pin), and `g95`+`g96` (factory + adjacent pillar, meeting along `x=30`), plus matching `23×23` checkbox glyphs `g85`–`g87`. Across revisions `1781`, `1811` and `1831`, component 11 only holds direct references to `Table 18` glyphs `g38` and `g66`, so these pairs are not called by Body Scan 2 UI code.
- **Cellular icon:** `T18` glyph `109` is an `LTE-M` icon, consistent with the unpopulated cellular footprint (`J1100`/`CELL`) on the mainboard; it does not establish active cellular hardware on this unit.

![Runtime tints, composites and animation groups](images/body-scan-2/runtime-tints-and-animations.png)

### Text/number fonts (`T0–T13`) and localized strings (component 11, revision 1831)

Component 11 stores **14 text/number font tables**:

| Table | Format | Size (`w×h`) | Char range | Slots |
|---:|---:|---|---|---:|
| `T0` | `3` | `33×34` | `32..255` | 224 |
| `T1` | `3` | `37×25` | `65..90` | 26 |
| `T2` | `3` | `56×46` | `48..90` | 43 |
| `T3` | `3` | `31×31` | `32..255` | 224 |
| `T4` | `6` | `69×61` | `44..93` | 50 |
| `T5` | `6` | `59×81` | `45..58` | 14 |
| `T6` | `3` | `28×32` | `32..255` | 224 |
| `T7` | `6` | `50×78` | `42..59` | 18 |
| `T8` | `3` | `28×32` | `32..255` | 224 |
| `T9` | `3` | `39×45` | `32..255` | 224 |
| `T10` | `3` | `34×39` | `32..255` | 224 |
| `T11` | `3` | `31×35` | `32..255` | 224 |
| `T12` | `3` | `20×23` | `65..255` | 191 |
| `T13` | `3` | `24×28` | `32..255` | 224 |

Localized UI text covers **5 languages** (`en_EN`, `fr_FR`, `de_DE`, `es_ES`, `it_IT`) with **127 strings per language** (**635** total; see the [localized strings table](BODY_SCAN_2_LOCALIZED_STRINGS.md)).

### Component 11 coprocessor subsystems and revision diff

Beyond the display/graphics stack, component 11 hosts coprocessor-side drivers for Hall sensors (left/right handle-dock sensing), the `LP5817` LED driver, haptics, optical PPG/SpO2 (`MAX86174`), force gauge (`DF880x`), and handle ECG (capture, lead-off detection, streaming, and QRS/noise feature extraction).

Across revisions `1781`, `1811` and `1831`, component 11 is **byte-for-byte identical** in `1781` and `1811` (`408,576` B, internal version **`1170`**). In `1831` (`408,712` B, internal version **`1210`**, `+136` B), all **78** internal inter-MCU (`WUCP`) opcodes and the 31-command display init sequence remain unchanged; the only string changes are the build timestamp and the force-gauge temperature-calibration diagnostic (`Std_error=%ld)` → `Std_error=%lu, Init_std=%lu)`).

The artwork remains the property of its respective rights holder. No firmware binary or credentials are included. Asset presence does not establish feature enablement or medical authorization.

## Serial debug interface

Local hardware testing now confirms readable serial debug output and an interactive `shell>` prompt through the USB-C connector. Continuity testing on the detached daughterboard maps `DBG_RX` to USB D+ (A6/B6), `DBG_TX` to D− (A7/B7), and GND to A1/B1. TP105 connects to both SBU contacts, which are tied together on the tested daughterboard.

The working external arrangement uses a 3.3 V TTL UART adapter, common ground, adapter TXD to D+, adapter RXD to D−, and a verified **3.3 V supply connected directly to SBU1**. An earlier BS2 arrangement used a 10 kΩ resistor in that supply-to-SBU path. The resistor prevented reliable shell communication on BPM Vision; removing it restored operation, and the owner confirmed interactive shells on all three tested models without it. VBUS is left unconnected. Terminal settings are **1,000,000 baud, 8N1, flow control off**. The exact mainboard name and detection logic of TP105 remain unresolved; these observations do not establish a universal bootloader unlock sequence.

## Boot and native synchronization observations

A firmware-1831 startup trace establishes the following local sequence. This is a representative boot/synchronization, not a guarantee that every wake-up performs all stages.

### Firmware selection and component startup

The main bootloader reports version **6**, validates both firmware blocks by CRC, and finds the internal image matches firmware block 1 before normal startup. `FIRST_BOOT` in this trace is a boot-path message, not evidence of a factory reset: stored locale, database contents and network configuration remain available.

A separate `WSFLASH` component-update sequence reports bootloader version **11**, compares its bootloader and firmware CRCs, and reports that neither requires updating. Its final “Firmware upgrade OK, reboot!” message therefore does **not** establish that new firmware was installed. The later `WUCP task started` message belongs to this component communication sequence; the two reported bootloader versions must not be collapsed into one version field.

### External firmware banks and internal-image validation

CRC-based boot validation and the normal updater's cryptographic approval are separate. No public-key verification was identified in this traced boot-validation path, and no DFU mode or unguarded alternate WPP firmware-transfer path was identified. See [alternate offline update paths](SECURITY_DESIGN.md#alternate-offline-update-paths) in the security overview.

### Weather and air-quality forecast caching (1831)

The scale fetches weather and air quality **directly from the Withings cloud service during normal cloud sync** (not over BLE from the phone), rather than during a weigh-in or via a dedicated morning weather alarm.

- **Sync gate:** scans all 8 user profiles and fetches forecasts if any profile contains embedded screen **`10` (`weather`)** or **`21` (`aqi`)** (`source == 1`), or if an internal feature check passes.
- **Alarm types (`alarm_manager`):** `WIFI connect`, `WIFI update`, `WIFI polling`, `Bluetooth polling`, `Tare`, `Bluetooth update`, and `Force Temp Calib` (no weather-specific alarm exists; refreshes happen opportunistically on post-measurement sync or scheduled `WIFI polling`).
- **Request:** HTTPS call to the device's configured web-service host at path `v2/weather` with form body:
  ```text
  action=getforecast&sessionid=%s&short=1&enrich=t&airquality=1
  ```
  Location is resolved server-side from the authenticated device `sessionid` (no coordinates are transmitted).
- **Parsed JSON schema:** expects `body.series.w[]` (`ti`: uint32, `te`: float, `ic`: uint8) and `body.series.aq[]` (`ti`: uint32, `aqi`: uint16).
- **Persistent cache layout (72 bytes, 8 slots):** persisted when slot 0 has a nonzero timestamp, storing `uint32[8]` `time` (Unix timestamps), `int16[8]` `te` (temperature), `int16[8]` `ic` (weather icon code), and `uint8[8]` `aqi` (air quality index).

Inspected state held half-day forecast slots spanning roughly 3.5 days, allowing offline display immediately when stepping onto the scale before the post-measurement sync runs. The main application forwards updates to component 11 via the internal AQI/weather IPC command (`0x49`). Specific forecast timestamps, locations and values are omitted.

### Additional resolved internal behaviors (1831)

The following internal behaviors previously left partial or unresolved are established at a high level; internal record identifiers, memory addresses and secret values are omitted:

- **BLE address randomization:** the device persists a 16-byte BLE Identity Resolving Key (`IRK`), auto-generated via RNG if absent, and uses it to derive Resolvable Private Addresses.
- **Diagnostic and mode flags:** persistent debug `trace`, `wpp_trace`, and demo-mode states are stored as empty presence flags rather than payload-bearing records.
- **Cardio AFE mux override:** a separate `uint32` setting overrides cardio/ECG-IPG `afe_mux` configuration (default `1`; not a Bluetooth connection setting).
- **Calibration and impedance verification:** factory/calibration persistence uses a `factory save` record containing a `uint32` selector and two `68`-byte blocks (internal block layout remains unresolved). Impedance-frequency processing uses 13 frequency entries validated across 8 channels/paths (remaining field semantics unresolved). Per-frequency `zverif` records store impedance-verification values (13 observed, max 15 slots; negative entries log `[CALIB] zverif failed`).
- **User and storage state:** the user/measurement identifier and attribute table (`[HANDLE_USERS]`) is iterated alongside baby-mode state (complete layout remains unresolved), and a WFTL state byte is read before inspecting the persistent flash region (exact bit semantics remain unresolved).

## Protocol emulator

The [Body Scan 2 WPP Protocol Emulator](../tools/BodyScan-2-WPP-Emulator/README.md), under `tools/BodyScan-2-WPP-Emulator/`, is a Raspberry Pi 4 proof of concept for **pairing experiments with the official Withings app**. It reproduces selected BLE advertising, GATT, TLS and WPP responses, including identity, device proof, simulated Wi-Fi, feature/menu settings and empty custom-screen completion.

| Capability | Scope |
|---|---|
| Existing-device pairing | Uses an existing scale's identity and matching credentials, supplied separately by the user |
| App device entry | Treated as the original scale, not a new independent device; an already-paired physical scale continues to work |
| Measurements | Not implemented; it does not take measurements or upload measurement records |
| Wi-Fi/settings | Simulated; does not change the Pi's connection or configure a physical scale |
| Previously-associated authentication (`0x0128`) | Implemented and confirmed in a live user test (`0x0122` challenge, 21-byte `0x0123` SHA-1 proof or accepted zero marker, reciprocal proof appended to `0x0101`) |
| App-selected BLE-only setup | Implemented and confirmed in a live user test (`0x0102` scan runs before choosing **None**, which skips `0x0103` and continues through setup) |
| Firmware image transfer and nonempty custom-screen content | Not implemented (empty `0x0152` terminator is acknowledged) |
| New device identities | Does not provide a way to create or register additional fictitious scales |

**Stop the emulator with Ctrl-C as soon as pairing succeeds.** If it remains running, the app can attempt pairing again. This tool is not intended to run continuously as a measurement or synchronization service.

The repository contains placeholder configuration only. Private identity data, certificates and keys must be supplied separately; the disclosure policy applies. The emulator itself makes no backend requests, but the official app used during the experiment can communicate with Withings services. See the tool's README for installation, configuration formats and usage.

## Completion, limitations and remaining questions

Setup completion and disconnect are separate operations (`0x0113` and `0x0110` in the established command map). A successful command response is not evidence that every desired feature or screen is usable.

Later synchronization has its own systems for session/profile updates, measurements, signals, events, features, menus, locale and units. Menu synchronization can be skipped when the client's synchronized flag says no update is required. Keep transport completion, logical-document completion, persistence completion and user-facing setup completion distinct.

### Remaining work

The strongest newly resolved parts are the complete structured menu record with its multi-packet replacement behavior, and the live-tested **reset-device**, **previously-associated (`0x0128`)**, and **app-selected BLE-only** pairing sequences in the protocol emulator (`0x0102` scan → network or **None** → `0x0134` → `0x010D` → `0x050D` → `0x050C` → `0x09C3` → empty `0x0152` → `0x0112` → `0x0113` → `0x0110`). The emulator also codifies observed session framing (`0x010D`/`0x0112` up to 64 KiB with optional trailing NUL), `0x050D` capabilities (`16` screens/user), and common error statuses (`−3` unsupported / `0x0131`, `−4` invalid category or `0x0128` layout, `−5` invalid unit value, `−6` unexpected/invalid `0x0128` proof).

These remaining areas must not be silently filled with guesses:

- Actual mid-onboarding firmware download/installation and post-upgrade reconnect orchestration (not implemented in the emulator).
- The complete upstream screen-selection policy: active-state filtering, dependency handling, rank normalization, nonembedded content and every fallback branch.
- A complete authorized session document schema and the full meaning/default behavior of every profile field (beyond the established `0x010D`/`0x0112` framing and documented fields).
- Server-side credential issuance/replacement and recovery from interruption at each onboarding stage (device-side `0x09C1`/`0x09C2` firmware-approval verification and `0x0128` mutual auth are established).
- A verified device-side way to clear/request an empty user menu, rather than omitting the profile or replacing it with a nonempty list.
- Complete timeout, retry, capability and error/status tables across every firmware version.
- Whether the backend enables debug-mask bit `0x10`, consumes `0xAC` records from `type=5` dumps, or computes any 6th abdomen/core zone, cellular age, ACM, or metabolic efficiency metric off-device.
- Whether an independent revocation mechanism exists for long-lived account-level certificates, and the exact internal check causing normal-mode `bad_certificate` rejection of an unassociated valid `CN=WBS15`-signed account certificate.

The existence of defined WPP messages makes an independent client feasible to investigate. It does not establish hardware-free device authentication, the ability to manufacture vendor approval signatures, or complete independent factory enrollment.

Full feature eligibility, per-user authorization, ECG review clearing and instant-result behavior must not be inferred from one feature flag. Configuration behavior does not establish clinical validity, regulatory authorization, or suitability for diagnosis or treatment.

This study is independent of Withings. For the generic WPP command catalogue and other device families, see [COMMAND_REFERENCE.md](COMMAND_REFERENCE.md) and [PROTOCOL.md](PROTOCOL.md). All Body Scan 2 findings consolidated here stand on their stated version and evidence limits.
