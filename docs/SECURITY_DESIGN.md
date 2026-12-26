# Withings Device Security Design

## Scope

This overview explains the security boundaries identified in the device references, particularly Body Scan 2 (WBS15), BeamO (SCT02) and BPM Vision (WPM08). Findings apply to the examined firmware versions and code paths. Older scales can have materially different update and authentication behavior.

The repository documents mechanisms and experiments on personally owned hardware. It does not distribute credential or certificate contents, private keys, usable firmware download URLs, firmware binaries, or instructions for manipulating Withings services to obtain them. Requests for those materials will not be fulfilled. Proprietary measurement equations are not published.

## The design in brief

Several independent layers protect different operations:

1. A factory-provisioned device identity identifies an existing physical device.
2. Account-associated credentials permit particular local communication and association flows.
3. Fresh challenge/response exchanges demonstrate possession of private signing material.
4. Server-supplied provisioning establishes applicable features, regional settings and user configuration.
5. A separate firmware-approval authority authorizes an image for a particular device and update challenge.

Access to one layer does not automatically grant authority over the others. In particular, a device private key is not the vendor's certificate-issuing key or firmware-approval signing key.

## Security flow at a glance

These diagrams separate related security operations. They are not a claim that every model or every connection performs all of them in one fixed sequence. The TLS-over-BLE branch is specific to the examined BS2 path; the examined BeamO pairing path uses WPP without that additional TLS layer.

```mermaid
%%{init: {"flowchart": {"htmlLabels": false, "padding": 24}, "themeVariables": {"fontFamily": "Arial, sans-serif", "fontSize": "16px"}}}%%
flowchart TD
    Factory["Factory-provisioned<br/>device identity"] --> DeviceCert["Device certificate<br/>and signing material"]
    DeviceCert --> NativeTLS["Backend TLS<br/>client identity"]
    DeviceCert --> Proof["Fresh WPP<br/>device proof"]
    NativeTLS --> Service["Withings services"]
    Proof --> Service
    Account["Account BLE certificate<br/>and private key"] --> BLE["BS2 TLS over BLE"]
    BLE --> WPP["Protected local<br/>WPP exchanges"]
    KL["Matching<br/>association KL"] --> Association["Association<br/>authentication"]
    WPP --> Association
    Association --> Local["Authenticated<br/>measurement retrieval"]
    Service --> Config["Device and user<br/>provisioning"]
    Config --> Features["Region and<br/>feature settings"]
    Vendor["Vendor update<br/>signing authority"] --> Approval["Firmware approval"]
    Approval --> Update["Verify approval<br/>before installation"]
```

**Separate credentials, separate authority:** installing a custom KL was demonstrated on BeamO and BS2. BS2 still required the Withings-issued BLE TLS certificate and private key. Neither a custom KL nor a device identity key supplies the separate vendor firmware-approval signing authority.

### Modern firmware-update approval

```mermaid
%%{init: {"flowchart": {"htmlLabels": false, "padding": 24}, "themeVariables": {"fontFamily": "Arial, sans-serif", "fontSize": "16px"}}}%%
flowchart TD
    Image["Firmware image"] --> Hash["Compute SHA-512"]
    Identity["Stored device MAC"] --> Message["Image hash, MAC<br/>and update challenge"]
    Challenge["Fresh device<br/>update challenge"] --> Message
    Hash --> Message
    Message --> Signed["Vendor-signed approval"]
    Signed --> Verify["Verify signature<br/>with approval key"]
    Verify --> Result{"Approval and<br/>image hash valid?"}
    Result -->|Yes| Install["Continue normal<br/>update installation"]
    Result -->|No| Reject["Reject approval<br/>or image"]
```

This represents the verified modern approval construction, not an assertion about every older Withings model. Downloading a file, authenticating a device, approving an update and checking boot-time integrity are distinct operations.

## 1. Factory identity: an existing device, not an arbitrary new one

The examined devices keep factory identity material in a logical ROM database. Here, ROM describes the database category. It does not establish that the underlying storage is physically immutable. The protocol distinguishes device identity, account association and firmware approval.

The issuer signature binds the certificate subject to its public key. Altering either invalidates the signature.

### Lifetime and renewal

The observed certificates have expiry dates roughly a century after the family CA's issuance. This strongly suggests an identity intended to last for the device's useful life, rather than routine short-term renewal. It does not prove when an individual certificate was installed, whether the manufacturer retains individual private keys, or whether a supported replacement/revocation procedure exists. Those procedures are not established by this research.

