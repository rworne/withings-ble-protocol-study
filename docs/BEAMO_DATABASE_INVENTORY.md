# BeamO diagnostic database inventory

**Model:** SCT02 / BeamO. **Firmware:** 781.  
**Companion:** [BeamO reference](BEAMO.md), [WPP command reference](COMMAND_REFERENCE.md).

This is a sanitized inventory of a complete local diagnostic export. It documents record IDs, sizes, observed structures and identified purposes. All example names, account/profile IDs, addresses and dates below are synthetic. Authentication values are replaced with explicit redaction markers. Unknown binary values, calibration values, bonding payloads, original timestamps and raw logs are omitted rather than reproduced in another encoding.

The original export and decoded private inventory are not included. No device secret, association key, advertiser key, certificate payload or private signing material is published here. Record IDs, command IDs, field lengths and firmware addresses are protocol metadata, not individual credentials.

The broader firmware-derived [BeamO DBLIB catalogue](BEAMO.md#dblib-record-catalogue) also covers records absent from this particular export, including certificate and signing-material containers.

## Export structure

The examined capture contained 108 WPP frames, 8,760 bytes and a completion marker, without general errors.

| Export category | Announced value | Delivered payload bytes | Interpretation |
|---|---:|---:|---|
| 3 | 5,810 | 5,810 | Database export, including stored records and generated records |
| 5 | 0 | 0 | No raw recordings returned |
| 7 | 5 | 1,455 | Log stream; the announced value is not interpreted as its byte length |

Command `0x0118` selects diagnostic export. TLV `0x0962` selects raw-data read mode; value 0 requests read-all. Read-all does not advance the recording FIFO. Command `0x0117` / TLV `0x011E` changes the persistent debug mask. Category selection is controlled by that mask: bit `0x01` selects database export, `0x02` logs, and `0x10` raw data. The examined mask was `0x13`; the export did not require changing it. This is not an interactive shell.

Within the database payload, records use little-endian `id:u16 | length:u16 | value[length]`. Two eight-byte separators beginning with `0xFFFF` divide this sample into three sections. The remaining separator fields are not assigned here. The complete 5,810-byte stream parses into 61 records.

Sections 1 and 2 contain stored-record exports. Section 3 is assembled by registered callbacks and contains generated runtime information and constants. It is **not evidence of a third physical flash bank**. Duplicate record IDs are preserved as separate entries; they must not silently overwrite one another in an inventory.

## Record inventory

“Confirmed” refers to the supported purpose or structure, not to complete decoding of every byte. Candidate roles and unresolved fields are explicitly qualified. These sizes describe this export and need not be universal across firmware revisions.

| Entry | Section | Record ID | Bytes | Identified purpose | Evidence level / remaining limits |
|---|---|---|---:|---|---|
| 1 | 1 | `0x0001` | 18 | Device MAC | confirmed |
| 2 | 1 | `0x0099` | 8 | Auxiliary input to alternate device-secret transformation | confirmed use; cryptographic interpretation unresolved |
| 3 | 1 | `0x0003` | 17 | Native server-session secret | confirmed |
| 4 | 1 | `0x0002` | 22 | Web-service target (wstarget) | confirmed |
| 5 | 1 | `0x000B` | 4 | Manufacturing identifier | confirmed |
| 6 | 1 | `0x004C` | 4 | Factory firmware version | confirmed |
| 7 | 1 | `0x007D` | 2048 | PLS station-ID / UTC timestamp table | confirmed layout; manufacturing/provisioning history is an inference from station IDs |
| 8 | 1 | `0x00B5` | 8 | Battery calibration | confirmed; internal fields unresolved |
| 9 | 1 | `0x0076` | 4 | 32 kHz quartz calibration/frequency | confirmed; logged in millihertz |
| 10 | 1 | `0x00E3` | 22 | Hardware part identifier | confirmed; encoding unresolved |
| 11 | 1 | `0x00E3` | 22 | Hardware part identifier | confirmed; encoding unresolved |
| 12 | 1 | `0x0066` | 68 | Optical sensor crosstalk calibration | confirmed MAX8614X subsystem |
| 13 | 1 | `0x0185` | 4 | Thermopile sensitivity calibration | confirmed TPIS1386 subsystem |
| 14 | 1 | `0x0059` | 160 | Finger force-gauge factory calibration table | confirmed DF880X subsystem |
| 15 | 2 | `0x00F6` | 12 | Firmware-version and post-update state | confirmed; three uint32 words |
| 16 | 2 | `0x00A2` | 1 | Factory-state flag | confirmed |
| 17 | 2 | `0x0106` | 12 | Raw-recording storage format and geometry | confirmed; two version bytes and base/size words |
| 18 | 2 | `0x0103` | 4 | Vasistas format/version state | confirmed; reset writes 0x10 |
| 19 | 2 | `0x00ED` | 4 | WFTL format/version state | confirmed subsystem; detailed value semantics unresolved |
| 20 | 2 | `0x0102` | 72 | WFTL persistent state | confirmed subsystem; layout unresolved |
| 21 | 2 | `0x0058` | 1 | Remembered bootloader version | confirmed |
| 22 | 2 | `0x0010` | 148 | Connection extras configuration | candidate from connection-manager accesses |
| 23 | 2 | `0x0039` | 4 | Connectivity mode | confirmed; 1 selects WIFI in inspected logging branch |
| 24 | 2 | `0x0150` | 1 | Installation/setup state | confirmed state record; 3 written on one successful SETUP_OK path, 1 on alternate path; full enum unresolved |
| 25 | 2 | `0x0019` | 8 | Battery state information | confirmed subsystem; full layout unresolved |
| 26 | 2 | `0x0121` | 6 | Bluetooth random static address | confirmed |
| 27 | 2 | `0x0077` | 364 | Reset-context history | confirmed; five-slot rotating history |
| 28 | 2 | `0x0037` | 4 | Wake count before installation | confirmed |
| 29 | 2 | `0x00A1` | 16 | Persistent 16-byte Bluetooth random material | confirmed generation/storage; exact key role not established |
| 30 | 2 | `0x00CE` | 380 | Bluetooth SMP bonding storage | confirmed; contains structured bonding records |
| 31 | 2 | `0x0016` | 4 | Wi-Fi country configuration | confirmed; separate from medical classification region |
| 32 | 2 | `0x000E` | 36 | Last connection information | confirmed subsystem; full layout unresolved |
| 33 | 2 | `0x001B` | 4 | Wi-Fi connection delay | confirmed |
| 34 | 2 | `0x000A` | 16 | Static IPv4 configuration | confirmed subsystem; address field order unresolved |
| 35 | 2 | `0x00CF` | 320 | Account association secret slots (KL) | confirmed; eight 40-byte slots |
| 36 | 2 | `0x0079` | 33 | Advertiser key | confirmed from account-secret installation handler |
| 37 | 2 | `0x000F` | 4 | Clock time-delta/drift correction | confirmed |
| 38 | 2 | `0x0004` | 12 | Time configuration/constants | confirmed subsystem; full field layout unresolved |
| 39 | 2 | `0x0044` | 4 | Temperature unit preference | confirmed; enumeration mapping unresolved |
| 40 | 2 | `0x005B` | 4 | Debug mask | confirmed |
| 41 | 2 | `0x011F` | 1 | Classification region | confirmed; numeric region mapping not assigned |
| 42 | 2 | `0x0005` | 544 | User/profile list | confirmed subsystem; individual field layout unresolved |
| 43 | 2 | `0x013B` | 324 | Per-profile feature table | confirmed; raw layout supplied |
| 44 | 2 | `0x0033` | 4 | Remembered selected user/profile ID | confirmed selection persisted after comparing user ID |
| 45 | 2 | `0x0047` | 64 | Accumulated 32-element uint16 counter table | confirmed structure; counter meanings unresolved |
| 46 | 2 | `0x0038` | 192 | LPC trend/log history | confirmed firmware terminology; acronym not expanded |
| 47 | 2 | `0x006E` | 260 | Versioned per-user measurement settings | confirmed; version word plus eight 32-byte user slots |
| 48 | 2 | `0x00FF` | 4 | Connection-manager restore sentinel/state | confirmed special restore handling; exact state semantics unresolved |
| 49 | 2 | `0x0031` | 84 | Wake-up alarm-manager state | confirmed serialized structure: seven IDs, seven timing words, seven auxiliary words |
| 50 | 2 | `0x0027` | 8 | Hardware RTC backup-register snapshot | confirmed two raw words copied from MMIO 0x40002860 and 0x40002864; individual bit meanings unresolved |
| 51 | 2 | `0x0141` | 80 | Backend/bootstrap redirect configuration | confirmed subsystem; domain/service layout unresolved |
| 52 | 2 | `0x005C` | 16 | Thermometer room-temperature state | confirmed subsystem; four-word units/layout unresolved |
| 53 | 3 | `0x0139` | 8 | Runtime timing snapshot | confirmed generated export; clock word plus runtime word, second role unresolved |
| 54 | 3 | `0x010C` | 2 | Generated fixed capability/constant value | confirmed export writes uint16 0x10; meaning unresolved |
| 55 | 3 | `0x0125` | 8 | Runtime tilt-sensor statistics | confirmed generated export; two counters, exact names unresolved |
| 56 | 3 | `0x013A` | 12 | Runtime state/timing entries | confirmed generated export; five entries from subsystem state table; not key material |
| 57 | 3 | `0x013A` | 12 | Runtime state/timing entries | confirmed generated export; five entries from subsystem state table; not key material |
| 58 | 3 | `0x013A` | 12 | Runtime state/timing entries | confirmed generated export; five entries from subsystem state table; not key material |
| 59 | 3 | `0x013A` | 12 | Runtime state/timing entries | confirmed generated export; five entries from subsystem state table; not key material |
| 60 | 3 | `0x013A` | 12 | Runtime state/timing entries | confirmed generated export; five entries from subsystem state table; not key material |
| 61 | 3 | `0x014A` | 8 | Database flash usage | confirmed generated export; ROM bytes then USER bytes |

## Identity and authentication records

These records have distinct roles and are not interchangeable:

| Record | Structure / purpose | Sanitized example |
|---|---|---|
| `0x0001` | MAC identity; 18-byte string buffer | `02:00:00:00:00:01` plus NUL; synthetic address |
| `0x0003` | Persistent native backend-session secret; 17-byte buffer | `[REDACTED_DEVICE_SECRET]` |
| `0x0099` | Eight-byte auxiliary input to an alternate secret-transformation path | `[REDACTED_AUXILIARY_VALUE]` |
| `0x0079` | Advertiser key, stored as a 33-byte string buffer | `[REDACTED_ADVERTISER_KEY]` |
| `0x00CF` | Eight 40-byte association slots: account ID at +0, secret string at +4 (33-byte buffer), three trailing bytes not assigned | Account `100001`; secret `[REDACTED_KL]` |
| `0x00A1` | Persistent 16-byte Bluetooth random material; exact key role not established | `[REDACTED_BLUETOOTH_MATERIAL]` |
| `0x00CE` | Bluetooth SMP bonding storage; individual subfields not fully decoded | `[REDACTED_BONDING_DATA]` |
| `0x0121` | Six-byte saved random static Bluetooth address; display order requires care | `[REDACTED_BLUETOOTH_ADDRESS]` |

The account-secret installation handler at `0x08020654` reads advertiser storage `0x0079`, parses account/KL TLV `0x0135`, and advertiser-key TLV `0x0136`. The account-secret helper at `0x08070CD4` uses `0x00CF` as an eight-slot table with 40-byte stride.

The native backend session path obtains a fresh challenge from `once` using `action=get`, then calculates a SHA-256 authentication hash over the formatted string `MAC:device_secret:challenge`. The challenge and resulting session ID are transient protocol values; the device secret is persistent. Server-side single-use enforcement and challenge lifetime have not been independently established.

The separately identified device-proof signing record `0x012C` and certificate-related record `0x012B` were **not present as top-level records in this export**. That observation does not prove that no sensitive material can be nested elsewhere. The device secret and association KL are not substitutes for the device-proof signing key.

## Profiles and feature configuration

### User list: `0x0005`

The 544-byte record contains eight 68-byte slots. The inspected selector reads the user ID at slot +0 and copies a name from +8 into a 16-byte display buffer. Remaining fields are not assigned here. Account association IDs and individual user/profile IDs belong to separate namespaces.

```json
{
  "synthetic_example": true,
  "association_account_id": 100001,
  "users": [
    {"user_id": 200001, "display_name": "User A"},
    {"user_id": 200002, "display_name": "User B"}
  ]
}
```

### Selected user: `0x0033`

A four-byte user ID remembered by the selector. The setter at `0x08061BFC` persists the selected profile after comparing it with the stored choice. Synthetic value: `200001`.

### Per-user settings: `0x006E`

The 260-byte record is a four-byte version followed by eight 32-byte user-settings slots. Each slot begins with a user ID, followed by seven words whose individual meanings are not fully assigned here. The firmware loads, matches and migrates settings by user ID (`0x08040154` onward). A schema version is not a measurement value.

### Feature table: `0x013B`

Nine 36-byte slots. Each contains a four-byte user ID followed by eight four-byte feature entries: `feature_id:u16 | flags:u16`, all little-endian. Bit 0 of flags is the on/off value. A missing feature and an explicitly disabled feature are distinct. User 0 is the guest/default target in the inspected lookup; named users do not automatically inherit its entries.

```json
{
  "synthetic_example": true,
  "profiles": [
    {
      "user_id": 200001,
      "features": [
        {"feature_id": 80, "enabled": true},
        {"feature_id": 81, "enabled": true},
        {"feature_id": 82, "enabled": false}
      ]
    }
  ]
}
```

These examples illustrate the decoded schema, not captured JSON or the exact wire representation. See the [BeamO feature discussion](BEAMO.md) for activation precedence and algorithm-selection qualifications.

## Three previously unresolved records

### `0x007D`: PLS station timestamps

A 2,048-byte table of 256 eight-byte slots:

| Offset | Field |
|---|---|
| +0 | Station ID, little-endian uint16; zero denotes an unused slot in the inspected lookup |
| +2 | Two bytes not assigned |
| +4 | UTC timestamp, little-endian uint32 |

The sample has eight populated slots. Their identifiers are 10, 20, 30, 40, 50, 60, 61 and 65; exact station names are unknown. Firmware messages explicitly use `station` and `utc`, and the shell help lists `get <id>`, `set <id> <utc>`, `rm <id>|all`, and `list`. The save path is `0x08037584`; slot management is `0x080375A4`.

Manufacturing/provisioning history is a reasonable interpretation, **not a confirmed mapping of station IDs to factory operations**. Actual dates are omitted. A synthetic slot would be `{ "station_id": 10, "utc": "2025-01-01T00:00:00Z" }`. This is a timestamp table, not a private-key structure.

### `0x0031`: wake-up alarm-manager state

An 84-byte serialization of three arrays, each containing seven little-endian uint32 values:

1. Alarm IDs (promoted from byte-sized RAM fields).
2. Timing values.
3. Auxiliary words.

Serializer `0x08020CD8` copies these fields from alarm-manager RAM. Related messages identify `alarm_manager`, setting and defusing alarms, and the wake-up alarm ID. Exact timing units/epoch and auxiliary-word semantics remain unconfirmed. The values should not be interpreted as IEEE-754 floats merely because that conversion yields a finite number.

### `0x0027`: backup-register snapshot

Eight bytes copied directly from hardware addresses `0x40002860` and `0x40002864` by `0x080216CC`. The neighboring diagnostic command identifies this subsystem as `bkp` and offers backup-register dump/erase operations. The record is a snapshot of two RTC backup-register words. Their individual bit meanings are not assigned here. The snapshot is not an ephemeral-key object.

## Other decoded structures and limits

- `0x00F6`: three uint32 words. Word 2 tracks remembered firmware version; word 1 participates in post-update handling; word 0 is a time-related marker whose precise lifecycle is not fully assigned.
- `0x0106`: 12-byte raw-recording geometry. Bytes 0 and 1 are compared with 1, word +4 with `0x560000`, and word +8 with `0x100000`. The firmware writes those expected values in `0x08077638`.
- `0x0047`: 32 uint16 counters accumulated element-wise; the individual counters remain unnamed.
- `0x0077`: reset-context history with a five-slot rotating selection. Full reset-context decoding remains incomplete.
- `0x0150`: installation/setup state. One successful `SETUP_OK` path writes 3 and another branch writes 1; this is not a complete enum specification.
- `0x00FF`: connection-manager restore state/sentinel with special handling. Its full value semantics remain unresolved.
- Calibration records are identified by subsystem; numeric contents and complete calibration equations are not published in this inventory.

## Generated diagnostic section

The registered export descriptor table at `0x080085F8..0x08008634` supplies these record types:

| Record | Callback | Identified content |
|---|---|---|
| `0x0139` | `0x0807334E`, calling `0x0802BC3C` | Clock/runtime snapshot: two words; second word's exact meaning unresolved |
| `0x010C` | `0x08078FBE` | Fixed uint16 value `0x10`; capability meaning unresolved |
| `0x0125` | `0x08013DDC` | Two tilt-sensor statistic words; individual counter names unresolved |
| `0x013A` | `0x0802BD28` | Five 12-byte runtime state/timing entries from a subsystem state table |
| `0x014A` | `0x08030168` | Two database flash-usage words: ROM bytes, then USER bytes |

A record ID can therefore describe an export-time snapshot rather than a stored credential. This distinction is essential when interpreting the inventory.
