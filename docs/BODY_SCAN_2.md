# Body Scan 2: protocol, provisioning, menus and firmware

**Terminology:** Nerve Health Score (**NHS**) and Electro-Dermal Activity (**EDA**).

See the [Security Design overview and flowcharts](SECURITY_DESIGN.md) for the separation between factory identity, local access, provisioning, firmware approval and boot integrity.

Updated: December 2, 2026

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
- [Firmware package and memory map](#firmware-package-and-memory-map)
- [Display firmware and glyphs](#display-firmware-and-glyphs)
- [DBLIB record catalogue](#dblib-record-catalogue)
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
| `0x0134` | Association credential installation | Owner/secret `0x0135`, advertiser key `0x0136` |
| `0x010D` | Session/profile configuration | Length-prefixed chunk TLV `0x0112`; completion TLV `0x0100` |
| `0x09C3` | Profile feature configuration | Target `0x0145`, feature record `0x09D5`, completion `0x0100` |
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

The subject identifies an account rather than a particular scale. The issuer name is observable in the certificate; the certificate issuance process and trust-anchor implementation have not been established.

### Certificate acceptance outcomes

Three configurations were presented to both a previously paired device and a fully factory-reset device:

| Presented certificate | Result |
| --- | --- |
| Previously accepted certificate | TLS handshake completed |
| Reconstructed certificate with a new keypair, preserving identity fields and extensions | Rejected |
| Reconstructed certificate retaining the accepted public key, but with a different certificate signature | Rejected |

Rejected certificates produced the TLS fatal alert **`bad_certificate` (42 / `0x2A`)**. The alternative certificates retained the subject, issuer, serial number, validity period, and extensions of the accepted certificate.

These results show that matching certificate metadata—or even reusing the accepted public key—is not sufficient. They are consistent with validation against a persistent manufacturer trust anchor, but **do not distinguish issuer-signature verification from certificate pinning or another trust policy**.

### Handshake and offline behavior

1. Connect over BLE, discover the appropriate GATT attributes and enable notifications.
2. Send pre-TLS initialization with account context.
3. Receive the scale's TLS `ClientHello`.
4. Complete the application's TLS-server handshake with an accepted certificate and matching private key.
5. Exchange WPP inside TLS application records.

The documented successful negotiation was TLS 1.3 with `TLS_CHACHA20_POLY1305_SHA256`. An unacceptable certificate was rejected before encrypted provisioning commands could proceed.

An already accepted account certificate completed TLS without internet connectivity, including after a full factory reset. This demonstrates offline **TLS authentication**, not complete offline account association or setup. The long certificate validity does not establish indefinite access or an unlimited credential lifetime.

On macOS, CoreBluetooth peripheral identifiers changed between discovery sessions. Discover the device afresh and use the resulting peripheral object. Advertised names are not authenticated device identities.

Earlier uncertainty about whether session configuration used text or binary structures is superseded by the session and TLV formats below. Credential origin, certificate issuance and complete offline enrollment remain separate unresolved questions.

### Embedded WBS15 CA certificate

This is a complete **230-byte DER X.509 certificate**, self-issued and self-signed, Ed25519, `CA:TRUE`, subject/issuer `CN=WBS15`, serial 19. Validity is August 7, 2025 through August 6, 2125 UTC. The certificate self-signature has been verified. Its public key is not a separate private-key object.

Certificate DER SHA-256: `c3d1661bc625ec15b5f0a350716668befb5492bda7f197a482457a6e0209465b`.

| Revision | DER package offset | Main-application runtime address | DER length |
|---|---|---|---:|
| 1781 | `0x000C1C45` | `0x080C9BC5` | 230 |
| 1811 | `0x000C1D76` | `0x080C9CF6` | 230 |
| 1831 | `0x000C1EEC` | `0x080C9E6C` | 230 |

The 44-byte Ed25519 SubjectPublicKeyInfo object begins 91 bytes into this certificate; it is embedded inside the same DER object, not an independent second key. The common issuer name alone does not prove a particular leaf certificate chains to this CA. This CA public key is **not** the [firmware-approval public key](#embedded-firmware-approval-verification-key).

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
| Retrieved account/client certificate and private key | Authenticate the client software to BS2 over BLE TLS; the scale acts as the TLS client |
| Device's stored client-TLS signing key | Produce the device-side proof used by the newer session flow |
| Account session | Account operations; not interchangeable with a device session |
| Device session | Select/authenticate the device context used for the firmware offer |

KL and the advertiser key are distinct from the separate `secret` property consumed by the legacy web-session builder. Neither should be silently substituted for it.

The certificate-retrieval operation uses the account service with `action=getcertificate` and a model parameter. In the BS2 configuration covered here, the retrieved credential authenticates the client software to the scale; it is not established as disclosure of that physical scale's own signing key.

During account association, a response can provide `associationid`, `accountid`, `kl` and `advertise_key`. Those fields establish association material, not the presence of the separate factory secret or device signing key. Real values and identities are intentionally omitted.

### Persistent objects: not package offsets

| Logical record | Size / role established | Location interpretation |
|---|---|---|
| `0x0001` (1) | Stored MAC-address text, read into an 18-byte buffer | Persistent database record; physical bank/address unresolved here |
| `0x0003` (3) | Factory secret; 16 characters plus terminator in identified handling | Persistent state; no contents published |
| `0x012C` (300) | 64-byte Ed25519 key material loaded by device-proof handler | Persistent state, not the account BLE certificate or the embedded approval key |

The proof handler uses the record-300 material to sign a fresh host challenge concatenated with 32 bytes of device-generated randomness. This requires private signing material available locally. Internal record access is distinct from remote WPP access: no WPP export command for this private key has been identified. Firmware-download contents are not a backup of a particular scale's persistent records. A record ID such as `0x012C` must never be treated as a raw flash offset.

No complete, confirmed private-key object is identified in the mapped package. This is a bounded finding, not proof that every possible raw, wrapped or obfuscated secret representation has been excluded.

## DBLIB record catalogue

IDs are decimal DBLIB record IDs, with hexadecimal equivalents. They are separate from WPP command/TLV identifiers and are not physical memory offsets. Access sizes are requested read/write lengths: they can describe buffers, individual list elements, historical formats or complete structures. They are not universal dump lengths. “Established” identifies a supported purpose or subsystem, not complete decoding of every field; “Partial” and “Unresolved” retain the stated limits.

Constant-ID accesses to verified database helpers underpin the firmware catalogue. Computed IDs, indirect callbacks and variable lists can escape that enumeration. A firmware reference does not establish that a record is populated or exported on every unit. The catalogue remains incomplete.

Firmware scope: **WBS15 1831**. This catalogue covers **78 record IDs**. Machine-readable companions: [JSON](examples/body-scan-2-dblib-records.json), [CSV](examples/body-scan-2-dblib-records.csv).

### Certificate record 299

Record **299 (`0x012B`)** is a client-certificate container: a two-byte little-endian DER length followed by capacity for up to 512 certificate bytes. The 514-byte read size is a container size, not the DER certificate length. The dynamic TLS-client identity path at `0x0802BC0C` reads this record and the separate signing material in record **300 (`0x012C`)**. The stored certificate is distinct from the embedded WBS15 CA certificate and firmware-approval verification key. No certificate or key contents are reproduced here.

A native HTTPS trace shows the dynamic certificate loader reporting an available client certificate before a successful handshake. This confirms use of this initialization path during backend communication, without proving that every endpoint requests a client certificate.

### Feature table 315

Record **315 (`0x013B`)** stores per-profile feature-tag configuration. The firmware loads it into a RAM cache and persists changes through DBLIB; RAM residency and reboot persistence are compatible. It is distinct from an ordered screen list. The reviewed BS2 accesses use **468 bytes**: read `0x0802E7D2`, replacement `0x0802E888`.

### Classification region 287

Record **287 (`0x011F`)** is a one-byte classification-region setting. The firmware compares its stored value with session configuration and can replace it. Device-side persistence does not make it independent of subsequently supplied configuration. Numeric country/region mappings are not assigned here.

### Record table

| Decimal | Hex | Access sizes, bytes | Purpose | Confidence | Example reference |
|---:|---|---|---|---|---|
| 1 | `0x0001` | 18 | Device MAC identity | Established | `0x0801686E` |
| 2 | `0x0002` | 64 | Web-service target / hostname buffer | Established | `0x0804914E` |
| 3 | `0x0003` | 17 | Native device/server-session secret; 17-byte buffer permits 16 characters plus NUL | Established | `0x0808910E` |
| 4 | `0x0004` | 12 | Time configuration/constants | Established | `0x0803F452` |
| 5 | `0x0005` | 3040 | User/profile table | Established | `0x08015344` |
| 6 | `0x0006` | 1072 | User/measurement identifier and attribute table; complete layout unresolved | Partial | `0x08015374` |
| 7 | `0x0007` | 6 | Locale / language preference | Established | `0x08030D3E` |
| 8 | `0x0008` | 16 | Scale constants, including local gravity input | Established | `0x08016B7E` |
| 9 | `0x0009` | 108 | Stored Wi-Fi configuration / SSID structure | Established | `0x08045D28` |
| 10 | `0x000A` | 16 | Static IPv4 configuration | Established | `0x08046D14` |
| 11 | `0x000B` | 4 | Manufacturing identifier; user confirms INFO factory-icon value | Established | `0x08016896` |
| 12 | `0x000C` | 44 | Weight calibration results | Established | `0x0800B596` |
| 14 | `0x000E` | 36 | Last-connection state | Established | `0x08051C22` |
| 15 | `0x000F` | 4 | Clock drift / time-delta correction | Established | `0x080155B8` |
| 17 | `0x0011` | 4 | Factory operating mode | Established | `0x0802F1CE` |
| 19 | `0x0013` | Unresolved | Debug/trace or update-cleanup record; exact present-build role unresolved | Partial | `0x08010B00` |
| 20 | `0x0014` | 60 | Weight-verification parameters | Established | `0x0800B5A4` |
| 22 | `0x0016` | 4 | Wi-Fi regulatory country; distinct from classification region | Established | `0x080460F6` |
| 24 | `0x0018` | 80 | Stored WPA-key material/configuration | Established | `0x0804699E` |
| 25 | `0x0019` | 8 | Battery state | Established | `0x0801C0C2` |
| 27 | `0x001B` | 4 | Wi-Fi connection delay | Established | `0x08049298` |
| 28 | `0x001C` | 22 | Bluetooth connection configuration | Partial | `0x08022186` |
| 32 | `0x0020` | 1 | Weight-unit preference | Established | `0x080497EC` |
| 33 | `0x0021` | 48 | Weight-calibration parameters | Established | `0x0800B706` |
| 38 | `0x0026` | 68 | Weight-verification result/configuration structure | Partial | `0x0800B5C6` |
| 45 | `0x002D` | 120 | Connection/device configuration block | Partial | `0x0802205C` |
| 68 | `0x0044` | 4 | Temperature-unit preference | Established | `0x08049882` |
| 88 | `0x0058` | 1 | Remembered bootloader version | Established | `0x08016928` |
| 91 | `0x005B` | 4 | Diagnostic/debug category mask | Established | `0x0802DAF6` |
| 102 | `0x0066` | 68 | Record cleared in personalization/reset handling; optical-calibration role not independently established | Unresolved | `0x08016160` |
| 110 | `0x006E` | 324 | Versioned per-user measurement settings; layouts differ | Partial | `0x08041B80` |
| 119 | `0x0077` | 364 | Reset-context history | Established | `0x08037F0C` |
| 121 | `0x0079` | 33 | Advertiser key | Established | `0x0801B5D0` |
| 125 | `0x007D` | 2048 | PLS station-ID / timestamp table | Established | `0x08035AB2` |
| 126 | `0x007E` | 72 | Cached weather forecast / air-quality data | Established | `0x0804FF70` |
| 153 | `0x0099` | 8 | Auxiliary material in alternate device-secret transformation | Partial | `0x0803B60A` |
| 161 | `0x00A1` | 16 | 16-byte persistent Bluetooth random material; exact key role unresolved | Partial | `0x0808B4C0` |
| 162 | `0x00A2` | 1 | Factory/installation state flag | Established | `0x0802E636` |
| 167 | `0x00A7` | 20 | Event state/list, including user-deletion handling | Partial | `0x0804BBA2` |
| 168 | `0x00A8` | 4 | Charging target / hysteresis parameters | Established | `0x0801C29A` |
| 169 | `0x00A9` | 604 | BS2 impedance-frequency processing input table; exact fields unresolved | Partial | `0x08011414` |
| 181 | `0x00B5` | 8 | Battery calibration | Established | `0x0801BE90` |
| 184 | `0x00B8` | 4 | Cached four-byte configuration value; purpose unresolved | Unresolved | `0x0802BDB2` |
| 188 | `0x00BC` | Unresolved | Demo-mode-related record; exact representation unresolved | Partial | `0x08015864` |
| 206 | `0x00CE` | 380 | Bluetooth SMP bonding storage | Established | `0x08021FB0` |
| 207 | `0x00CF` | 320 | Account-association/KL slots; eight 40-byte entries | Established | `0x0801B568` |
| 209 | `0x00D1` | 1 | Raw-data enable/disable setting | Established | `0x0804D092` |
| 227 | `0x00E3` | 22 | Hardware part identifier | Established | `0x0803A7D2` |
| 228 | `0x00E4` | 1 | WFTL state byte; exact meaning unresolved | Partial | `0x08045084` |
| 235 | `0x00EB` | 2 | Log display/store level configuration | Established | `0x08030772` |
| 237 | `0x00ED` | 4 | WFTL format/version state | Established | `0x08044BAE` |
| 246 | `0x00F6` | 12 | Firmware revision / post-update state | Established | `0x0801696E` |
| 258 | `0x0102` | 72 | WFTL persistent state | Established | `0x08044B78` |
| 259 | `0x0103` | 4 | Vasistas format/version state | Established | `0x08041D08` |
| 262 | `0x0106` | 12 | Raw-recording storage format/geometry | Established | `0x08036C54` |
| 263 | `0x0107` | 4 | Flash-cache post-update state | Partial | `0x0802EC7C` |
| 278 | `0x0116` | 16 | Stored signal/measurement storage-management structure | Partial | `0x0803D080` |
| 287 | `0x011F` | 1 | Classification region; one-byte session-driven persistent setting | Established | `0x0804F3F0` |
| 289 | `0x0121` | 6 | Saved Bluetooth random static address | Established | `0x080246F4` |
| 290 | `0x0122` | 1 | Remembered peer operating-system identification | Established | `0x0802032C` |
| 299 | `0x012B` | 514 | Client-certificate storage structure; 514-byte request is a container, not necessarily DER length | Established | `0x0802BC68` |
| 300 | `0x012C` | 64 | 64-byte device-proof/client signing material | Established | `0x0802BCD2` |
| 302 | `0x012E` | 4 | Connectivity-mode configuration; distinct from other connectivity records | Partial | `0x08051DB8` |
| 307 | `0x0133` | 4 | Power/boot state used around charger/button handling; exact enum unresolved | Partial | `0x08016A32` |
| 315 | `0x013B` | 468 | Per-profile feature-tag configuration table, cached in RAM and persisted through DBLIB | Established | `0x0802E7D2` |
| 321 | `0x0141` | 80 | Bootstrap/redirect configuration | Established | `0x0803574E` |
| 322 | `0x0142` | Unresolved | Structured record accessed by generic loader; complete purpose unresolved | Unresolved | `0x080915C4` |
| 338 | `0x0152` | 20 | Firmware-update statistics/state, NOT WPP command 0x0152 | Established | `0x08040622` |
| 352 | `0x0160` | 4 | Bluetooth connection parameter/control setting; precise meaning unresolved | Partial | `0x0802689E` |
| 357 | `0x0165` | 36 | Repeated 36-byte structured records; purpose unresolved | Unresolved | `0x08091532` |
| 359 | `0x0167` | Unresolved | Update-cleanup marker; zero-length accesses observed | Partial | `0x08010B14` |
| 365 | `0x016D` | 48 | Additional weight-calibration input block | Partial | `0x08016B98` |
| 376 | `0x0178` | 4 | Circular-filesystem format/post-update state | Established | `0x080283F8` |
| 395 | `0x018B` | 132, 2572 | BS2 MAX30009 segment-impedance calibration structure; multiple access sizes | Established | `0x080353AE` |
| 401 | `0x0191` | 22 | BS2 MAX30009 segment-impedance calibration parameters | Established | `0x08032A0E` |
| 402 | `0x0192` | 4 | BS2 menu enable/disable setting; not ordered screen list | Established | `0x0800BB1C` |
| 403 | `0x0193` | 36 | BS2 history subsystem state / profile update structure | Partial | `0x0802F95E` |
| 406 | `0x0196` | 24 | Force-gauge temperature compensation/calibration | Established | `0x080132FC` |

DBLIB record **338 (`0x0152`)** describes update statistics/state. The same numeric value as WPP custom-screen command `0x0152` does not connect their functions. Database caches, logical bank selection and physical backing are separate concepts.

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
| Medical classification region | Session field `mcr` | Separate from Wi-Fi country and language; persistent key `0x011F` in the reviewed scale path |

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
| `0x09D5` | 12 | `start_field:BE32 \| end_field:BE32 \| feature_id:BE16 \| value:BE16` |
| `0x0100` | 0 | Apply/completion marker |

The shared feature structure defines the first two fields as start/end time fields. Do not assign units or expiry behavior to an unexplained nonzero value without validation. The profile table and boolean lookups described in this document retain/use the ID/value pair; they do not establish a device-side scheduling rule for those time fields.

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

These examples describe encoding only. They do not claim that this minimal record set is a sufficient, appropriate or complete configuration for a physical device. Named-user identifiers and actual configuration secrets are not included.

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
| 27 | `0x01060401` — 1.6.4.1 |
| 4 | `0x01010200` — 1.1.2.0 |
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
| 10 | 465 | 25 | Vascular Age |
| 11 | 464 | 23 | Nerve Response |

Body Water, Bone Mass, Weather and Air Quality are not selected in the supplied menu. Their IDs cannot be assigned from this list alone. In particular, the remaining pairs 41/15 and 65/10 in other profiles must not be arbitrarily assigned to those four labels.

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

Body Scan 2 also contains a direct network-session path using its own stored factory secret:

```text
authentication_hash = SHA256(MAC + ":" + stored_secret + ":" + server_nonce)
```

That request specifies `hashmethod=sha256`. It is separate from both the legacy MD5 calculation and the newer BLE challenge/proof path described below. A model can contain more than one authentication path; “newer device” does not mean “only one authentication mechanism.”

The stored factory secret uses persistent record `0x0003`, with space for 16 characters plus a terminator. A separate factory-personalization handler accepts supplied secret material, including a wrapped representation with auxiliary data at `0x0099`. The personalization erase path explicitly preserves the secret, MAC identity and client-TLS keys.

No write of this factory secret has been established as part of the normal account-association sequence documented here. That supports treating it separately from keys installed during ordinary pairing. The manufacturing process that originally chooses it is not established.

This path identifies a possible standalone authentication route **if the correct stored secret and any other applicable connection requirements are available**. It does not establish that an arbitrary client can obtain the secret, or that this device-side path has already been reproduced independently end to end.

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
3. The device signs the combined challenge data using its stored client-TLS signing key.
4. The response carries challenge metadata and signature material in the corresponding WPP structures.
5. The client submits the encoded challenge/signature in the server-session request.

The method identifier is `0x0807`, decimal **2055**. The signature is supplied in the request's `hash` field; that field name does not mean it is the same type of hash as the legacy MD5 value.

The BS2 stores the key material used by this handler under persistent record `0x012C`. The handler loads it locally and signs the fresh challenge on the scale; it reports missing client-TLS keys if that material cannot be loaded. This establishes a **private signing key available on the device**, rather than a public-key-only record whose signing operation must be performed by a server. The firmware's client-TLS naming does not make this key interchangeable with the account/client certificate used for BLE access.

### Confirmed distinction between BLE TLS and device proof

Additional protocol observations on December 1, 2026 establish the following:

- The examined account-specific certificate and matching Ed25519 private key were accepted for BLE TLS client authentication by the official application. Identity, connection-reason and battery exchanges then proceeded over the protected channel.
- The application subsequently requested a separate device proof using `0x09B2` / `0x09C2`. Acceptance at the TLS layer therefore does not satisfy this later stage.
- Three previously observed BS2 device-session proofs, each comprising a 64-byte signed message and a 64-byte signature, did **not** verify against that same account certificate's public key. This is direct evidence that those device proofs were signed with a different key.
- A response signed with the account key and using the identified proof structures, including the completion marker, did not advance setup. The application repeated its proof requests and eventually reported an error. Complete encrypted response records were observed arriving at the application's Bluetooth interface, so an omitted BLE fragment is not supported as the explanation for that exchange. These observations do not expose the exact server-side rejection reason.

The resulting credential distinction is: **BLE TLS access credential** authenticates the protected connection; **device-proof private key** produces the scale's later device-identity signature. A certificate permitting both TLS client and server authentication does not establish that its key is registered for device proof.

No WPP command exporting the private key in record `0x012C` has been identified in the documented work. Loading a persistent record internally is not evidence that it can be read remotely. The distributed firmware image does not supply the individual scale's persistent key. Whether the manufacturer retains another copy of the private key is unknown; the established fact is that the scale can sign locally. Key bytes, credentials and device-identifying proof values are not published here.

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

The metadata field has the value `0x00000807` in the identified response construction; its complete meaning is unresolved. It must not be relabeled as a feature ID, firmware version or server authentication-method identifier without further evidence.

This device proof is separate from the account certificate used in TLS, the KL-based existing-association proof and the firmware-update challenge. The exact conversion of these response fields into every upstream provisioning request is outside the established WPP mapping here.

## Firmware requests, approval and update transfer

Firmware handling has four independent layers: connection authentication, device-session creation, update approval, and transfer/image validation. Satisfying one is not proof that the others have succeeded.

### Request identity and account attribution

**Requesting a firmware offer or secure-update approval is not anonymous.** The authenticated flow identifies a particular device, not merely a product family or firmware revision:

- Device-session creation uses the stored hardware MAC identity in the authentication request, together with device-specific authentication/proof material. The firmware-offer request then carries the resulting device session identifier.
- The approval signature covers that same stored MAC identity as well as the firmware hash and current challenge. Approval is therefore explicitly device-bound.
- Withings can correlate the identified device with its server-side account association. Account-specific BLE TLS credentials and the persistent association/advertiser keys belong to the wider account/device relationship; they must not be treated as anonymous access credentials.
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

| Revision | Raw-key package offset | Main-application runtime address | Length |
|---|---|---|---:|
| 1781 | `0x000B5A6F` | `0x080BD9EF` | 32 |
| 1811 | `0x000B5BA0` | `0x080BDB20` | 32 |
| 1831 | `0x000B5D16` | `0x080BDC96` | 32 |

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

This construction was cryptographically confirmed for a BS2 firmware 1831 approval: Ed25519 verification succeeded using the corresponding 102-byte message, the supplied 64-byte signature and the embedded firmware-approval public key. The downloaded firmware file's computed SHA-512 also matched the first 64 bytes of that authenticated message. The approval public key is identical in the examined 1811 and 1831 firmware images, and is **different from the public key in the WBS15 CA certificate**. BLE TLS certificate trust and firmware approval must therefore not be treated as one interchangeable key role.

The file-authentication chain is:

```text
embedded approval public key
    -> verifies Ed25519 signature over hash || MAC || challenge
    -> authenticates the supplied SHA-512 value for that device/challenge
    -> matching SHA-512 authenticates the downloaded firmware bytes
```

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

The signature verification and signed-message construction above are confirmed; the signing service implementation and the location or custody of its private key remain unknown. The embedded public key permits verification, not creation of approvals. The device identity and challenge are both covered by the signature, so an earlier approval must not be assumed reusable for another device or a fresh challenge. This cryptographic verification does not assert a complete plaintext recording of the entire BS2 installation process.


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

A standalone client can authenticate to the owned scale, request a fresh device proof, establish its own authenticated device session, and request an offer. An existing account certificate is not established as sufficient to sign a fresh device proof. Having a firmware image does not provide the device's separate persistent factory secret or private signing key.

A direct network-session route may be possible with the correct stored secret, subject to the documented limitations. No model-only firmware-discovery endpoint, hardware-free arbitrary-device enrollment, or general credential-extraction WPP command has been established.

Handle expired sessions by authenticating again. Status 501 with an invalid-session error means the session was rejected; it is not evidence about whether a requested model or revision exists. Avoid repeated identical requests after rejection. Preserve the offered filename, use `-2`, `-3`, etc. on collisions, finish downloads through temporary files, and keep account/session credentials out of CDN download requests.

Downloading an image is not installing it. Cross-model firmware compatibility is not established.

## Authenticated local measurement retrieval

Authenticated local retrieval has been demonstrated on a previously provisioned Body Scan 2, model 19, using existing legitimate authentication material.

The documented conversation established TLS 1.3 with `TLS_CHACHA20_POLY1305_SHA256`, completed the existing-association WPP authentication exchange, and retrieved stored measurements through **`0x010F` GET_STATE and GET_ALL** operations.

Returned records included session metadata (`0x0116`), numerical measurements (`0x0117`), additional attributes, and transfer completion (`0x0100`). A completion TLV must not be confused with a command to acknowledge, delete or permanently consume the returned records.

No explicit measurement acknowledgment, synchronization-completion or deletion command was sent in that retrieval. Persistence of the retrieved records was not independently established. This finding establishes access to an already provisioned scale; it does not establish replacement credential installation or independent enrollment of a factory-reset device.

## Per-user monthly NHS and EDA context

Firmware 1831 explicitly parses two sets of monthly inputs: **Nerve Health Score (NHS)** and **Electro-Dermal Activity (EDA)**. Guided measurements are handled separately from non-guided/routine readings. These inputs are part of the per-user context in DBLIB record 5; they are not necessarily the final score displayed to a user.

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

The JSON descriptors at `0x080A7A0C–0x080A7A68` map these values into float fields in a temporary session structure. The profile-finalization path at `0x0804F5F0` copies the 380-byte profile from temporary offset `0x18`; the table above subtracts that staging prefix and therefore describes profile-relative offsets, not absolute RAM addresses. The record has capacity for eight profiles (3,040 bytes).

The measurement paths at `0x0801258A` and `0x08012672` feed the respective monthly groups and the current reading into the shared processor at `0x0803EA5C`. That wrapper explicitly distinguishes previous/current calendar months and guided/non-guided input types. Its diagnostics name `mlgs`, `mlr`, `mcgs`, `mcr`, and `curr_val`. No proprietary scoring equations are reproduced.

### Local monthly retention and rollover

The unflushed-measurement updater at `0x08050D48` selects the appropriate NHS/EDA and calendar-month slot, compares the stored value with the incoming reading, and retains the higher value in that path. This establishes **maximum-retention behavior**, not a fixed upper-limit clamp or proof that the final displayed score is always a raw monthly maximum.

The resynchronization code at `0x08050E34` distinguishes an adjacent-month transition from a larger discontinuity. Its helper at `0x080944F0` can move current values into previous-month slots and clear current slots, or clear both sets when continuity cannot be retained. These are calendar-month contexts, not an established rolling 30-day average. The guided/non-guided grouping must remain separate when interpreting those inputs.

### PWV history and additional response fields

The `pwv` object has parallel `t`, `v`, and `p` arrays and separate `t8`/`v8` scalar fields. The parser receives up to 16 timestamp/value/metadata entries using callbacks `0x08093E4E`, `0x08093E90`, and `0x08093ED2`. These callbacks fill from the end of their 16-element arrays. Timestamps are stored as 32-bit words, values as 16-bit words, and metadata as bytes. The complete meaning of `p` and the aggregation represented by `v8` remain unresolved; its name is not proof of an eight-reading arithmetic average.

The returned session can also contain longer names such as `nhsmmrval`, `edammrval`, `escmmrval` and related timestamps. Those names are absent from the inspected firmware-1831 string/schema mapping; the response alone does not establish that this build consumes them. Likewise, the observed `ecg` field is not mapped by the inspected per-user descriptor list, and its numeric values are not assigned an authorization enum here.

The classification-region field **`ind.mcr`** is separate from **`edamcr`**. Its descriptor at `0x080A7904` places the region at session offset `0x200`; the persistence path compares that value with record 287. Shared text within the field names does not imply shared semantics.

Introductory guidance screens have been observed to stop appearing after repeated use. Their counter, cutoff and persistence record remain unidentified; they are not assigned to the guided-measurement fields above.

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

Internal calibration command **`0x57`** retains the four-byte request `01 00 0F 00`, while its expected response grows from **28 to 32 bytes**. This is an internal subsystem exchange, not WPP command `0x0057`.

Both success and failure diagnostics add `init_std`, alongside standard error, temperature delta and initial sensor temperature. Component 11 adds the corresponding `Init_std` field. Its precise physical unit and numerical acceptance threshold remain unresolved; it is not a new body-temperature reading or a statement about displayed weight precision.

1831 checks an additional condition before calibration and after a nominally successful response; the second check can reject the result. It handles transport failure separately and initializes failure-report fields. The exact physical condition represented by the additional check remains unresolved. The persistent calibration-record size in this path remains **24 bytes**.

The standard-error diagnostic changes from signed `%ld` to unsigned `%lu`. That formatting change does not establish different CSV precision.

### Body-composition algorithm identifiers

| Firmware | Local algorithm identifier |
|---|---|
| 1781 | `0x0D040105` |
| 1811 | `0x0D040106` |
| 1831 | `0x0D040106` |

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

In the corresponding 23,676-byte calculation region, differences are accounted for by branch/address relocation and pointers to matching data. The corresponding 6,400-byte numeric/data region retains its non-pointer words. These are bounded findings, not proof that every helper or coefficient anywhere in the image is unchanged.

The corresponding provisioning behavior retains the ten accepted feature IDs, ECG variant precedence, exact-user lookup, first-occurrence cross-profile lookup, missing-versus-off distinction and Japan-mode cap. The feature table remains nine 52-byte slots with twelve tag positions per slot. This does not establish every authorization/display workflow or every menu behavior in 1831.

No additional BIA accuracy improvement is established for 1831. Temperature-dependent weight changes can indirectly alter composition results because weight is an input; that dependency does not demonstrate a new fat/muscle model or corrected accuracy against reference measurements.

## Firmware package and memory map

The following map covers package revisions 1781, 1811 and 1831, with runtime details primarily for 1831. File offsets, processor addresses and persistent record IDs are separate namespaces.

### Address conventions

- **Package offset:** zero-based byte position in the downloaded `.bin` container.
- **Component offset:** zero-based byte position inside one component.
- **Runtime address:** address used by code in the relevant processor's address space.
- **Persistent record ID:** logical database identifier, not a memory address or package offset.
- Every range below is **start-inclusive, end-exclusive**.

Multiple components use overlapping runtime addresses. They must be interpreted in their own image/processor or boot-stage context; this is not one contiguous live address space.

### Package identification

The access-bearing filename suffixes are omitted deliberately.

| Revision | Public label | Bytes | SHA-256 |
|---|---|---:|---|
| 1781 | `wbs15_1781_REDACTED.bin` | 1,709,844 | `e1dd0b8378189ed357370f122159477a1781784c4e885516c017ae6f08d92b16` |
| 1811 | `wbs15_1811_REDACTED.bin` | 1,710,148 | `3fde0abb7c648f8f44c8c8ef8834260f101877e93eee230222d62ae38372caf8` |
| 1831 | `wbs15_1831_REDACTED.bin` | 1,710,660 | `0add0af1bcf825c4c1c23996d017449c5550edee2bbc62606332393e86c1a519` |

### Container header

The first **128 bytes**, `[0x00000000, 0x00000080)`, contain the package directory and its checksum.

| Offset | Width | Observed interpretation |
|---|---:|---|
| `0x00` | 2 | Container format/version value `1` |
| `0x02` | 2 | Directory byte count `0x78` (120) |
| `0x04` | 120 | Six 20-byte component descriptors |
| `0x7C` | 4 | CRC-32 of bytes `[0x00, 0x7C)` |

Descriptor values are little-endian:

| Relative offset | Width | Field |
|---|---:|---|
| `+0x00` | 2 | Component type |
| `+0x02` | 2 | Value `0x0010`; consistent with a 16-byte descriptor payload |
| `+0x04` | 4 | Component package offset |
| `+0x08` | 4 | Component byte length |
| `+0x0C` | 4 | Component CRC-32 |
| `+0x10` | 4 | Version/auxiliary value; not populated uniformly |

All six descriptors and the header CRC were checked against the three listed packages. CRC is an integrity check; it is not the cryptographic firmware approval.

The format/version, directory byte count, descriptor integers and stored CRC are little-endian. Component offsets are relative to the beginning of the selected package/bank. A descriptor occupies **20 bytes total**: its four-byte type/length prefix is followed by the 16-byte payload denoted by `0x0010`. The directory CRC covers the first **124 bytes**, including that prefix and all six descriptors, and excludes its own four-byte stored value.

Component CRC extents are rounded up to a four-byte boundary. For these packages, only component 15 requires an extra padding byte; the other component lengths are already aligned. The CRC peripheral is configured with polynomial **`0x04C11DB7`**, initial state **`0xFFFFFFFF`**, reflected input/output processing and a final inversion. Standard `zlib.crc32()` reproduces the examined header and aligned payload CRCs. These checks were independently verified for revisions 1781, 1811 and 1831. No authentication signature is implied by a matching CRC.

### Revision 1831 component map

| Type | Package start | Package end | Bytes | Directory version | CRC-32 | Identification |
|---|---|---|---:|---:|---|---|
| 1 | `0x00000080` | `0x000C3120` | 798,880 | 1831 | `0xDB92DB1B` | Main application |
| 4 | `0x000C3120` | `0x000CB120` | 32,768 | 6 | `0x52B21604` | Bootloader image A |
| 9 | `0x000CB120` | `0x000D3120` | 32,768 | 0 | `0x08430D9F` | Bootloader image B |
| 11 | `0x000D3120` | `0x00136DA8` | 408,712 | 0 | `0xA24F17C4` | Secondary application; display/graphics routines identified |
| 13 | `0x00136DA8` | `0x001A1A3C` | 437,396 | 0 | `0x2ABEEC19` | Broadcom/Cypress 43430A1-family Wi-Fi firmware (SDIO) |
| 15 | `0x001A1A3C` | `0x001A1A43` | 7 | 0 | `0x15F94D97` | Product-family marker / metadata |

Component 15 declares seven bytes: `WBS15` followed by two NUL bytes. A final zero padding byte follows it. Its directory CRC matches the **eight-byte padded extent**, whereas the other five component CRCs match their declared payload lengths. The complete package therefore ends one byte after the declared component-15 payload.

Component 11 contains the graphics renderer, palettes, font/icon tables and secondary-device protocol routines. Describing it as the secondary application with display support is supported; assigning an exact MCU part or board function to every component is not established. Component 13 is identified as Broadcom/Cypress 43430A1-family Wi-Fi firmware by its internal build banner, Broadcom wireless-controller strings, SDIO driver strings and CLM data block. This identifies the firmware target family; the exact board-level module and silicon marking have not been independently confirmed.

### Component relocation across revisions

Each cell gives package start and byte length. Runtime addresses must not be calculated using another revision's package offset.

| Type | 1781: start / length | 1811: start / length | 1831: start / length |
|---|---|---|---|
| 1 | `0x00000080` / `0x000C2DF8` | `0x00000080` / `0x000C2F28` | `0x00000080` / `0x000C30A0` |
| 4 | `0x000C2E78` / `0x00008000` | `0x000C2FA8` / `0x00008000` | `0x000C3120` / `0x00008000` |
| 9 | `0x000CAE78` / `0x00008000` | `0x000CAFA8` / `0x00008000` | `0x000CB120` / `0x00008000` |
| 11 | `0x000D2E78` / `0x00063C00` | `0x000D2FA8` / `0x00063C00` | `0x000D3120` / `0x00063C88` |
| 13 | `0x00136A78` / `0x0006AC94` | `0x00136BA8` / `0x0006AC94` | `0x00136DA8` / `0x0006AC94` |
| 15 | `0x001A170C` / `0x00000007` | `0x001A183C` / `0x00000007` | `0x001A1A3C` / `0x00000007` |

Components 4, 9, 13 and 15 are byte-identical across the three packages. Component 11 is identical between 1781 and 1811, and changes in 1831. The main application changes in each revision.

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

### Runtime mappings and reset vectors

The main and secondary applications have link addresses consistent with base `0x08008000`. The two bootloader images have reset vectors in the `0x08000000` region. Initial stack pointers are `0x20040000` in each executable image; that value alone does not establish the complete RAM size, bank layout or every valid RAM region.

| Type | Runtime base used for interpretation | 1831 initial MSP | 1831 reset vector, including Thumb bit |
|---|---|---|---|
| 1 | `0x08008000` | `0x20040000` | `0x08015939` |
| 4 | `0x08000000` | `0x20040000` | `0x080008FD` |
| 9 | `0x08000000` | `0x20040000` | `0x08000691` |
| 11 | `0x08008000` | `0x20040000` | `0x0800B95D` |

For the main application in all three packages:

```text
runtime_address = 0x08008000 + package_offset - 0x00000080
package_offset  = runtime_address - 0x08008000 + 0x00000080
```

For the secondary application in **1831 only**:

```text
runtime_address = 0x08008000 + package_offset - 0x000D3120
package_offset  = runtime_address - 0x08008000 + 0x000D3120
```

These are image/link mappings, not a claim that every payload is simultaneously resident in one processor's internal flash. Main-application initialized-data load images and runtime `.data`/`.bss` boundaries have not been completely mapped here.

### Identified main-application routines and state, revision 1831

Routine addresses below omit the Thumb bit; function pointers normally add 1. RAM locations are transient runtime state and **not file offsets**.

| Runtime address / range | Kind | Identified role |
|---|---|---|
| `0x080404C8` | Code | Generates/stores the 32-byte secure-update challenge |
| `0x080404F8` | Code | Verifies update approval over hash, stored MAC and current challenge |
| `0x08041710` | Code | WPP `0x09C1` secure-update negotiation response |
| `0x0804176C` | Code | WPP `0x09C2` approval argument validation and result handling |
| `0x0804B11C` | Code | WPP `0x09B2` device-proof handler; loads record `0x012C` and signs |
| `0x0802BC0C` | Code | Dynamic Ed25519 TLS client-certificate initialization |
| `0x2000DBDD` | RAM | Secure-update challenge-generated flag |
| `[0x2000DBDE, 0x2000DBFE)` | RAM | Current 32-byte update challenge |
| `0x2000DBFE` | RAM | Update-approval-valid flag |
| `[0x2000DBFF, 0x2000DC3F)` | RAM | Accepted 64-byte update hash |

An approval is marked valid only after successful verification. These transient fields are separate from the persistent proof key and from any firmware file contents.

### Component 13: Wi-Fi firmware identification

Component 13 is executable Wi-Fi subsystem firmware rather than an unidentified graphics or configuration blob. Its unchanged payload is 437,396 bytes (`0x6AC94`) across 1781, 1811 and 1831.

The following offsets are **relative to component 13**. For 1831, add package base `0x00136DA8` to obtain the file offset.

| Component offset | Evidence |
|---|---|
| `0x00042598` | `7.45.96_TOB (test)` version string |
| `0x00059660` | `wlc_bmac_info_init` |
| `0x0005A6A1` | `SDIODEV` |
| `0x0005A6FB` | Broadcom SDPCMD CDC driver diagnostic |
| `0x0005B7C1` | Broadcom BCM 802.11 Wireless Controller diagnostic |
| `0x0005D204` | `CLM DATA` marker |
| `0x0006AB3A` | Full `43430a1-roml/sdio-g-...` build banner |

The build banner specifies version **7.45.96_TOB (test)**, build revision `gc019aadd`, date **Tue 2022-02-22 11:27:48 CST** (timezone text as stored), microcode **1043.20736**, and firmware identifier **01-cb831533**. The `(test)` text is part of the embedded version; it does not establish that the BS2 is operating in an experimental mode.

`43430a1` identifies the target family/revision named by this radio firmware. The feature string includes station/access-point, packet-filter, keepalive and other driver capabilities; compiled-in feature names do not establish that each mode is exposed or enabled by the scale. CLM data is consistent with radio regulatory/channel configuration, not evidence of a medical-feature region selector. No mapping from this data to ECG/SpO2 market eligibility is established.

The zero first vector word should not be interpreted using the main application's Cortex-M initial-stack-pointer assumption; this radio image has a different execution environment. Its physical load address and complete internal segmentation remain unmapped here.

### Limits and use

- Verify the package SHA-256 before applying any offset from this document.
- Component CRCs, a CA certificate, an update-approval public key and a device-proof private key have distinct purposes.
- Certificate/key bytes are not reproduced here; proprietary artwork appears only in the accompanying labeled contact sheets.
- No complete external-flash partition map, physical persistent-record placement, hardware debug unlock procedure or full peripheral-register map is asserted.
- Setup, provisioning and update behavior are covered in the preceding sections of this document.

## Display firmware and glyphs

### Secondary application: graphics and display assets, revision 1831

The following addresses belong to **component 11**, not the main application, despite overlapping numeric address ranges.

| Secondary runtime address | Component offset | Package offset | Identified role |
|---|---|---|---|
| `0x0800E6EC` | `0x000066EC` | `0x000D980C` | Select graphics/font table |
| `0x0800EB7C` | `0x00006B7C` | `0x000D9C9C` | Glyph rendering entry |
| `0x0801C45C` | `0x0001445C` | `0x000E757C` | Rectangle drawing primitive |
| `0x0802DC10` | `0x00025C10` | `0x000F8D30` | Unsupported-format diagnostic path |

The identified graphics inventory contains **86 table descriptors**. Descriptor runtime addresses span `0x080392B8` through `0x0803D7EC` (descriptor starting addresses, not a complete asset-region boundary).

The inventory includes text/number fonts, icon glyphs, palette-based layered composites and gradient-logo segments. Palettes use RGB565 in the identified drawing paths. Several glyphs combine into a single colored image; table or glyph count is not image count. Wi-Fi, Bluetooth and QR-like symbols are present in the identified collections. Birthday/New Year fireworks are procedurally drawn rather than one stored fireworks image. Asset addresses do not by themselves establish new or enabled medical capabilities.

### Glyph contact sheets

The accompanying sheets show **184 identified non-text entries**: 68 reconstructed combined images and 116 standalone glyphs from component 11. Combined images preserve identified palettes; four standalone glyphs use recovered RGB565 foreground colors from direct drawing call sites; the others are explicitly marked monochrome masks, not assertions of white on-device appearance. Table/glyph labels correspond to the extraction inventory. Text/number fonts, empty slots and redundant per-layer masks are excluded. These are identified assets, not proof that every graphic encoding or procedurally drawn screen is included.

[Complete contact sheet](images/body-scan-2/glyphs-complete.png)

![Graphics sheet 1 of 4](images/body-scan-2/glyphs-sheet-1.png)

![Graphics sheet 2 of 4](images/body-scan-2/glyphs-sheet-2.png)

![Graphics sheet 3 of 4](images/body-scan-2/glyphs-sheet-3.png)

![Graphics sheet 4 of 4](images/body-scan-2/glyphs-sheet-4.png)

The artwork remains the property of its respective rights holder. No firmware binary or credentials are included. Asset presence does not establish feature enablement or medical authorization.

## Serial debug interface

Local hardware testing now confirms readable serial debug output and an interactive `shell>` prompt through the USB-C connector. Continuity testing on the detached daughterboard maps `DBG_RX` to USB D+ (A6/B6), `DBG_TX` to D− (A7/B7), and GND to A1/B1. TP105 connects to both SBU contacts, which are tied together on the tested daughterboard.

The working external arrangement uses a 3.3 V TTL UART adapter, common ground, adapter TXD to D+, adapter RXD to D−, and a verified 3.3 V supply through a **10 kΩ resistor** to SBU1. VBUS is left unconnected. Terminal settings are **1,000,000 baud, 8N1, flow control off**. The exact mainboard name and detection logic of TP105 remain unresolved; these observations do not establish a universal bootloader unlock sequence.

See [USB-C serial debug interface](USB_C_DEBUG_INTERFACE.md) for the schematic, wiring precautions, and device-specific confirmation limits. A firmware shell prompt is not evidence of a Linux root account. No secrets or credential extraction procedures are included.

## Boot and native synchronization observations

A firmware-1831 startup trace establishes the following local sequence. This is a representative boot/synchronization, not a guarantee that every wake-up performs all stages.

### Firmware selection and component startup

The main bootloader reports version **6**, validates both firmware blocks by CRC, and finds the internal image matches firmware block 1 before normal startup. `FIRST_BOOT` in this trace is a boot-path message, not evidence of a factory reset: stored locale, database contents and network configuration remain available.

A separate `WSFLASH` component-update sequence reports bootloader version **11**, compares its bootloader and firmware CRCs, and reports that neither requires updating. Its final “Firmware upgrade OK, reboot!” message therefore does **not** establish that new firmware was installed. The later `WUCP task started` message belongs to this component communication sequence; the two reported bootloader versions must not be collapsed into one version field.

The Wi-Fi loader identifies a selected storage bank and logs a support-image offset of **`0x14EDA8`**, length **`0x6AC94`**. These are loader/storage coordinates, not asserted offsets in the downloaded package or CPU addresses. The native Wi-Fi path uses MHD, lwIP and BCM43438-named driver functions, providing live corroboration of the separate Broadcom support-image role.

### External firmware banks and internal-image validation

The inspected type-4 bootloader reads firmware-bank directories at external storage offsets **`0x18000`** (FWBLK1) and **`0x218000`** (FWBLK2). These firmware banks are separate from the smaller DBLIB banks described below. Each bank begins with the [container header and component descriptors](#container-header).

The bank-validation routine at `0x08002B4E` checks the directory and supported component CRCs. The selection path at `0x08000450` then compares the internal bootloader's 32 KiB CRC and the internal application's declared-length CRC against valid external descriptors. The main application's internal base is **`0x08008000`**. A matching bank permits the normal path; if no internal match exists, valid-bank availability and application-version fields participate in selection. A bad bank does not automatically invalidate a usable alternate bank.

The internal CRC comparison helper is `0x08002C42`; the CRC peripheral setup/update/finalization helpers are `0x08000BB4`, `0x08000BEC` and `0x08000C08`. A separate application-restore path copies from the selected external bank and compares written bytes. Recovery remains conditional on working boot code, a usable bank and functional storage; this is not a guarantee against bricking.

The Wi-Fi image's package offset `0x136DA8`, plus FWBLK1's base `0x18000`, gives the live loader offset `0x14EDA8`. This connects the package directory to the observed storage layout without treating an external-flash offset as a CPU address.

CRC-based boot validation and the normal updater's cryptographic approval are separate. No public-key verification was identified in this traced boot-validation path; no successful direct serial custom-image installation has been demonstrated. See the [security overview](SECURITY_DESIGN.md#7-debug-access-and-secure-boot-are-separate-boundaries).

### Database and shell lifecycle

The startup reports a valid default database and two valid writable banks. In the examined run, bank 1 is current at storage offset **`0x8000`**, and bank 2 is alternate at **`0x10000`**; each has size **`0x8000`** (32 KiB). Active-bank identity can change after database operations and must not be treated as a permanent per-record assignment.

The BS2 shell's normal `subsadd` dispatch calls `0x0802CAA8`. Its replacement path uses active/alternate database descriptors and can swap them after reconstruction; a fallback insertion path also exists. The read selector in `dump <bank> <id>` does not choose a subsequent write bank. Negative bank selection (`-1`) follows the current database. Optional `rom` writes have a separate dispatch path. No general interactive active-bank-selection command is established by this shell parser.

After `exit`, startup proceeds into force-temperature calibration scheduling, tare initialization, sensor initialization, and an autonomous native synchronization. The transient prompt printed alongside `rc=0` does not establish that execution remained blocked in the shell. After successful synchronization, the trace prints `COMFORT_RESET`, restarts the main application with reset reason **5**, and returns to the attached shell. No accompanying fault dump or watchdog-expiry message establishes a crash in this sequence.

The startup's “Use default cal” message carries a **battery** subsystem prefix; it is not evidence that weight/BIA calibration was erased. An initially invalid time triggers time-related database cleanup before synchronization supplies a corrected clock.

### Native session configuration and diagnostic transfers

The native HTTPS client loads the dynamic client-certificate path and completes a handshake, then obtains session configuration. The response supplies per-user context, classification region (`ind.mcr`), ordered screens, and separate device/user feature settings. Separate modification timestamps exist for screens, screen content and features. The summary response additionally carries weight history, a goal value and daily steps. No personal values or credentials are reproduced here.

The observed outbound maintenance stages are:

| Stage | Observed transfer | Limit |
|---|---|---|
| Database, `type=3` | Flash-export data: **10,904 bytes**; RAM-export data: **334 bytes** | Export payloads, not direct maps of every physical record or memory byte |
| Logs, `type=7` | Device log upload completes successfully | Log contents and byte count are not shown |
| Raw data, `type=5` | Raw-data upload stage completes successfully | Recording content and byte count are not established; raw-data type 6 is explicitly skipped under the current mask |
| Events | Event flush reports zero events | Applies only to the observed session |

The database exporter separately reports ROM and user flash usage. Export byte counts and storage-usage counts are different measures. RAM-exported entries may be generated runtime information; they must not all be relabeled persistent records. These observations describe the device's native behavior and do not add a client implementation or an enrollment procedure.

## Protocol emulator

The [Body Scan 2 WPP Protocol Emulator](../tools/BodyScan-2-WPP-Emulator/README.md), under `tools/BodyScan-2-WPP-Emulator/`, is a Raspberry Pi 4 proof of concept for **pairing experiments with the official Withings app**. It reproduces selected BLE advertising, GATT, TLS and WPP responses, including identity, device proof, simulated Wi-Fi, feature/menu settings and empty custom-screen completion.

A primary research purpose is **observing the official app's provisioning sequence inside TLS**. A custom client can retrieve measurements and perform supported provisioning operations with valid credentials, but it must implement the correct command sequence, payloads and state handling. Its own exchanges do not expose what the official app sends during provisioning. The emulator lets the official app drive those exchanges while observing them from the simulated scale endpoint. The ephemeral key agreement used by TLS 1.3 means long-term certificates and private keys alone are insufficient to decrypt a passive capture of a real app-to-scale exchange. The emulator participates as the scale-side TLS endpoint and can therefore inspect WPP after decryption in its own session. Default logs expose command/TLV metadata and state transitions with sensitive contents omitted; this is not passive decryption or a defeat of TLS.

| Capability | Scope |
|---|---|
| Existing-device pairing | Uses an existing scale's identity and matching credentials, supplied separately by the user |
| App device entry | Treated as the original scale, not a new independent device; an already-paired physical scale continues to work |
| Measurements | Not implemented; it does not take measurements or upload measurement records |
| Wi-Fi/settings | Simulated; does not change the Pi's connection or configure a physical scale |
| Previously-associated authentication (`0x0128`) | Not implemented |
| Firmware image transfer and nonempty custom-screen content | Not implemented |
| New device identities | Does not provide a way to create or register additional fictitious scales |

**Stop the emulator with Ctrl-C as soon as pairing succeeds.** If it remains running, the app can attempt pairing again. This tool is not intended to run continuously as a measurement or synchronization service.

The repository contains placeholder configuration only. Private identity data, certificates and keys must be supplied separately; the disclosure policy applies. The emulator itself makes no backend requests, but the official app used during the experiment can communicate with Withings services. See the tool's README for installation, configuration formats and usage.

## Completion, limitations and remaining questions

Setup completion and disconnect are separate operations (`0x0113` and `0x0110` in the established command map). A successful command response is not evidence that every desired feature or screen is usable.

Later synchronization has its own systems for session/profile updates, measurements, signals, events, features, menus, locale and units. Menu synchronization can be skipped when the client's synchronized flag says no update is required. Keep transport completion, logical-document completion, persistence completion and user-facing setup completion distinct.

### Remaining work

The strongest newly resolved part is the complete structured menu record and its multi-packet replacement behavior. These remaining areas must not be silently filled with guesses:

- The outer installation coordinator's full chronological orchestration of transport, network choice, association, any upgrade/reconnect and final setup completion.
- The complete upstream screen-selection policy: active-state filtering, dependency handling, rank normalization, nonembedded content and every fallback branch.
- A complete authorized session document schema and the full meaning/default behavior of every profile field.
- Factory-reset enrollment, credential issuance/replacement and recovery from interruption at each stage.
- A verified way to request an empty user menu, rather than omitting the profile or replacing it with a nonempty list.
- Every timeout, retry, capability distinction and error/status mapping for each firmware version.

The existence of defined WPP messages makes an independent client feasible to investigate. It does not establish hardware-free device authentication, the ability to manufacture vendor approval signatures, or complete independent factory enrollment.

The precise certificate trust anchor, issuance process and validation policy remain unresolved. Persistence of accepted TLS credentials after reset does not establish that all later enrollment requirements survive reset or can operate offline.

Full feature eligibility, per-user authorization, ECG review clearing and instant-result behavior must not be inferred from one feature flag. Configuration behavior does not establish clinical validity, regulatory authorization, or suitability for diagnosis or treatment.

This study is independent of Withings. For the generic WPP command catalogue and other device families, see [COMMAND_REFERENCE.md](COMMAND_REFERENCE.md) and [PROTOCOL.md](PROTOCOL.md). All Body Scan 2 findings consolidated here stand on their stated version and evidence limits.