### Device-held information

The device uses locally held credentials for authentication. The protocol description covers the role of each exchange. Internal credential locations and lookup procedures are omitted.

## 2. Account access is separate from factory identity

Account-specific certificate/key material issued during post-manufacturing provisioning has been used successfully for BS2 local TLS-over-BLE access. Association KL and advertiser values have their own roles and lifecycles.

| Material | Purpose in the identified paths | What it does not establish |
|---|---|---|
| Account-specific BLE TLS certificate/key | Authenticated local transport | A newly certified factory device identity |
| Association KL | Previously-associated challenge/response (`0x0128`); arbitrary replacement demonstrated on BeamO and BS2 | Replacement of BS2 TLS credentials or authority to sign firmware approvals |
| Advertiser key | Association/advertising-related identity handling | Device firmware-signing authority |
| Factory device secret | Native application-level session authentication | Interchangeability with an Ed25519 private key |
| Device certificate and corresponding signing material | Native TLS client identity and identified device-proof operations | Possession of a vendor CA or firmware-approval private key |

These are separate roles, even when a particular implementation reuses device signing material for more than one operation.

### TLS over BLE on Body Scan 2

The scale acts as the TLS client and the local app as the TLS server. The application data inside that transport is WPP. Valid existing account-specific TLS certificate/key material has established protected communication. Acceptance of independently generated replacement **TLS certificate/key material** has not been demonstrated; the complete TLS trust policy remains unresolved. This limitation concerns TLS credentials, not association KL replacement.

#### Account-level certificate characteristics and normal-vs-pairing authorization

Controlled testing using two independent accounts and a physically owned **Body Scan 2 (`WBS15`, firmware `1781`)** clarifies the structure and device-side enforcement of manufacturer-issued account-level TLS certificates *(retrieval methods and key data are intentionally omitted)*:

- **Identity, issuer, and validity:** Issued client certificates use `CN=account:<account-id>` as the subject, carry `TLS Web Server Authentication` and `TLS Web Client Authentication` EKUs, are signed with **Ed25519** by the model-specific CA (`CN=WBS15` for model `19` / Body Scan 2; `CN=WBS16` for model `20` / Body Fit), and carry ~99-year validity periods (August 2125 for `WBS15`; November 2125 for `WBS16`). Separate accounts received distinct private keys.
- **Normal-operation vs. pairing-mode authorization:** During normal operation, the associated account (**Account A**) completed TLS 1.3 (`TLS_CHACHA20_POLY1305_SHA256`), WPP mutual authentication (`0x0128`), and `GET_ALL`. An unassociated account (**Account B**) holding a valid `CN=WBS15`-signed certificate was **rejected with TLS alert `bad_certificate`**—even when supplying Account A's ID during initialization—demonstrating that normal operation does not accept arbitrary `CN=WBS15`-signed account certificates. In **pairing mode**, Account B completed TLS 1.3 and received `0x0101` (`TLVs=0101,012c`), without completing WPP mutual authentication or retrieving measurements; afterward, Account A remained authorized and Account B was again rejected with `bad_certificate`. The exact internal check enforcing the normal-mode rejection alongside CA-chain verification has not been fully traced.
- **Revocation status:** Whether an independent revocation mechanism exists for these long-lived certificates is not established by these tests.

### Replaceable association KL: demonstrated on BeamO and Body Scan 2

Arbitrary association KL values were successfully installed and accepted on the tested BeamO and BS2. An independent local client using the matching chosen KL retrieved measurements. This establishes that local measurement access does not require retaining the original association KL.

On **BS2**, the independent client still required the **Withings-issued account-specific TLS certificate and matching private key** to establish the TLS-over-BLE connection. The custom KL was then used for the separate WPP association-authentication exchange inside that protected transport. Choosing a KL did not bypass or replace TLS certificate authentication.

The official Withings app does not automatically acquire an independently chosen key. Replacing the device's KL can break official-app BLE communication because its expected association credentials no longer match; that breakage was demonstrated on BeamO. A custom client must use the installed key. Acceptance by the device does not update the app or service's copy.

These results establish replaceable local association credentials on both tested models. They do **not** establish arbitrary replacement of BS2 TLS certificates, issuance of a new factory identity, or firmware-approval authority.

