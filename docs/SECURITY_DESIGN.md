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

The examined device identity material is provisioned into the device's default/ROM database. Here, **ROM is the database's logical designation**; the name alone does not establish physically immutable mask ROM or the impossibility of an authorized replacement procedure.

| DBLIB record | Identified role |
|---|---|
| 1 (`0x0001`) | Stored device MAC identity |
| 3 (`0x0003`) | Factory/device secret used by a native session-authentication path |
| 11 (`0x000B`) | Manufacturing identifier; not necessarily unique to each unit |
| 299 (`0x012B`) | Device TLS client-certificate container |
| 300 (`0x012C`) | Device private signing material used by identified client-certificate/device-proof paths |

The examined BeamO and BS2 device certificates are X.509 endpoint certificates with Ed25519 public keys. Their subjects contain the device MAC address, their issuers name the corresponding family authority (`SCT02` or `WBS15`), and their basic constraints state `CA:FALSE`.

A valid issuer signature covers the certificate's subject identity and public key. Changing the subject MAC, certificate serial number, or public key invalidates that signature. Generating a new key pair is straightforward; obtaining a certificate trusted as a new Withings device requires the appropriate issuing authority, unless an independent acceptance flaw is found. No such general bypass is established here.

The issuer's text name alone is not cryptographic verification of a certificate chain. A certificate serial number is also distinct from a product's retail serial number or its MAC address.

### Lifetime and renewal

The observed certificates have expiry dates roughly a century after the family CA's issuance. This strongly suggests an identity intended to last for the device's useful life, rather than routine short-term renewal. It does not prove when an individual certificate was installed, whether the manufacturer retains individual private keys, or whether a supported replacement/revocation procedure exists. Those procedures are not established by this research.

### What recovered credentials allow

Matching identity material can be used to represent **the existing device** in an implemented authentication path. It does not create a separately certified device with an arbitrary new identity. A public certificate alone is insufficient: proof of possession requires the corresponding private signing material.

The documented emulator uses this distinction. The app and services treat it as the original scale, not an additional independent unit. It supports selected pairing exchanges, not measurements or measurement uploads, and must be stopped after successful pairing. An existing physical scale can continue to operate under its identity.

Our investigation of factory credentials is limited to owned hardware. Availability of those factory private credentials through an ordinary user session has not been established and is not pursued.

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

### Replaceable association KL: demonstrated on BeamO and Body Scan 2

Arbitrary association KL values were successfully installed and accepted on the tested BeamO and BS2. An independent local client using the matching chosen KL retrieved measurements. This establishes that local measurement access does not require retaining the original association KL.

On **BS2**, the independent client still required the **Withings-issued account-specific TLS certificate and matching private key** to establish the TLS-over-BLE connection. The custom KL was then used for the separate WPP association-authentication exchange inside that protected transport. Choosing a KL did not bypass or replace TLS certificate authentication.

The official Withings app does not automatically acquire an independently chosen key. Replacing the device's KL can break official-app BLE communication because its expected association credentials no longer match; that breakage was demonstrated on BeamO. A custom client must use the installed key. Acceptance by the device does not update the app or service's copy.

These results establish replaceable local association credentials on both tested models. They do **not** establish arbitrary replacement of BS2 TLS certificates, issuance of a new factory identity, or firmware-approval authority.

BeamO's examined pairing exchanges carry WPP without this additional TLS-over-BLE layer. Bluetooth link encryption/bonding and application-layer TLS are different mechanisms; absence of the latter does not by itself establish a completely unencrypted radio link.

### Native backend TLS

The native HTTPS path initializes the dynamic client certificate from record 299 and the associated signing material. A BS2 trace reports an available client certificate before a successful HTTPS handshake. That establishes use of the initialization path; it does not establish that every backend endpoint requests a client certificate.

The embedded CA used to verify the remote server is a different role from the device's endpoint certificate. Native application-level session authentication is another separate step; a successful TLS handshake is not proof that every service operation is authorized.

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

The device stores and applies configuration, while the observed service responses supply device-level and per-user feature settings. Classification region is stored in record 287 (`0x011F`) in both examined BeamO and BS2 code paths and can be replaced from session configuration.

On the tested US BeamO, locally supplied EU provisioning enabled the corresponding features. Subsequent synchronization restored the server-directed US configuration. This establishes that a local feature change is not a permanent change to the authoritative regional assignment.

The device certificate identifies the unit; the supplied decoded certificate fields do not contain an explicit US/EU feature list. How the service originally assigns a device's region is outside the established findings.

Separate layers remain important:

- Device-level capability/configuration.
- Per-user feature settings and authorization.
- Selected screens and menus.
- Result handling, review state and display behavior.

An enabled feature flag is not proof of complete functionality, medical authorization, or a newly assigned device region. A factory reset does not establish a change to the service's device identity or regional assignment.

## 5. Firmware approval: a different signing authority

The modern BS2 update path uses a dedicated embedded **public verification key**. It is different from the public key in the examined WBS15 CA certificate. No corresponding vendor firmware-approval private key is identified in the distributed image.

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

Interactive serial shells are confirmed on BS2 and BeamO; serial debug output is confirmed on BPM Vision. Local interfaces can expose configuration, records and diagnostic state. Their availability means that remote protocol protections must not be mistaken for strong confidentiality against an owner with physical debug access.

Nevertheless, shell access does not automatically provide the vendor's CA private key, firmware-approval key, or authority to alter backend policy.

The inspected BS2 bootloader checks a CRC-protected component directory in each of two external firmware banks, validates the relevant component payload CRCs, and compares the internal bootloader/application against a valid external bank. The expected component CRCs are stored in the firmware-bank directory; they are not hard-coded expected image checksums in the bootloader. Package-header and aligned component checksums were independently reproduced for revisions 1781, 1811 and 1831.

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

Serial-shell flash-write commands exist, but a successful custom-image installation through them has not been demonstrated. Direct physical/debug modification is outside the guarded update workflow and must not be described as inheriting its checks or recovery guarantees. No step-by-step modification procedure is provided here.

The application update-approval mechanism must not be relabeled as proof of an immutable hardware root of trust or cryptographic verification of every image at every boot stage. Hardware debug protections, key isolation, complete secure-boot coverage and every alternate programming path remain incompletely characterized.

## 8. What can reasonably be concluded

The examined modern design has meaningful separation of authority: account access, physical device identity, regional provisioning and firmware approval are not one interchangeable credential. Device-bound certificates and challenge-bound update approvals explain why recovering local identity material does not automatically enable arbitrary new devices or modified firmware.

These boundaries are substantial, but they are not a comprehensive security certification. Local diagnostic access, long-lived credentials, server trust policy, revocation and boot-chain enforcement require separate assessment. The research establishes particular mechanisms and outcomes, not the absence of every possible weakness.

## Device references

- [Body Scan 2: identity, DBLIB, TLS, proof, firmware approval and boot observations](BODY_SCAN_2.md)
- [BeamO: identity, provisioning, DBLIB and update mechanisms](BEAMO.md)
- [BPM Vision: device proof and signed update approval](BPM_VISION.md)
- [Body Smart: model-specific update and configuration behavior](BODY_SMART.md)
- [WPP command reference](COMMAND_REFERENCE.md)
- [Pairing-only emulator: scope and existing-device identity requirement](../tools/BodyScan-2-WPP-Emulator)