BeamO's examined pairing exchanges carry WPP without this additional TLS-over-BLE layer. Bluetooth link encryption/bonding and application-layer TLS are different mechanisms; absence of the latter does not by itself establish a completely unencrypted radio link.

## 3. Fresh device proof

WPP command `0x09B2` requests a device proof. In the examined modern handlers, the device combines a host challenge with fresh device-generated randomness and signs the combination using Ed25519.

```text
Signed device-proof message:
    host challenge || fresh device-generated randomness
```

The identified response carries challenge metadata, the signature, and an empty completion TLV. These fields demonstrate possession of signing material; they do not mint a new identity certificate.

A recorded response is not a general replacement for a signer responding to a new challenge. However, the complete server-side replay policy, challenge lifetime and nonce-reuse enforcement have not been independently established. “Fresh challenge design” must not be presented as proof that every implementation is immune to replay.

The device-proof challenge, the local TLS exchange, the KL-based association challenge, and the firmware-update challenge are different operations.

## 4. Provisioning controls regional and user features

On the tested US BeamO, locally supplied EU provisioning enabled the corresponding features. Subsequent synchronization restored the server-directed US configuration. This establishes that a local feature change is not a permanent change to the authoritative regional assignment.

The device certificate identifies the unit; the supplied decoded certificate fields do not contain an explicit US/EU feature list. How the service originally assigns a device's region is outside the established findings.

Separate layers remain important:

- Device-level capability/configuration.
- Per-user feature settings and authorization.
- Selected screens and menus.
- Result handling, review state and display behavior.

An enabled feature flag is not proof of complete functionality, medical authorization, or a newly assigned device region. A factory reset does not establish a change to the service's device identity or regional assignment.

## 5. Firmware approval: a different signing authority

The cryptographically verified BS2 approval message is:

```text
SHA-512 of firmware [64 bytes]
    || stored device MAC [6 bytes]
    || current update challenge [32 bytes]
```

The 102-byte message is verified with Ed25519. A supplied approval signature verified against the identified key and message, and the downloaded image's computed SHA-512 matched the authenticated hash.

Each element protects a different property:

| Element | Security purpose |
|---|---|
| Firmware SHA-512 | Binds approval to the exact image bytes |
| Stored MAC identity | Binds approval to the identified device |
| Current challenge | Binds approval to the update challenge context |
| Vendor signature | Prevents a party holding only public verification material from issuing new approvals |

BeamO and BPM Vision contain corresponding modern approval constructions in the examined firmware. The strongest offline cryptographic verification described here is the BS2 result; device-specific evidence and limits remain in their references.

### Why the same image can have different approval signatures

Identical firmware bytes have the same hash, but a fresh challenge changes the signed approval message. Consequently, different approvals for the same image are expected. Such an approval is not simply a permanent detached signature over the firmware file alone.

An old approval must not be assumed valid for a new challenge or another device. Transfer resumption, challenge lifetime and approval state must be considered separately; their existence does not establish unrestricted replay.

### Why a device key does not unlock custom firmware

The private material in a scale can prove that scale's identity. It does not give the holder the vendor's separate update-approval signing authority.

Changing image bytes changes the hash. Repairing CRCs does not create a valid vendor approval for the new hash. Likewise, having a legitimate image and a public verification key does not create the missing approval for a new device/challenge context.

No general custom-firmware installation bypass has been demonstrated for the examined BS2 modern update path. This is a bounded finding, not proof that every possible physical attack, debug capability, bootloader path or future flaw is impossible.

## 6. Older update designs are different

Some older scales, and specific Body Smart versions, have demonstrated modification paths through projects such as [YourOwnWeigh](https://github.com/TomAnthony/YourOwnWeigh/). Compatibility is model- and version-specific.

Update transport, component CRC checks, image signatures and challenge-bound installation approval are separate questions. An older streaming transport does not automatically mean “unsigned,” and an Ed25519 device-proof handler does not establish that every image installation verifies an Ed25519 approval.

Success with one model must not be promoted to a universal Withings firmware bypass. Consult the relevant device reference rather than grouping every device by the appearance of its update commands.

## 7. Debug access and secure boot are separate boundaries

Interactive serial shells are confirmed on BS2, BeamO and BPM Vision. On the tested BPM Vision, removing a resistor that prevented reliable communication restored the prompt and complete command responses; see the [USB-C serial guide](USB_C_DEBUG_INTERFACE.md). Local interfaces can expose configuration, records and diagnostic state. Their availability means that remote protocol protections must not be mistaken for strong confidentiality against an owner with physical debug access.

Nevertheless, shell access does not automatically provide the vendor's CA private key, firmware-approval key, or authority to alter backend policy.

The inspected BS2 bootloader checks a CRC-protected component directory in each of two external firmware banks, validates the relevant component payload CRCs, and compares the internal bootloader/application against a valid external bank. The expected component CRCs are stored in the firmware-bank directory; they are not hard-coded expected image checksums in the bootloader. Package-header and aligned component checksums were independently reproduced for revisions 1781, 1811 and 1831.

Complete two-read SPI acquisitions also preserved CRC-valid package pairs on the tested units: BeamO **781/691**, BS2 **1831/1811**, and BPM Vision **221/121**. Every listed package matched across reads. Extracted BeamO 781 and BPM Vision 221 additionally matched their corresponding downloaded packages byte-for-byte. This establishes unchanged native package storage on those units, not a cryptographic signature check, rollback authorization or a successful restoration. Mutable and other storage changed while the firmware packages remained stable; whole-flash agreement is a separate property.

**No public-key signature verification was identified in this traced boot-validation path. CRC checks are not cryptographic signatures.** The normal WPP update path and the boot-integrity path therefore establish different boundaries: vendor approval is required by the normal update mechanism examined here, while the inspected boot checks establish checksum consistency.

```mermaid
%%{init: {"flowchart": {"htmlLabels": false, "padding": 24}, "themeVariables": {"fontFamily": "Arial, sans-serif", "fontSize": "16px"}}}%%
flowchart TD
    Boot["BS2 bootloader starts"] --> Banks["Check bank directories<br/>and component CRCs"]
    Banks --> Valid{"Any usable bank?"}
    Valid -->|Yes| Match["Compare internal images<br/>with valid banks"]
    Match --> Same{"Internal images<br/>match a valid bank?"}
    Same -->|Yes| Normal["Continue normal boot"]
    Same -->|No| Select["Select valid bank<br/>using version rules"]
    Select --> Restore["Restore application<br/>and check written bytes"]
    Valid -->|No| Failure["Bank validation failed<br/>Recovery not guaranteed"]
```

If one external bank fails validation, the selection logic can use the other valid bank. This is conditional redundancy, **not a guarantee against bricking**: the bootloader, a usable remaining image and the required storage operations must still function. The diagram does not establish that all failures automatically recover or that every reset takes the restore path.

### Alternate offline update paths and direct flash-manipulation risk

Inspection of the examined firmware and serial debug shells found **no DFU mode** and **no alternate unguarded WPP firmware-transfer command** capable of bypassing the normal challenge-bound approval flow.

In theory, the only identified offline alternative would be using raw flash controls exposed by the serial debug shell to modify stored firmware directly. At a high level—without addresses, offsets, commands, or implementation details—that would require:

1. Modifying stored firmware so the update/integrity check accepts an image without a valid vendor signature, or replacing the stored firmware payload directly.
2. Recomputing and updating the matching checksum/integrity metadata expected by the bootloader so the altered image passes boot-time consistency checks.
3. Rebooting so the device executes or restores the modified image.

This approach has **not** been demonstrated or validated, and it is **strongly discouraged** for several reasons:

- **High risk of bricking:** Interrupting a write, losing power, or leaving the bootloader or its checksum metadata inconsistent can render the device permanently unbootable with no guaranteed recovery path.
- **No guarded-update safety:** Direct flash edits bypass the atomic staging, validation, redundancy, and rollback handling of the normal update pipeline.
- **Risk of destroying irreplaceable device data:** Accidental erases or mis-aligned writes can wipe factory-provisioned device identity, certificates, keys, or calibration data that cannot be recreated from a firmware package.
- **Broken integrity and safety guarantees:** On health and measurement devices, bypassing vendor integrity checks undermines trust in measurement accuracy, coprocessor compatibility (e.g., radio/controller firmware pairing), and security boundaries.
- **Fragile across updates:** Any subsequent vendor update can overwrite modifications, leave components mismatched, or fail unexpectedly.

No step-by-step procedure, addresses, offsets, or commands for modifying flash contents are provided in this repository.

The application update-approval mechanism must not be relabeled as proof of an immutable hardware root of trust or cryptographic verification of every image at every boot stage. Hardware debug protections, key isolation, complete secure-boot coverage and every alternate programming path remain incompletely characterized.

## 8. What can reasonably be concluded

These boundaries are substantial, but they are not a comprehensive security certification. Local diagnostic access, long-lived credentials, server trust policy, revocation and boot-chain enforcement require separate assessment. The research establishes particular mechanisms and outcomes, not the absence of every possible weakness.

## Device references

- [BPM Vision: device proof and signed update approval](BPM_VISION.md)
- [Body Smart: model-specific update and configuration behavior](BODY_SMART.md)
- [WPP command reference](COMMAND_REFERENCE.md)
- [Pairing-only emulator: scope and existing-device identity requirement](../tools/BodyScan-2-WPP-Emulator)

## Addendum: potential hardening and its effect on future research

**Assessment date:** December 12, 2026.

This is an architectural assessment of possible future controls, not a claim that Withings plans to introduce them or that the examined devices already implement them. Authenticated diagnostic access and firmware confidentiality could substantially restrict the local inspection methods documented in this study. Their effectiveness would also depend on a protected boot chain and consistent recovery and rollback policy.

### Authenticated diagnostic access

A TLS-based session over a serial transport is one possible implementation. **Encryption of that session alone would not restrict who may connect**: the diagnostic client or operator must also be authenticated and authorized. TLS server authentication and client authentication are distinct; client authentication is optional in the base TLS 1.3 protocol. See [RFC 8446, protocol overview](https://www.rfc-editor.org/rfc/rfc8446.html#section-2). No TLS-over-serial implementation is established on the examined devices.

The MCU's hardware-debug interface and the firmware's UART command shell are separate interfaces. Hardware debug authentication or readout protection does not automatically authenticate the serial shell; the firmware must enforce authorization there too.

### Firmware confidentiality

Encrypting distributed firmware packages could make new releases less accessible for inspection. The protection would need to address more than the download: the examined BeamO and BPM Vision stored complete packages that matched their corresponding downloads byte-for-byte. Protecting distribution alone would not establish confidentiality of installed or staged copies.

A broader design would protect decryption keys and control access to decrypted code, memory and stored packages, using the facilities available on the hardware. Firmware confidentiality, executable authenticity and memory protection are complementary properties. ST's [STiRoT security overview](https://wiki.st.com/stm32mcu/wiki/Security:STiRoT) illustrates that separation; citing it does not establish that STiRoT is present on, or compatible with, the devices examined here.

### Protected boot, recovery and rollback policy

The restrictions would need consistent enforcement in the application, bootloader, recovery mechanisms and permitted older images. A protected root of trust authenticates executable firmware before running it; a rollback policy controls which older revisions remain acceptable. ST's [secure-boot introduction](https://wiki.st.com/stm32mcu/wiki/Security:Introduction_to_Secure_boot_and_Secure_firmware_update) describes the authentication boundary, while [X-CUBE-SBSFU](https://www.st.com/en/embedded-software/x-cube-sbsfu.html) includes anti-rollback among its secure-update capabilities.

For BS2, the inspected boot-validation path establishes CRC consistency without establishing public-key signature verification at that stage. Its separate challenge-bound update approval must not be treated as proof of a complete protected boot chain. Whether the existing hardware and manufacturing configuration could enforce all of these proposed controls through a firmware update remains unresolved.

### Existing hardware and firmware-update feasibility

The identified processors support substantial hardening without a board replacement. Capability does not establish that a protection is enabled, nor that an ordinary application update can safely migrate every deployed unit to a new security configuration.

| Device | Identified application MCU | Relevant hardware |
|---|---|---|
| [Body Scan 2](BODY_SCAN_2.md#main-processor-and-hardware-security-capabilities) | **STM32WBA62PG**, identified from the FCC mainboard photograph | Cortex-M33 with TrustZone; AES/secure AES, hardware random-number generation and memory/security controls |
| [BeamO](BEAMO.md#main-processor-and-hardware-security-capabilities) | **STM32WB55VGQ6**, high-confidence marking interpretation | Cortex-M4 application core and Cortex-M0+ wireless core; hardware cryptography, memory protections and FUS customer-key storage; UFBGA129 package |
| [BPM Vision](BPM_VISION.md#main-mcu-and-bootloader) | **STM32WB55VGY6**, mainboard marking in the shared XNAWPM07 filing | WB family corroborated by Vision firmware; same WB55VG variant and relevant security capabilities as BeamO; WLCSP100 package |

All three identified parts have 1 MiB internal flash and 256 KiB SRAM. These capacities are shared with firmware/system functions, not a measurement of unused space. The WB55 devices lack TrustZone on the application core. Their separate wireless core and protected key services must not be described as equivalent to a general TrustZone application environment. [ST WBA62PG specifications](https://www.st.com/en/microcontrollers-microprocessors/stm32wba62pg.html), [ST WB55VG specifications](https://www.st.com/en/microcontrollers-microprocessors/stm32wb55vg.html).

Cellular hardware is separate from this application-MCU comparison. BPM Pro 2 adds a cellular daughtercard to the Vision platform, and [BeamO has a cellular-equipped configuration](BEAMO.md#cellular-hardware-variant). BS2 has an [unpopulated cellular provision](BODY_SCAN_2.md#unpopulated-cellular-provision), with no announced cellular variant as of the assessment date. The security configuration and firmware of any cellular modem are outside this MCU assessment.

| Proposed protection | BS2 | BeamO and BPM Vision | What an update would need |
|---|---|---|---|
| Authenticate the serial shell and sensitive diagnostic commands | Feasible in application software | Feasible in application software | Enforce authorization before access; provision and protect the authorization material |
| TLS over serial with client authorization | Plausible; BLE TLS already exists | Plausible; available code/RAM budget needs checking | Serial framing, TLS integration, credentials and authorization policy; TLS is optional for implementing shell authentication |
| Encrypt distributed and externally staged firmware | Feasible in principle | Feasible in principle | A matching update/bootloader format and protected decryption keys |
| Authenticate executable images at boot and restrict rollback | Hardware provides suitable building blocks; retrofit unverified | Hardware provides suitable building blocks; retrofit unverified | Protected boot code and trust material, authenticated recovery, and a protected version policy |
| Isolate sensitive application code and keys with TrustZone | Supported by the MCU; current use unverified | Requires a different application processor | Secure/nonsecure firmware partitioning and protection configuration |

For **BS2**, TrustZone and secure AES offer building blocks for isolating security functions and key use. This does not establish their current configuration. On-the-fly decryption of executable external memory has not been established for this part and is not required for encrypted package installation. [ST WBA6 datasheet](https://www.st.com/resource/en/datasheet/stm32wba62pg.pdf).

For **BeamO and BPM Vision**, lack of TrustZone does not prevent encrypted updates or protected boot. ST's [X-CUBE-SBSFU](https://www.st.com/en/embedded-software/x-cube-sbsfu.html) supports STM32WB, and its [user manual](https://www.st.com/resource/en/user_manual/dm00414687-getting-started-with-the-xcubesbsfu-stm32cube-expansion-package-stmicroelectronics.pdf) describes encrypted external staging without an on-the-fly decryption engine. WB55 [FUS customer-key services](https://wiki.st.com/stm32mcu/wiki/Connectivity:STM32WB_FUS) can keep AES key registers inaccessible to the application core. Use of these services by Withings has not been demonstrated, and citing ST's implementation does not identify it as the implementation shipped in these devices.

**Encrypted update packages do not imply encrypted execution.** A device can decrypt a package into protected internal executable flash. Confidentiality then also depends on readout controls, runtime isolation and diagnostic permissions. Hardware AES alone provides none of those access policies.

The unresolved part is deployment: a complete retrofit may require bootloader replacement, nonvolatile protection configuration and secure key provisioning in addition to an application update. Existing boot/recovery behavior, available space and current manufacturing settings determine whether that transition can be performed remotely. The available evidence supports hardware feasibility for the first four protections above, not a demonstrated migration procedure or a guarantee against every physical inspection method.

### Practical assessment

Strong diagnostic authentication combined with effective firmware confidentiality could substantially obstruct this study's current acquisition methods on future releases and updated units in the short and medium term. The identified MCUs do not inherently require replacement to implement these controls; a complete protected deployment remains unverified. There is no established timetable or guarantee that these measures would stop all protocol research. Their strength would depend on implementation, key protection, readout controls and boot/recovery enforcement across the relevant components.

Previously retained firmware images and published protocol findings would remain available for offline study. Future hardening could restrict acquisition of new information; it cannot retract information already obtained. Package integrity, update authorization, firmware confidentiality and diagnostic access should therefore continue to be evaluated separately.
